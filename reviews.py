"""
reviews.py
Reviews for accommodation (stays) and restaurants (dining).

PRD links:
  - "As a conscious customer, I want to see the reviews of accommodations /
    tourist spots so I can decide my visit accordingly."
  - Restaurant owners "showcase their menu, timings, and reviews".
  - Assumption 8: reviews are user-generated, moderation is limited in v1.

What lives where:
  - mock_data.py holds each listing's total review count + rating, the phrase
    pools used to build sample written reviews, and hand-written reviews for
    the two partner listings (Margalla View Hotel, Ali's Kitchen).
  - TripState holds what changes during a session: the traveller's own reviews,
    owner replies and "helpful" votes.

A listing's live rating blends the platform rating (over its total review
count) with the reviews written in this session, so posting a review moves
the stars on the card, the filters and the recommendations straight away.
"""

import datetime as dt
import functools
import hashlib
import math
import random
import statistics
import uuid

from mock_data import (DINING, DINING_ASPECTS, PARTNER_REVIEWS, REVIEW_PHRASES, REVIEWER_NAMES, STAY_ASPECTS,
                       STAYS, TRIP_TYPES, all_dining, all_stays)

KINDS = ("stay", "dining")
SORTS = {
    "recent": "Most recent",
    "highest": "Highest rated",
    "lowest": "Lowest rated",
    "helpful": "Most helpful",
}
TEXT_MIN, TEXT_MAX = 10, 500
REPLY_MIN, REPLY_MAX = 2, 400
SEED_PER_LISTING = 4


# ---------------------------------------------------------------------------
# Listings
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=None)
def _lookup(kind):
    return all_stays() if kind == "stay" else all_dining()


def listing(kind, listing_id):
    if kind not in KINDS:
        return None
    return _lookup(kind).get(listing_id)


def _rng(listing_id, salt=""):
    return random.Random(int(hashlib.md5((listing_id + salt).encode()).hexdigest(), 16))


# ---------------------------------------------------------------------------
# Star distribution: p(s) ∝ exp(t·s) for s = 1..5, with t chosen so the mean
# equals the listing's rating. Gives believable bars for any average.
# ---------------------------------------------------------------------------
def star_distribution(mean):
    mean = min(4.99, max(1.01, mean))

    def dist(t):
        w = {s: math.exp(t * s) for s in range(1, 6)}
        total = sum(w.values())
        return {s: v / total for s, v in w.items()}

    lo, hi = -10.0, 10.0
    for _ in range(60):
        mid = (lo + hi) / 2
        if sum(s * p for s, p in dist(mid).items()) < mean:
            lo = mid
        else:
            hi = mid
    return dist((lo + hi) / 2)


# ---------------------------------------------------------------------------
# Sample written reviews (deterministic per listing)
# ---------------------------------------------------------------------------
def _city_median_price(kind, city):
    rows = STAYS.get(city, []) if kind == "stay" else DINING.get(city, [])
    key = "price" if kind == "stay" else "price_for_two"
    return statistics.median([r[key] for r in rows]) if rows else 0


def _compose(kind, item, stars, trip_type, rng):
    pool = REVIEW_PHRASES[kind]
    parts = [rng.choice(pool["open"][min(5, max(2, stars))])]
    if kind == "stay":
        near = item["spot_km"] <= 2
        parts.append(rng.choice(pool["near" if near else "far"]).format(**item))
        if item["amenities"] and rng.random() < 0.5:
            parts.append(rng.choice(pool["amenity"]).format(amenity=rng.choice(item["amenities"]).lower()))
        else:
            parts.append(rng.choice(pool["type"][item["type"]]))
    else:
        parts.append(rng.choice(pool["dish"]).format(must_try=item["must_try"].lower()))
        per_head = item["price_for_two"] / 2
        median = _city_median_price("dining", item["city"]) / 2 or per_head
        value = "great value" if per_head <= median * 0.8 else ("fair for the quality" if per_head <= median * 1.3
                                                                 else "pricey but special")
        if rng.random() < 0.6:
            parts.append(pool["price"][0].format(per_head=f"PKR {int(per_head):,}", value=value))
    if rng.random() < 0.6:
        parts.append(rng.choice(pool[trip_type]))
    if stars <= 3:
        parts.append(rng.choice(pool["bad"]))
    return " ".join(parts)


@functools.lru_cache(maxsize=None)
def seed_reviews(kind, listing_id):
    """Sample written reviews. Dates are stored as days_ago and resolved on read."""
    if listing_id in PARTNER_REVIEWS:
        rng = _rng(listing_id, "helpful")
        return tuple(dict(r, helpful=rng.randint(2, 30)) for r in PARTNER_REVIEWS[listing_id])
    item = listing(kind, listing_id)
    if not item:
        return ()
    rng = _rng(listing_id)
    dist = star_distribution(item["rating"])
    names = rng.sample(REVIEWER_NAMES, SEED_PER_LISTING)
    out = []
    for i in range(SEED_PER_LISTING):
        stars = rng.choices(list(dist), weights=list(dist.values()))[0]
        trip_type = rng.choice(TRIP_TYPES)
        out.append({
            "id": f"rv-{listing_id}-{i}", "user": names[i], "stars": stars, "trip_type": trip_type,
            "days_ago": rng.randint(2, 200), "text": _compose(kind, item, stars, trip_type, rng),
            "helpful": rng.randint(0, 40),
        })
    return tuple(out)


def _date_from_days_ago(days):
    return (dt.date.today() - dt.timedelta(days=days)).isoformat()


# ---------------------------------------------------------------------------
# Reading reviews
# ---------------------------------------------------------------------------
def all_reviews(state, kind, listing_id):
    """Seed + session reviews with owner replies and helpful counts resolved."""
    out = []
    for r in seed_reviews(kind, listing_id):
        out.append(dict(r, date=_date_from_days_ago(r["days_ago"]), mine=False))
    for r in state.user_reviews.get(listing_id, []):          # every traveller's reviews (shared)
        out.append(dict(r, mine=r.get("author") == state.owner_key, helpful=0))
    for r in out:
        r["reply"] = state.review_replies.get(r["id"])
        r["voted"] = r["id"] in state.helpful_votes
        if r["voted"]:
            r["helpful"] = r["helpful"] + 1
    return out


def review_list(state, kind, listing_id, sort="recent", trip_type="", stars=0):
    items = all_reviews(state, kind, listing_id)
    if trip_type:
        items = [r for r in items if r["trip_type"] == trip_type]
    if stars:
        items = [r for r in items if r["stars"] == stars]
    keys = {
        "recent": lambda r: r["date"],
        "highest": lambda r: (r["stars"], r["date"]),
        "lowest": lambda r: (-r["stars"], r["date"]),
        "helpful": lambda r: (r["helpful"], r["date"]),
    }
    items.sort(key=keys.get(sort, keys["recent"]), reverse=True)
    return items


def summary(state, kind, listing_id):
    """Rating, total count, star bars, aspect scores and trip-type averages."""
    item = listing(kind, listing_id)
    if not item:
        return None
    base_n, base_avg = int(item["reviews"]), float(item["rating"])
    mine = state.user_reviews.get(listing_id, [])
    n = base_n + len(mine)
    avg = (base_avg * base_n + sum(r["stars"] for r in mine)) / n if n else 0.0

    dist = star_distribution(base_avg)
    counts = {s: round(dist[s] * base_n) for s in range(5, 0, -1)}
    for r in mine:
        counts[r["stars"]] += 1
    top = max(counts.values()) or 1
    bars = [{"stars": s, "count": c, "percent": round(100 * c / max(1, n)), "width": round(100 * c / top)}
            for s, c in counts.items()]

    shift = avg - base_avg
    aspects = [{"name": name, "score": round(min(5.0, max(1.0, score + shift)), 1)}
               for name, score in _base_aspects(kind, item)]

    written = all_reviews(state, kind, listing_id)
    by_trip = {}
    for t in TRIP_TYPES:
        group = [r["stars"] for r in written if r["trip_type"] == t]
        if group:
            by_trip[t] = {"avg": round(sum(group) / len(group), 1), "count": len(group)}
    return {
        "kind": kind, "id": listing_id, "name": item["name"], "rating": round(avg, 2), "count": n,
        "bars": bars, "aspects": aspects, "by_trip": by_trip, "written": len(written),
        "needs_reply": sum(1 for r in written if not r["reply"] and r["stars"] <= 3),
    }


def _base_aspects(kind, item):
    rng = _rng(item["id"], "aspects")
    jitter = lambda: rng.uniform(-0.25, 0.2)  # noqa: E731
    r = item["rating"]
    if kind == "stay":
        median = _city_median_price("stay", item["city"]) or item["price"]
        location = 0.5 * r + 0.5 * (5.0 - min(2.0, item["spot_km"] * 0.3))
        value = r + 0.4 * (1 - item["price"] / median)
        return list(zip(STAY_ASPECTS, (r + jitter(), location, value, r + jitter())))
    median = _city_median_price("dining", item["city"]) or item["price_for_two"]
    value = r + 0.4 * (1 - item["price_for_two"] / median)
    return list(zip(DINING_ASPECTS, (r + 0.1, r + jitter(), value, r + jitter())))


def live_fields(state, kind, listing_id, party_trip_type=""):
    """Fields the result cards need: live rating + count and a short review teaser."""
    s = summary(state, kind, listing_id)
    if s is None:
        return {"rating": 0.0, "reviews": 0, "teaser": None, "trip_avg": None}
    teaser = None
    for r in review_list(state, kind, listing_id, "recent"):
        if r["stars"] >= 4 and (not party_trip_type or r["trip_type"] == party_trip_type):
            teaser = r
            break
    return {"rating": round(s["rating"], 1), "reviews": s["count"], "teaser": teaser,
            "trip_avg": s["by_trip"].get(party_trip_type) if party_trip_type else None}


def party_trip_type(state):
    """Which reviewer group matches this party best (used for teasers and FR3 reasons)."""
    if state.children_under_10:
        return "Family"
    if state.adults == 1:
        return "Solo"
    if state.adults == 2:
        return "Couple"
    return "Friends"


# ---------------------------------------------------------------------------
# Writing reviews (traveller), replies (owner), helpful votes
# ---------------------------------------------------------------------------
def display_name(profile_name):
    parts = (profile_name or "Traveller").split()
    return parts[0] if len(parts) == 1 else f"{parts[0]} {parts[-1][0]}."


def add_review(state, kind, listing_id, stars, text, trip_type):
    item = listing(kind, listing_id)
    if not item:
        return None, "Unknown place"
    try:
        stars = int(stars)
    except (TypeError, ValueError):
        stars = 0
    if not 1 <= stars <= 5:
        return None, "Tap 1 to 5 stars to rate your visit."
    text = " ".join((text or "").split())
    if len(text) < TEXT_MIN:
        return None, f"Please write at least {TEXT_MIN} characters so other travellers learn something."
    if len(text) > TEXT_MAX:
        return None, f"Reviews can be up to {TEXT_MAX} characters."
    if trip_type not in TRIP_TYPES:
        return None, "Choose who you travelled with."
    if own_reviews(state, listing_id):
        return None, f"You have already reviewed {item['name']}. Delete it first to write a new one."
    review = {"id": f"rv-u-{uuid.uuid4().hex[:8]}", "user": display_name(state.profile.get("name")),
              "author": state.owner_key,
              "stars": stars, "trip_type": trip_type, "text": text, "date": dt.date.today().isoformat()}
    state.user_reviews.setdefault(listing_id, []).append(review)
    return review, None


def own_reviews(state, listing_id):
    """Reviews of this listing written by this traveller."""
    return [r for r in state.user_reviews.get(listing_id, []) if r.get("author") == state.owner_key]


def remove_review(state, listing_id, review_id):
    everyone = state.user_reviews.get(listing_id, [])
    if not any(r["id"] == review_id for r in own_reviews(state, listing_id)):
        return "That review is not yours to delete."
    keep = [r for r in everyone if r["id"] != review_id]
    state.user_reviews[listing_id] = keep
    state.review_replies.pop(review_id, None)
    return None


def owner_listing_id(state, kind):
    return state.hotel_profile["id"] if kind == "stay" else state.restaurant_profile["id"]


def set_reply(state, kind, listing_id, review_id, text):
    """Owner reply. Only the owner of the listing can reply; empty text removes it."""
    if kind not in KINDS or listing_id != owner_listing_id(state, kind):
        return "You can only reply to reviews of your own listing."
    if not any(r["id"] == review_id for r in all_reviews(state, kind, listing_id)):
        return "Review not found."
    text = " ".join((text or "").split())
    if not text:
        state.review_replies.pop(review_id, None)
        return None
    if not REPLY_MIN <= len(text) <= REPLY_MAX:
        return f"Replies must be {REPLY_MIN}–{REPLY_MAX} characters."
    state.review_replies[review_id] = {"text": text, "date": dt.date.today().isoformat()}
    return None


def toggle_helpful(state, kind, listing_id, review_id):
    if not any(r["id"] == review_id and not r["mine"] for r in all_reviews(state, kind, listing_id)):
        return None, "You can't vote on this review."
    if review_id in state.helpful_votes:
        state.helpful_votes.discard(review_id)
        return False, None
    state.helpful_votes.add(review_id)
    return True, None


# ---------------------------------------------------------------------------
# Template data for templates/_reviews.html (Reviews sheet + owner cards)
# ---------------------------------------------------------------------------
def template_context(state, kind, listing_id, owner=False, sort="recent", trip="", stars=0, limit=None):
    items = review_list(state, kind, listing_id, sort, trip, stars)
    return {
        "rv": summary(state, kind, listing_id),
        "rv_items": items[:limit] if limit else items,
        "rv_more": max(0, len(items) - limit) if limit else 0,
        "rv_sort": sort if sort in SORTS else "recent", "rv_trip": trip, "rv_stars": stars, "rv_owner": owner,
        "rv_limit": limit, "rv_sorts": SORTS, "rv_trip_types": TRIP_TYPES,
        "rv_mine": bool(own_reviews(state, listing_id)), "rv_text_max": TEXT_MAX,
        "party_type": party_trip_type(state),
    }
