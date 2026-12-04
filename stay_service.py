"""
stay_service.py
FR3 Stay Recommendations and FR4 Accommodation Filtering.

FR3: "Must be able to suggest stay options in desired locations (e.g. hotel,
      lodging, camping)". Every stay gets a Match score (0-100) for THIS trip,
      with the reasons behind it, and the top picks are shown first.
FR4: "All accommodation to be filtered via price, nearest tourist spot, and
      user ratings". Price slider, minimum rating (live, including reviews
      written in this session) and distance to ANY tourist spot the traveller
      picks, using real coordinates.

Match score = 30% guest rating + 25% distance to the spots you care about
            + 20% value for money + 15% fit for your party + 10% what
            travellers like you say in reviews.
"""

import math
import statistics

import reviews
from mock_data import FAMILY_AMENITIES, SIGHT_COORDS, SIGHTS, STAY_COORDS, STAYS

STAY_TYPES = ["hotel", "lodge", "guesthouse", "camping"]
SORTS = {
    "match": "Best match for you",
    "price": "Price: low to high",
    "nearest": "Nearest tourist spot",
    "rating": "User rating",
    "reviews": "Most reviewed",
}
DISTANCE_LIMITS = [1, 3, 5, 10]
MIN_RATINGS = [0, 4.0, 4.3, 4.5]
WEIGHTS = {"rating": 0.30, "distance": 0.25, "value": 0.20, "party": 0.15, "reviews": 0.10}
WEIGHT_LABELS = {"rating": "Guest rating", "distance": "Distance to spots", "value": "Value for money",
                 "party": "Fits your party", "reviews": "Travellers like you"}
TOP_PICKS = 3
PARTY_LABELS = {"Family": "Families", "Couple": "Couples", "Solo": "Solo travellers", "Friends": "Groups of friends",
                "Business": "Business travellers"}


# ---------------------------------------------------------------------------
# Geography
# ---------------------------------------------------------------------------
def km_between(a, b):
    """Great-circle distance between two (lat, lng) points."""
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def spot_choices(city_id):
    """Tourist spots the traveller can measure stays against (FR4)."""
    return [{"id": s["id"], "name": s["name"], "category": s["category"]} for s in SIGHTS.get(city_id, [])
            if s["id"] in SIGHT_COORDS]


def _sight_by_id(city_id):
    return {s["id"]: s for s in SIGHTS.get(city_id, [])}


def distance_to_spot(stay, spot):
    """km from a stay to a sight. The stay's own listed nearest spot keeps its listed distance."""
    if spot["name"] == stay["nearest_spot"]:
        return stay["spot_km"]
    a, b = STAY_COORDS.get(stay["id"]), SIGHT_COORDS.get(spot["id"])
    if not a or not b:
        return None
    return round(km_between(a, b), 1)


def planned_spots(state, city_id):
    """Sights already on the traveller's itinerary for this city."""
    by_name = {s["name"]: s for s in SIGHTS.get(city_id, [])}
    names = []
    for b in state.blocks:
        if b["city"] == city_id:
            names += [n for n in b["sights"] if n in by_name and n not in names]
    return [by_name[n] for n in names]


def price_ceiling(city_id, overrides=None):
    prices = [s["price"] for s in STAYS.get(city_id, [])]
    prices += [o["price"] for o in (overrides or {}).values() if "price" in o]
    return max(prices) if prices else 0


# ---------------------------------------------------------------------------
# FR3 - Match score
# ---------------------------------------------------------------------------
def _clamp(x, lo=0.0, hi=1.0):
    return max(lo, min(hi, x))


def _party_fit(stay, adults, children):
    amen = set(stay["amenities"])
    family_amen = sorted(amen & FAMILY_AMENITIES)
    if children:
        score = 0.5 + (0.3 if family_amen else 0) + (0.2 if {"Family rooms", "Family suites"} & amen else 0)
        if stay["type"] == "camping":
            score -= 0.35
        note = f"Family-friendly: {', '.join(family_amen[:2])}" if family_amen and score >= 0.8 else ""
    elif adults == 1:
        score = 0.6 + (0.3 if stay["type"] in ("guesthouse", "camping") else 0)
        note = "Good for solo travellers" if score >= 0.8 else ""
    elif adults == 2:
        views = [a for a in stay["amenities"] if "view" in a.lower() or a in ("Spa", "Beach")]
        score = 0.6 + (0.3 if views else 0)
        note = f"Couples like the {views[0].lower()}" if views else ""
    else:
        score = 0.55 + (0.3 if stay["type"] in ("guesthouse", "lodge", "camping") else 0)
        note = "Good for groups" if score >= 0.8 else ""
    return _clamp(score), note


def score_stay(stay, ctx):
    """Returns (score 0-100, parts {key: 0..1}, reasons [str], caveats [str])."""
    parts, reasons, caveats = {}, [], []

    parts["rating"] = _clamp((stay["rating"] - 3.5) / 1.5)
    if stay["rating"] >= 4.5:
        reasons.append((parts["rating"] * WEIGHTS["rating"], f"Rated {stay['rating']:.1f} by {stay['reviews']:,} guests"))

    # Distance: the chosen spot, else the spots on your plan, else the stay's nearest spot
    if ctx["targets"]:
        dists = [d for d in (distance_to_spot(stay, t) for t in ctx["targets"]) if d is not None]
        dist = sum(dists) / len(dists) if dists else stay["spot_km"]
        label = ctx["targets"][0]["name"] if len(ctx["targets"]) == 1 else f"{len(ctx['targets'])} spots on your plan"
        what = f"{dist:.1f} km from {label}" if len(ctx["targets"]) == 1 else f"{dist:.1f} km on average to {label}"
    else:
        dist, what = stay["spot_km"], f"{stay['spot_km']} km to {stay['nearest_spot']}"
    parts["distance"] = 1 / (1 + dist / 2)
    if parts["distance"] >= 0.6:
        reasons.append((parts["distance"] * WEIGHTS["distance"], what))
    elif dist > 5:
        caveats.append(f"{what}: plan for transport")

    median = ctx["median_price"] or stay["price"]
    parts["value"] = _clamp(1 - stay["price"] / (2 * median))
    if stay["price"] < median * 0.85:
        pct = round(100 * (1 - stay["price"] / median))
        reasons.append((parts["value"] * WEIGHTS["value"], f"{pct}% below the typical price here"))

    parts["party"], note = _party_fit(stay, ctx["adults"], ctx["children"])
    if note:
        reasons.append((parts["party"] * WEIGHTS["party"], note))

    trip = stay.get("trip_avg")
    parts["reviews"] = _clamp((trip["avg"] - 3) / 2) if trip else parts["rating"]
    if trip and trip["avg"] >= 4.5:
        n = trip["count"]
        reasons.append((parts["reviews"] * WEIGHTS["reviews"] + 0.05,
                        f"{PARTY_LABELS[ctx['party']]} rate it {trip['avg']:.1f} ({n} review{'s' if n != 1 else ''})"))

    score = sum(WEIGHTS[k] * v for k, v in parts.items())
    if ctx["children"] and stay["type"] == "camping":
        score -= 0.08     # basic facilities: shown, but not first, for children under 10
        caveats.append("Basic facilities for young children")
    if stay.get("sold_out"):
        score *= 0.5
        reasons, caveats = [], ["Sold out for your dates"]
    reasons.sort(key=lambda r: -r[0])
    return max(0, round(100 * score)), parts, [r[1] for r in reasons[:2]], caveats


# ---------------------------------------------------------------------------
# FR3 + FR4 - search
# ---------------------------------------------------------------------------
def top_picks(stays, children, rank=None):
    """
    'Recommended for you': the best matches that aren't sold out. rank(stay) -> a sort key
    that comes before the match score (e.g. within the trip budget first, then the smallest
    overspend); with children under 10, camping always comes after the other stays.
    The first pick is marked best_match.
    """
    def key(s):
        return (1 if children and s["type"] == "camping" else 0,
                rank(s) if rank else (), -s["match"], s["price"])
    for s in stays:
        s.pop("best_match", None)
    picks = sorted((s for s in stays if not s.get("sold_out")), key=key)[:TOP_PICKS]
    if picks:
        picks[0]["best_match"] = True
    return picks


def search(state, city_id, sort="match", max_price=None, min_rating=0.0, stay_type="", spot_id="", max_km=None,
           overrides=None, nights=None):
    """
    overrides: {stay_id: {field: value}} for partner hotels whose rate and
    availability come live from the Hotel Owner side.
    Returns the filtered + sorted stays, the top picks and the filter context.
    """
    sights = _sight_by_id(city_id)
    spot = sights.get(spot_id) if spot_id else None
    planned = planned_spots(state, city_id)
    party = reviews.party_trip_type(state)
    nights = max(1, nights if nights is not None else state.nights())
    rooms = max(1, math.ceil(state.adults / 2))

    rows = []
    for base in STAYS.get(city_id, []):
        s = dict(base, city=city_id)
        s.update((overrides or {}).get(s["id"], {}))
        s.update(reviews.live_fields(state, "stay", s["id"], party))
        if spot:
            s["spot_name"], s["spot_dist"] = spot["name"], distance_to_spot(s, spot)
        else:
            s["spot_name"], s["spot_dist"] = s["nearest_spot"], s["spot_km"]
        s["rooms"], s["total"] = rooms, s["price"] * nights * rooms
        rows.append(s)

    ctx = {"targets": [spot] if spot else planned, "adults": state.adults, "children": state.children_under_10,
           "party": party, "median_price": statistics.median([s["price"] for s in rows]) if rows else 0}
    for s in rows:
        s["match"], parts, s["reasons"], s["caveats"] = score_stay(s, ctx)
        s["match_parts"] = [{"label": WEIGHT_LABELS[k], "weight": round(100 * WEIGHTS[k]),
                             "percent": round(100 * v)} for k, v in parts.items()]

    def keep(s):
        if max_price and s["price"] > max_price:
            return False
        if min_rating and s["rating"] < min_rating:
            return False
        if stay_type and s["type"] != stay_type:
            return False
        if max_km and (s["spot_dist"] is None or s["spot_dist"] > max_km):
            return False
        return True

    shown = [s for s in rows if keep(s)]

    def camping_last(s):
        """With children under 10, camping is shown but always ranked after the other stays."""
        return 1 if ctx["children"] and s["type"] == "camping" else 0

    # Every sort order puts camping last for families with children under 10
    keys = {
        "match": lambda s: (camping_last(s), -s["match"], s["price"]),
        "price": lambda s: (camping_last(s), s["price"], -s["rating"]),
        "nearest": lambda s: (camping_last(s), s["spot_dist"] if s["spot_dist"] is not None else 1e9, s["price"]),
        "rating": lambda s: (camping_last(s), -s["rating"], -s["reviews"]),
        "reviews": lambda s: (camping_last(s), -s["reviews"], -s["rating"]),
    }
    shown.sort(key=keys.get(sort, keys["match"]))
    picks = top_picks(shown, ctx["children"])
    return {
        "stays": shown, "picks": picks, "total": len(rows), "spot": spot, "spots": spot_choices(city_id),
        "planned": [p["name"] for p in planned], "party": party,
    }
