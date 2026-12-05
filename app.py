"""
app.py
Flask routes for the Customer (Traveler) prototype of Our Travel Companion v1.0.0.

Pages render Jinja templates inside a simulated Android 14-17 phone frame.
Every interactive control calls a small JSON endpoint under /api/..., which
updates the server-side TripState (state.py) and returns the new values.

Accounts (views/auth.py, db.py): sign up / sign in with a hashed password or
Google. A signed-in traveller's trip and the shared restaurant + hotel are saved
in SQLite (instance/travel.db). The owner dashboards need the owner signed in.

Run:
    pip install -r requirements.txt
    python app.py            # then open http://127.0.0.1:5000
"""

import datetime as dt
import json
import os
import re
import threading
from urllib.parse import urlencode

from flask import (Flask, Response, abort, g, jsonify, redirect, render_template, request, send_from_directory,
                   session, url_for)

import budget
import db
import restaurant_service
import reviews
import services
import state as state_store
import stay_service
from helpers import (current_state, current_user, fail, family_trip_state, needs_account, needs_network, ok,
                     own_state, owner_role_required, payload)
from mock_data import CITIES, TRENDING, all_dining, all_sights, all_stays
from state import MAX_DESTINATIONS, create_share_token, reset_state, state_for_token
from views.auth import bp as auth_bp, google_configured
from views.restaurant_dashboard import bp as restaurant_dashboard_bp
from views.restaurant_menu import bp as restaurant_menu_bp
from views.hotel_dashboard import bp as hotel_dashboard_bp
import hotel_service
import notifier
import guide
import recommender

try:                          # .env holds OTC_SECRET, GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, ...
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

app = Flask(__name__)
app.secret_key = os.environ.get("OTC_SECRET", "dev-only-secret-change-me")
if os.environ.get("OTC_DEMO", "1") == "0" and app.secret_key == "dev-only-secret-change-me":
    raise RuntimeError("Set OTC_SECRET to a long random string: it signs the login cookies.")
app.config.update(
    # Owner dashboards need the owner signed in (tests of other features may switch this off).
    OWNER_LOGIN_REQUIRED=True,
    # Demo mode: prototype bar switches between demo accounts, and Reset also resets the shared
    # restaurant + hotel. Set OTC_DEMO=0 for a real deployment.
    DEMO_MODE=os.environ.get("OTC_DEMO", "1") != "0",
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("OTC_SECURE_COOKIES") == "1",   # set to 1 behind HTTPS
)
db.init_db()                  # tables + demo accounts (idempotent)
state_store.load_world()      # the shared restaurant + hotel

app.jinja_env.filters["pkr"] = services.pkr
app.jinja_env.filters["nice_date"] = services.nice_date
app.jinja_env.filters["slash_date"] = services.slash_date
app.jinja_env.filters["ampm"] = restaurant_service.ampm
app.jinja_env.filters["discount"] = restaurant_service.discounted

# Restaurant Owner (Vendor) screens live in their own blueprints (views/)
app.register_blueprint(auth_bp)
app.register_blueprint(restaurant_dashboard_bp)
app.register_blueprint(restaurant_menu_bp)
app.register_blueprint(hotel_dashboard_bp)

LEG_COLOURS = 6  # number of colour classes defined in app.css (.lc-0 ... .lc-5)


@app.context_processor
def inject_globals():
    state = current_state()
    return {
        "state": state,
        "cities": CITIES,
        "city_list": services.search_cities(""),
        "now": dt.datetime.now(),
        "itinerary_count": state.item_count(),
        "owner_view": owner_side(),
        "user": db.public_user(current_user()),
        "demo_mode": app.config["DEMO_MODE"],
        "google_enabled": google_configured(),
        "traveller_url": traveller_url,
        "owner_url": owner_url,
        "traveller_updates": state.unread_updates(),
        "restaurant": state.restaurant_profile,
        "booking_horizon": services.booking_horizon(),
        "family_owner": family_owner_name(),
        "bell": bell_context(state),
        "notifications": state.notifications_for(notification_role())[:30],
        "family_trips": state_store.family_trips(current_user()["id"]) if current_user() else [],
    }


def family_owner_name():
    """Name of the trip owner while this account edits a family member's trip, else ''."""
    user = current_user()
    family = family_trip_state(user) if user else None
    return family.profile.get("name", "") if family is not None else ""


def traveller_url(endpoint, **values):
    """Link to a traveller page. In demo mode, an owner following it switches back to the traveller."""
    target = url_for(endpoint, **values)
    user = current_user()
    if app.config["DEMO_MODE"] and user and user["role"] != "traveller":
        return url_for("auth.demo_as", role="customer", next=target)
    return target


def owner_url(role, endpoint, **values):
    """Link to an owner page. In demo mode it signs in as that demo owner first (prototype bar)."""
    target = url_for(endpoint, **values)
    user = current_user()
    if app.config["DEMO_MODE"] and not (user and user["role"] == role):
        return url_for("auth.demo_as", role=role, next=target)
    return target


CUSTOMER_PAGES = {"mega", "minimal", "results", "itinerary"}


def owner_side():
    """'restaurant', 'hotel' or '' depending on which blueprint served the page."""
    endpoint = str(request.endpoint or "")
    if endpoint.startswith("restaurant_"):
        return "restaurant"
    if endpoint.startswith("hotel_"):
        return "hotel"
    return ""


# ---------------------------------------------------------------------------
# One change at a time
# ---------------------------------------------------------------------------
# The server answers requests in parallel threads, and they all share one hotel and one
# restaurant (state.WORLD). Without this lock two travellers could both see the last free
# room before either booked it (scripts/race_last_room.py showed 10 bookings for 1 room).
# Every request that changes data (POST) holds the lock from its first check until its
# changes are saved; page loads (GET) still run in parallel. One lock is enough because the
# app runs as a single server process (see Deployment notes in the README).
WRITE_LOCK = threading.RLock()


@app.before_request
def one_change_at_a_time():
    if request.method == "POST":
        WRITE_LOCK.acquire()
        g.holds_write_lock = True


@app.teardown_request
def release_write_lock(_error=None):
    if g.pop("holds_write_lock", False):
        WRITE_LOCK.release()


# Owner areas and the role that may use them. Booking a table is the one traveller action here.
OWNER_AREAS = (("/restaurant", "restaurant"), ("/api/restaurant/", "restaurant"),
               ("/hotel", "hotel"), ("/api/hotel/", "hotel"))
TRAVELLER_ENDPOINTS = {"restaurant_dashboard.api_book_table"}


@app.before_request
def guard_owner_areas():
    """/restaurant and /hotel (and their APIs) need that owner signed in."""
    if request.endpoint in TRAVELLER_ENDPOINTS:
        return None
    for prefix, role in OWNER_AREAS:
        if request.path == prefix or request.path.startswith(prefix.rstrip("/") + "/") or request.path.startswith(prefix + "?"):
            reason = owner_role_required(role)
            if reason is None:
                return None
            if request.path.startswith("/api/"):
                return fail("Sign in as the owner to do this.", 401 if reason == "signin" else 403, needs_signin=True)
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?"), role=role))
    return None


@app.after_request
def save_changes(response):
    """Every change is saved: the shared restaurant / hotel, this traveller's trip if signed in,
    and any other traveller's trip an owner's answer reached."""
    if request.method == "POST" and not app.config.get("TESTING_NO_SAVE"):
        state_store.save_world()
        for uid in {session.get("uid"), session.get("trip_of")} - {None}:   # own trip + family trip being edited
            state = state_store.state_for_user(uid)
            if state is not None:
                state_store.save_user_state(state)
        state_store.save_touched()
    return response


@app.before_request
def track_role():
    """Remember which side (customer / restaurant) the user last looked at."""
    endpoint = request.endpoint or ""
    if endpoint in CUSTOMER_PAGES:
        current_state().active_role = "customer"
    elif endpoint in ("restaurant_dashboard.dashboard", "restaurant_menu.menu"):
        current_state().active_role = "restaurant"
    elif endpoint == "hotel_dashboard.dashboard":
        current_state().active_role = "hotel"


def trending_sections(state):
    """Trending Destinations cards, ranked by the hybrid recommender (recommender.py)."""
    ranking = recommender.recommend_for(state)
    cards = {d["id"]: d for items in TRENDING.values() for d in items}
    out = {}
    for region in ("international", "local"):
        out[region] = [dict(cards[r["id"]], city_info=CITIES[cards[r["id"]]["city"]], rec=r) for r in ranking[region]]
    out["meta"] = {"weights": ranking["weights"], "cold_start": ranking["cold_start"], "month": ranking["month"]}
    return out


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
@app.route("/")
def index():
    state = current_state()
    if state.active_role == "restaurant":
        return redirect(url_for("restaurant_dashboard.dashboard"))
    if state.active_role == "hotel":
        return redirect(url_for("hotel_dashboard.dashboard"))
    return redirect(url_for(state.last_home))


@app.route("/mega")
def mega():
    state = current_state()
    state.last_home = "mega"
    return render_template("mega.html", view="mega", trending=trending_sections(state))


@app.route("/minimal")
def minimal():
    state = current_state()
    state.last_home = "minimal"
    return render_template("minimal.html", view="minimal", trending=trending_sections(state))


DINING_SORTS = {"rating": "Top rated", "reviews": "Most reviewed", "price": "Price for two", "near": "Nearest"}


def _number(value, default, cast=float):
    try:
        return cast(value) if value not in (None, "") else default
    except (TypeError, ValueError):
        return default


@app.route("/results")
def results():
    state = current_state()
    tab = request.args.get("tab", "fares")
    sort = request.args.get("sort", "match")
    sort = sort if sort in stay_service.SORTS else "match"
    stay_type = request.args.get("type", "")
    spot_id = request.args.get("spot", "")
    max_km = _number(request.args.get("max_km"), None)
    cuisine = request.args.get("cuisine", "")
    dsort = request.args.get("dsort", "rating")
    dsort = dsort if dsort in DINING_SORTS else "rating"
    min_rating = _number(request.args.get("min_rating"), 0.0)

    ctx = {"view": "results", "tab": tab, "sort": sort, "stay_type": stay_type, "cuisine": cuisine, "dsort": dsort,
           "min_rating": min_rating, "spot_id": spot_id, "max_km": max_km,
           "sorts": stay_service.SORTS, "stay_types": stay_service.STAY_TYPES, "min_ratings": stay_service.MIN_RATINGS,
           "distance_limits": stay_service.DISTANCE_LIMITS, "dining_sorts": DINING_SORTS,
           "trending": trending_sections(state)}
    if "stop" in request.args:
        state.active_stop = _number(request.args.get("stop"), 0, int)
    stop = state.current_stop()       # the destination being searched (trip plan switcher)
    ctx.update(plan=state.plan(), stop=stop, multi=state.is_multi(),
               max_destinations=MAX_DESTINATIONS)
    if stop and not state.offline_mode:
        city = stop["city"]
        # Recommender signal: count a search once per destination + start date
        search_key = f"{city}:{stop['start']}"
        if state.last_search_key != search_key:
            state.last_search_key = search_key
            recommender.log_city(state, city, "search")
        # Partner listings managed on the owner side (live rate, rooms left, offers, promotions)
        hotel_live = (hotel_service.customer_summary(state, stop["start"], stop["end"])
                      if city == state.hotel_profile["city"] else None)
        overrides = ({state.hotel_profile["id"]: {"price": hotel_live["rate"], "live": True,
                                                  "sold_out": hotel_live["sold_out"]}} if hotel_live else None)
        ceiling = stay_service.price_ceiling(city, overrides)
        max_price = _number(request.args.get("max_price"), ceiling, int)
        found = stay_service.search(state, city, sort, max_price if max_price < ceiling else None, min_rating,
                                    stay_type, spot_id, max_km, overrides, nights=stop["nights"])
        filters_on = bool(stay_type or spot_id or max_km or min_rating or max_price < ceiling)
        ctx.update(
            hotel_live=hotel_live,
            partner_hotel_id=state.hotel_profile["id"],
            restaurant_live=restaurant_service.customer_summary(state) if city == state.restaurant_profile["city"] else None,
            partner_restaurant_id=state.restaurant_profile["id"],
            fare_legs=fare_legs(state, stop),
            prebook_error=services.booking_window_error(dt.date.fromisoformat(stop["start"]),
                                                        dt.date.fromisoformat(stop["end"]), "Hotel bookings"),
            found=found, stays=found["stays"], ceiling=ceiling, max_price=max_price, filters_on=filters_on,
            dining=dining_results(state, city, cuisine, dsort),
            cuisines=services.cuisines(city),
            sights=services.sights_for(city),
        )
        apply_budget(state, city, ctx)
    return render_template("results.html", **ctx)


def apply_budget(state, city, ctx):
    """Brief: options are displayed according to the budget. Each fare / stay shows the trip
    total if you pick it; each restaurant shows its meal cost against the food money left.
    ?fit=1 keeps only the options within budget (the others are counted, not lost)."""
    ctx["trip_estimate"] = budget.estimate(state)
    only_fit = request.args.get("fit") == "1" and state.max_budget_pkr is not None
    args = request.args.to_dict()
    ctx["fit_on"] = only_fit
    params = {k: v for k, v in args.items() if k != "fit"}
    if not only_fit:
        params["fit"] = "1"
    ctx["fit_toggle_url"] = url_for("results") + ("?" + urlencode(params) if params else "")
    hidden = {"fares": 0, "stays": 0, "dining": 0}
    for leg in ctx["fare_legs"]:
        for option in leg["options"]:
            option["fit"] = budget.fare_fit(state, leg["key"], option["total"])
        if only_fit:
            keep = [o for o in leg["options"] if o["fit"]["within"]]
            hidden["fares"] += len(leg["options"]) - len(keep)
            leg["options"] = keep
    for stay in ctx["stays"]:
        stay["fit"] = budget.stay_fit(state, city, stay["total"])
    if state.max_budget_pkr is not None:
        # 'Recommended for you' prefers stays within budget (only those with the filter on)
        candidates = ctx["stays"]
        if only_fit:   # within budget only; for a family that never makes a campsite the top pick
            candidates = [s for s in candidates if s["fit"]["within"]
                          and not (state.children_under_10 and s["type"] == "camping")]
        ctx["found"]["picks"] = stay_service.top_picks(
            candidates, state.children_under_10,
            rank=lambda s: (0, 0) if s["fit"]["within"] else (1, s["fit"]["diff"]))   # fits first, then least over
        family_camping = state.children_under_10 and all(
            s["type"] == "camping" for s in ctx["stays"] if s["fit"]["within"])
        nearest = min((s for s in ctx["stays"] if not s["fit"]["within"] and s["type"] != "camping"),
                      key=lambda s: s["fit"]["diff"], default=None)
        ctx["no_hotel_fits"] = nearest if (family_camping and nearest) else None
    if only_fit:
        keep = [s for s in ctx["stays"] if s["fit"]["within"]]
        hidden["stays"] = len(ctx["stays"]) - len(keep)
        ctx["stays"] = keep
    for place in ctx["dining"]:
        place["fit"] = budget.meal_fit(state, place["price_for_two"])
    if only_fit:
        keep = [d for d in ctx["dining"] if d["fit"]["within"]]
        hidden["dining"] = len(ctx["dining"]) - len(keep)
        ctx["dining"] = keep
    ctx["budget_hidden"] = hidden


def fare_legs(state, stop):
    """
    FR2 fares for the stop being searched.
    Single destination: one two-way leg (From <-> To).
    Trip plan: the one-way leg into this stop, plus the leg home on the last stop.
    """
    if not state.from_city:
        return []
    if not state.is_multi():
        pairs = [(state.from_city, stop["city"], stop["start"], False)]
    else:
        pairs = [(stop["from"], stop["city"], stop["start"], True)]
        if stop["index"] == len(state.plan()) - 1:
            pairs.append((stop["city"], state.from_city, stop["end"], True))
    legs = []
    for a, b, when, one_way in pairs:
        legs.append({"from": a, "to": b, "date": when, "one_way": one_way, "key": f"{a}>{b}",
                     "km": services.distance_km(a, b),
                     "options": services.estimate_fares(a, b, state.adults, state.children_under_10, one_way)})
    return legs


def dining_results(state, city, cuisine, sort):
    """FR10 restaurants with live ratings from reviews (reviews.py)."""
    party = reviews.party_trip_type(state)
    items = [dict(d, **reviews.live_fields(state, "dining", d["id"], party))
             for d in services.filter_dining(city, cuisine)]
    keys = {"rating": lambda d: (-d["rating"], -d["reviews"]), "reviews": lambda d: -d["reviews"],
            "price": lambda d: d["price_for_two"], "near": lambda d: d["km"]}
    return sorted(items, key=keys[sort])


# ---------------------------------------------------------------------------
# Reviews for stays and restaurants (reviews.py)
# ---------------------------------------------------------------------------
@app.route("/reviews/<kind>/<listing_id>")
def reviews_fragment(kind, listing_id):
    """HTML fragment for the Reviews sheet (traveller) and the owners' review cards."""
    state = current_state()
    if not reviews.listing(kind, listing_id):
        abort(404)
    owner = request.args.get("owner") == "1" and listing_id == reviews.owner_listing_id(state, kind)
    ctx = reviews.template_context(state, kind, listing_id, owner, request.args.get("sort", "recent"),
                          request.args.get("trip", ""), _number(request.args.get("stars"), 0, int),
                          _number(request.args.get("limit"), None, int))
    return render_template("_reviews.html", **ctx)


@app.post("/api/reviews")
@needs_network
@needs_account
def api_review_add():
    data = payload()
    state = current_state()
    kind, listing_id = data.get("kind"), data.get("id")
    review, error = reviews.add_review(state, kind, listing_id, data.get("stars"), data.get("text"),
                                       data.get("trip_type"))
    if error:
        return fail(error)
    s = reviews.summary(state, kind, listing_id)
    if s is None:
        return fail("Unknown place")
    return ok(message=f"Thanks! Your review of {s['name']} is live.", review=review,
              rating=round(s["rating"], 2), count=s["count"])


@app.post("/api/reviews/remove")
@needs_network
def api_review_remove():
    data = payload()
    state = current_state()
    error = reviews.remove_review(state, data.get("id"), data.get("review_id"))
    if error:
        return fail(error)
    return ok(message="Your review was deleted")


@app.post("/api/reviews/helpful")
@needs_network
def api_review_helpful():
    data = payload()
    voted, error = reviews.toggle_helpful(current_state(), data.get("kind"), data.get("id"), data.get("review_id"))
    if error:
        return fail(error)
    return ok(voted=voted, message="Marked as helpful" if voted else "Helpful vote removed")


@app.post("/api/reviews/reply")
@needs_network
def api_review_reply():
    data = payload()
    reason = owner_role_required("hotel" if data.get("kind") == "stay" else "restaurant")
    if reason:
        return fail("Only the owner can reply to reviews. Sign in as the owner.", 401 if reason == "signin" else 403,
                    needs_signin=True)
    error = reviews.set_reply(current_state(), data.get("kind"), data.get("id"), data.get("review_id"),
                              data.get("text"))
    if error:
        return fail(error)
    return ok(message="Reply posted. Travellers see it under the review." if (data.get("text") or "").strip()
              else "Reply removed")


def itinerary_context(state):
    start, end = state.itinerary_range()
    days = services.date_range(start, end)
    legs = state.legs()
    colour = {l["label"]: i % LEG_COLOURS for i, l in enumerate(legs)}
    cells = []
    for d in days:
        block = state.block_for_date(d)
        n_events = sum(1 for b in state.blocks for e in b["events"] if e["date"] == d)
        cells.append({"date": d, "day": int(d[-2:]), "block": block,
                      "colour": colour.get(block["leg"]) if block else None, "events": n_events,
                      "month": services.nice_date(d, "%b"), "weekday": services.nice_date(d, "%a")})
    stays, sights = all_stays(), all_sights()
    sight_suggestions = {}
    for b in state.blocks:
        sight_suggestions[b["id"]] = [s["name"] for s in sights.values() if s["city"] == b["city"]]
    return {
        "range_start": start, "range_end": end, "legs": legs, "colour": colour, "cells": cells,
        "sight_suggestions": sight_suggestions, "stays_lookup": stays,
        "saved_itinerary": state.saved_itinerary,
        "payments": state.payments, "pay_methods": PAY_METHODS,
        "trip_estimate": budget.estimate(state),
    }


@app.route("/itinerary")
def itinerary():
    state = current_state()
    return render_template("itinerary.html", view="itinerary", **itinerary_context(state))


@app.route("/share/<token>")
def shared(token):
    shared_state = state_for_token(token)
    if not shared_state:
        abort(404)
    return render_template("shared.html", view="shared", shared=shared_state, **itinerary_context(shared_state))


def load_diagrams():
    """Reads the Mermaid diagrams from INTERACTIONS.md (single source of truth)."""
    path = os.path.join(os.path.dirname(__file__), "INTERACTIONS.md")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    pattern = re.compile(r"^### (.+?)\n(.*?)```mermaid\n(.*?)```", re.S | re.M)
    return [{"title": t.strip(), "description": d.strip(), "code": c.strip()} for t, d, c in pattern.findall(text)]


@app.route("/flows")
def flows():
    return render_template("flows.html", view="flows", diagrams=load_diagrams())


# ---------------------------------------------------------------------------
# Trip inputs (FR1, FR6, FR7)
# ---------------------------------------------------------------------------
@app.post("/api/trip")
def api_trip():
    state = current_state()
    data = {
        "start_date": state.start_date, "end_date": state.end_date, "from_city": state.from_city,
        "to_city": state.to_city, "adults": state.adults, "children_under_10": state.children_under_10,
    }
    incoming = payload()
    if "max_budget_pkr" in incoming:
        # Optional budget: blank clears it, otherwise PKR 5,000 - 10,000,000
        raw = str(incoming["max_budget_pkr"]).replace(",", "").strip()
        if not raw:
            state.max_budget_pkr = None
        else:
            try:
                budget = int(float(raw))
            except ValueError:
                return fail("Budget must be a number in PKR.", errors={"max_budget_pkr": "Budget must be a number."})
            if not 5000 <= budget <= 10_000_000:
                return fail("Budget must be between PKR 5,000 and PKR 10,000,000.", errors={"max_budget_pkr": "Out of range"})
            state.max_budget_pkr = budget
    for key in data:
        if key in incoming:
            if key in ("adults", "children_under_10"):
                try:
                    data[key] = int(incoming[key])
                except (TypeError, ValueError):
                    label = "Adults" if key == "adults" else "Children"
                    return fail(f"{label} must be a whole number.", errors={key: "Must be a number"})
            else:
                data[key] = incoming[key]
    # Moving the start date past the end date drags the end date along
    if "start_date" in incoming and "end_date" not in incoming and data["end_date"] < data["start_date"]:
        data["end_date"] = data["start_date"]
    errors = services.validate_trip(data)
    if errors:
        return fail(next(iter(errors.values())), errors=errors)
    before = {key: getattr(state, key) for key in data}
    for key, value in data.items():
        setattr(state, key, value)
    plan_error = state.after_trip_change(before["start_date"], before["end_date"])
    if plan_error:
        for key, value in before.items():
            setattr(state, key, value)
        return fail(plan_error)
    return ok(trip=dict(data, max_budget_pkr=state.max_budget_pkr), nights=state.nights(),
              summary=trip_summary(state))


def trip_summary(state):
    frm = CITIES[state.from_city]["name"] if state.from_city else "Anywhere"
    to = CITIES[state.to_city]["name"] if state.to_city else "Choose destination"
    if state.is_multi():
        to = " → ".join(CITIES[c]["name"] for c in state.plan_cities()) + (f" → {frm}" if state.from_city else "")
    kids = f" + {state.children_under_10} child" + ("ren" if state.children_under_10 != 1 else "") if state.children_under_10 else ""
    return f"{frm} → {to} · {services.nice_date(state.start_date)}–{services.nice_date(state.end_date)} · {state.adults} adult{'s' if state.adults != 1 else ''}{kids}"


@app.post("/api/plan")
def api_plan():
    """Trip plan editor: add / remove / move a stop, or change its nights. Itinerary syncs."""
    state = current_state()
    data = payload()
    action = data.get("action")
    index = _number(data.get("index"), -1, int)
    if action == "add":
        error = state.plan_add_stop(data.get("city"), _number(data.get("nights"), 2, int))
        message = None if error else f"{CITIES[data['city']]['name']} added to your trip plan"
    elif action == "from":
        error = state.plan_set_from(data.get("city"))
        message = None if error else f"Trip now starts and ends in {CITIES[data['city']]['name']}"
    elif action == "remove":
        name = CITIES[state.plan()[index]["city"]]["name"] if 0 <= index < len(state.plan()) else ""
        error = state.plan_remove_stop(index)
        message = f"{name} removed from your trip plan"
    elif action == "move":
        error = state.plan_move_stop(index, _number(data.get("delta"), 0, int))
        message = "Trip plan reordered"
    elif action == "nights":
        error = state.plan_set_nights(index, _number(data.get("nights"), 0, int))
        message = "Nights updated"
    else:
        return fail("Unknown trip plan action")
    if error or message is None:
        return fail(error or "Something went wrong")
    return ok(message=message + ". Itinerary updated.", plan=state.plan(), summary=trip_summary(state),
              start_date=state.start_date, end_date=state.end_date, count=state.item_count())


@app.post("/api/destination/select")
def api_select_destination():
    """Landmark card tap: auto-fill To, keep dates + party size."""
    state = current_state()
    dest = next((d for items in TRENDING.values() for d in items if d["id"] == payload().get("id")), None)
    if not dest:
        return fail("Unknown destination")
    if dest["city"] == state.from_city:
        return fail(f"You are already travelling from {CITIES[dest['city']]['name']}. Change From first.")
    if dest["city"] in [s["city"] for s in state.stops]:
        return fail(f"{CITIES[dest['city']]['name']} is already a stop on your trip plan.")
    state.to_city = dest["city"]
    state.sync_plan_blocks()
    recommender.log_interaction(state, dest["id"], "view")
    return ok(to_city=dest["city"], to_name=CITIES[dest["city"]]["name"], summary=trip_summary(state),
              results_url=url_for("results"))


@app.get("/api/recommendations")
def api_recommendations():
    """Ranked Trending Destinations for this user and trip (used to re-rank the cards live)."""
    return jsonify(recommender.recommend_for(current_state()))


@app.get("/api/cities")
def api_cities():
    return jsonify(services.search_cities(request.args.get("q", "")))


@app.get("/api/nearest")
def api_nearest():
    try:
        cid = services.nearest_city(float(request.args["lat"]), float(request.args["lng"]))
    except (KeyError, ValueError):
        return fail("Location unavailable")
    if cid is None:
        return fail("Location unavailable")
    return ok(id=cid, name=CITIES[cid]["name"])


# ---------------------------------------------------------------------------
# Itinerary
# ---------------------------------------------------------------------------
@app.post("/api/itinerary/quick-add")
def api_quick_add():
    state = current_state()
    block, error = state.quick_add(payload().get("id"))
    if error or block is None:
        return fail(error or "Unknown destination", already=True, count=state.item_count())
    recommender.log_interaction(state, payload().get("id"), "add")
    return ok(message=f"{block['title']} added for {services.nice_date(block['start'])}–{services.nice_date(block['end'])}",
              count=state.item_count())


@app.post("/api/itinerary/quick-remove")
def api_quick_remove():
    state = current_state()
    data = payload()
    confirm = bool(data.get("confirm"))
    block = state.trending_block(data.get("id"))
    if confirm and state.offline_mode and block and state.removal_preview(block, data.get("id"))["cancel"]:
        return fail("You are offline. Asking the owner to cancel a booking needs internet.", 503)
    result, error = state.quick_remove(data.get("id"), confirm=confirm)
    if error or result is None:
        return fail(error or "Unknown destination", count=state.item_count())
    preview = result["preview"]
    if not result["done"]:
        # Something besides the + itself is planned there: let the traveller choose
        # Remove / Edit booking / Keep before anything changes.
        return ok(needs_confirm=True, preview=preview, count=state.item_count(),
                  edit_url=url_for("itinerary") + "#block-" + preview["block_id"])
    msg = removal_message(state, result)
    if result["kept"] and preview["plan_stop"] and not result["requests"]:
        msg += f" {preview['title']} is still a stop on your trip plan (change it in Search)."
    return ok(message=msg, count=state.item_count(), requests=len(result["requests"]))


def removal_message(state, result):
    """Toast after un-ticking a card or deleting a block."""
    preview = result["preview"]
    owners = sorted({state.hotel_profile["name"] if k == "hotel" else state.restaurant_profile["name"]
                     for k in result["requests"]})
    msg = f"{preview['title']} removed from your itinerary."
    if owners:
        msg += (f" Cancellation request sent to {' and '.join(owners)}. The booking stays in your "
                "itinerary as 'Cancellation requested' until they answer.")
    elif result["kept"] and preview["cancel"]:
        msg += " Bookings already waiting for the owner's answer stay until they reply."
    return msg


@app.post("/api/itinerary/add")
def api_itinerary_add():
    state = current_state()
    data = payload()
    kind, item_id = data.get("type"), data.get("id")
    if kind == "stay":
        hotel_booking = None
        stay_city = all_stays().get(item_id, {}).get("city", state.to_city)
        stay_start, stay_end = state.dates_for_city(stay_city)
        # The stop already has a stay with a live hotel booking: never replace it silently.
        conflict = state.stay_conflict(item_id) if item_id in all_stays() else None
        new_name = all_stays().get(item_id, {}).get("name", "This stay")
        if conflict and conflict["same"]:
            return fail(f"You already have {conflict['current']} for {conflict['title']} ({conflict['status']}). "
                        "Open the itinerary to see it.")
        if conflict and not data.get("replace"):
            return ok(needs_confirm=True, count=state.item_count(), replace={
                "title": conflict["title"], "current": conflict["current"], "new": new_name,
                "line": conflict["line"], "requested": conflict["requested"], "prebook": bool(data.get("prebook"))})
        if conflict and conflict["requested"] and state.offline_mode:
            return fail("You are offline. Asking the hotel to cancel your booking needs internet.", 503)
        if data.get("prebook"):
            window_error = services.booking_window_error(dt.date.fromisoformat(stay_start),
                                                         dt.date.fromisoformat(stay_end), "Hotel bookings")
            if window_error:
                return fail(window_error)
        if item_id == state.hotel_profile["id"] and data.get("prebook"):
            # Partner hotel: the pre-booking goes to the Hotel Owner's Incoming Booking Alerts
            if state.offline_mode:
                return fail("You are offline.", 503)
            hotel_booking = state.add_hotel_booking(state.profile["name"], state.profile["phone"], "standard",
                                                    stay_start, max(1, (dt.date.fromisoformat(stay_end)
                                                                        - dt.date.fromisoformat(stay_start)).days))
            if not hotel_booking:
                return fail("Margalla View Hotel has no Standard rooms left for these dates.")
        cancel_sent = state.replace_live_stay(conflict["block"]) if conflict else False
        block, error = state.add_stay(item_id, prebook=bool(data.get("prebook")))
        if error or block is None:
            return fail(error or "Unknown stay", count=state.item_count())
        if hotel_booking:
            # Linked to the owner's booking so their Accept / Decline shows up here
            block["stay"]["name"] = f"{block['stay']['name']} · Rm {hotel_booking['room']}"
            block["stay"]["booking_id"] = hotel_booking["id"]
            block["stay"]["status"] = "Awaiting hotel"
        msg = (f"Request sent to {all_stays()[item_id]['name']}. You'll see here when they confirm."
                                  if hotel_booking else
                                  f"Pre-booked {block['stay']['name']} (pay at hotel)" if data.get("prebook")
                                  else f"{block['stay']['name']} saved to itinerary")
        if msg and conflict:
            msg += (f" Cancellation request sent to {state.hotel_profile['name']} for your old booking; it shows as "
                    "'Cancellation requested' until they answer." if cancel_sent else
                    f" Your old booking at {conflict['current']} is still waiting for the hotel to cancel it.")
    elif kind == "dining":
        block, error = state.add_dining(item_id)
        if error or block is None:
            return fail(error or "Unknown restaurant", count=state.item_count())
        msg = f"{all_dining()[item_id]['name']} added to your {block['title']} plan"
    elif kind == "sight":
        block, error = state.add_sight(item_id)
        if error or block is None:
            return fail(error or "Unknown sightseeing spot", count=state.item_count())
        msg = f"{all_sights()[item_id]['name']} added to sightseeing"
    elif kind == "fare":
        block = None                                  # fares add their own travel blocks
        if state.offline_mode:
            return fail("You are offline.", 503)
        leg = str(data.get("leg") or "")
        if state.is_multi() and ">" in leg:
            a_id, b_id = leg.split(">", 1)
            if a_id not in CITIES or b_id not in CITIES:
                return fail("Unknown leg")
            options = services.estimate_fares(a_id, b_id, state.adults, state.children_under_10, one_way=True)
            option = next((o for o in options if o["id"] == item_id), None)
            if not option:
                return fail("That fare is no longer available. Refresh results.")
            if not state.set_leg_fare(a_id, b_id, option, option["total"]):
                return fail("That leg is no longer on your trip plan. Refresh results.")
            error, msg = None, f"{option['carrier']} added for {CITIES[a_id]['name']} → {CITIES[b_id]['name']}"
        else:
            options = services.estimate_fares(state.from_city, state.to_city, state.adults, state.children_under_10)
            option = next((o for o in options if o["id"] == item_id), None)
            if not option:
                return fail("That fare is no longer available. Refresh results.")
            state.add_fare(option)
            error, msg = None, f"{option['carrier']} outbound + return added"
    else:
        return fail("Unknown item type")
    if error:
        return fail(error, count=state.item_count())
    # Recommender signal: pre-booking counts as a booking, everything else as an add
    action = "booking" if kind == "stay" and data.get("prebook") else "add"
    city = block["city"] if kind != "fare" and block is not None else state.to_city
    recommender.log_city(state, city, action)
    return ok(message=msg, count=state.item_count())


@app.post("/api/updates/read")
def api_updates_read():
    """Dismiss one owner update (id) or all of them."""
    current_state().mark_updates_read(payload().get("id"))
    return ok()


@app.post("/api/itinerary/day-item")
def api_day_item():
    state = current_state()
    data = payload()
    text = (data.get("text") or "").strip()
    if not text:
        return fail("Write what you plan to do.")
    block = state.add_day_item(data.get("date", state.selected_date), text[:120],
                               data.get("kind", "activity"), data.get("time", ""), data.get("city", ""))
    state.selected_date = data.get("date", state.selected_date)
    return ok(block_id=block["id"])


@app.post("/api/itinerary/event/remove")
def api_event_remove():
    data = payload()
    state = current_state()
    block = state.find_block(data.get("block_id"))
    event = next((e for e in block["events"] if e["id"] == data.get("event_id")), None) if block else None
    _, booking = state.owner_booking_for(event)
    if booking and booking["status"] in ("Pending", "Confirmed") and state.offline_mode:
        return fail("You are offline. Asking the owner to cancel a booking needs internet.", 503)
    outcome = state.remove_event(data.get("block_id"), data.get("event_id"))
    message = {"removed": "Item removed",
               "requested": "Cancellation request sent to the restaurant. It stays here until they answer.",
               "waiting": "Still waiting for the owner to answer your cancellation request."}[outcome]
    return ok(message=message, outcome=outcome)


@app.post("/api/itinerary/sight")
def api_sight():
    data = payload()
    state = current_state()
    name = (data.get("name") or "").strip()
    if data.get("action") == "remove":
        state.remove_sight_name(data.get("block_id"), name)
    else:
        if not name:
            return fail("Type a sightseeing stop first.")
        state.add_sight_name(data.get("block_id"), name[:60])
    return ok()


@app.post("/api/itinerary/dining/remove")
def api_dining_remove():
    data = payload()
    current_state().remove_dining_name(data.get("block_id"), data.get("name"))
    return ok()


@app.post("/api/itinerary/notes")
def api_notes():
    data = payload()
    current_state().set_notes(data.get("block_id"), data.get("notes", ""))
    return ok(message="Notes saved")


@app.post("/api/itinerary/block/remove")
def api_block_remove():
    """Trash icon (Edit mode). First call returns the preview for the Remove / Keep sheet;
    confirm=true removes it, sending cancellation requests for live owner bookings."""
    state = current_state()
    data = payload()
    confirm = bool(data.get("confirm"))
    block = state.find_block(data.get("block_id"))
    if confirm and state.offline_mode and block and state.removal_preview(block)["cancel"]:
        return fail("You are offline. Asking the owner to cancel a booking needs internet.", 503)
    result, error = state.delete_block(data.get("block_id"), confirm=confirm)
    if error or result is None:
        return fail(error or "That block is no longer in your itinerary.", count=state.item_count())
    if not result["done"]:
        return ok(needs_confirm=True, preview=result["preview"], count=state.item_count())
    return ok(message=removal_message(state, result), count=state.item_count(), requests=len(result["requests"]))


@app.post("/api/payments/pay")
@needs_network
def api_pay():
    """Mock payment for a hotel cancellation fee. No real money moves; paid fees are not refunded."""
    state = current_state()
    data = payload()
    payment = state.find_payment(data.get("id"))
    if not payment:
        return fail("Payment not found")
    if payment["status"] != "Due":
        return fail(f"Already paid on {services.nice_date(payment['paid_on'], '%d %b %Y')} (receipt {payment['receipt']}).")
    method = data.get("method")
    if method not in PAY_METHODS:
        return fail("Choose how to pay.")
    state.pay(payment["id"], PAY_METHODS[method])
    return ok(message=f"Paid PKR {payment['amount']:,} to {payment['payee']} · receipt {payment['receipt']}",
              receipt=payment["receipt"])


PAY_METHODS = {"card": "Card •••• 4242 (mock)", "jazzcash": "JazzCash (mock)", "easypaisa": "Easypaisa (mock)"}


@app.post("/api/itinerary/offline-cache")
def api_offline_cache():
    cached = current_state().toggle_offline_cache(payload().get("block_id"))
    return ok(cached=cached)


@app.post("/api/itinerary/select-date")
def api_select_date():
    state = current_state()
    date = payload().get("date", "")
    try:
        dt.datetime.strptime(date, "%Y-%m-%d")
    except ValueError:
        return fail("Invalid date")
    state.selected_date = date
    block = state.block_for_date(date)
    return ok(date=date, block_id=block["id"] if block else None)


@app.post("/api/itinerary/leg")
def api_leg():
    state = current_state()
    leg = payload().get("leg", "")
    state.active_leg = "" if leg == state.active_leg else leg
    return ok(active_leg=state.active_leg)


# ---------------------------------------------------------------------------
# UI toggles: accessibility, sidebar, edit mode, offline simulation
# ---------------------------------------------------------------------------
TOGGLES = {"accessibility_mode", "speak_aloud", "sidebar_open", "edit_mode", "offline_mode"}


@app.post("/api/ui")
def api_ui():
    state = current_state()
    data = payload()
    key = data.get("key")
    if key not in TOGGLES:
        return fail("Unknown setting")
    value = (not getattr(state, key)) if "value" not in data else bool(data["value"])
    setattr(state, key, value)
    return ok(key=key, value=value)


@app.post("/api/reset")
def api_reset():
    """Prototype bar: start this trip again. In demo mode the shared restaurant + hotel reset too."""
    empty = bool(payload().get("empty"))
    current_state()                                  # makes sure the session has an id
    user = current_user()
    if user:
        state_store.reset_user_state(user["id"], empty=empty)
    else:
        reset_state(session["sid"], empty=empty)
    if app.config["DEMO_MODE"]:
        state_store.reset_world()
    return ok()


# ---------------------------------------------------------------------------
# Utility panel: Profile, Change Password, Share, Calendar, Invite
# ---------------------------------------------------------------------------
@app.post("/api/profile")
@needs_account
def api_profile():
    state = own_state()
    data = payload()
    name = " ".join((data.get("name") or "").split())
    phone = (data.get("phone") or "").strip()
    if len(name) < 2:
        return fail("Name must have at least 2 characters.")
    if phone and services.validate_contact(phone) != "phone":
        return fail("Use a Pakistani mobile number like 0300-1234567.")
    user = current_user()
    if user is None:                                  # needs_account already checked; keeps the types honest
        return fail("Please sign in first.", 401, needs_signin=True)
    db.update_profile(user["id"], name, phone)
    state.profile.update(name=name, phone=phone)
    return ok(message="Profile updated", profile=state.profile)


@app.post("/api/password")
@needs_account
@needs_network
def api_password():
    """Change (or, for a Google-only account, set) the password. Checked against the stored hash."""
    state = own_state()
    user = current_user()
    if user is None:
        return fail("Please sign in first.", 401, needs_signin=True)
    data = payload()
    new, current = data.get("new", ""), data.get("current", "")
    if user["password_hash"] and not db.check_password(user, current):
        return fail("Current password is incorrect.")
    if current and new == current:
        return fail("New password must be different from the current one.")
    problem = services.password_problem(new, data.get("confirm", ""))
    if problem:
        return fail(problem)
    db.set_password(user["id"], new)
    state.profile["has_password"] = True
    return ok(message="Password changed successfully" if user["password_hash"] else "Password set. You can now also sign in with email.")


@app.post("/api/share")
@needs_account
@needs_network
def api_share():
    token = create_share_token(current_state())
    link = url_for("shared", token=token, _external=True)
    return ok(token=token, url=link)


@app.post("/api/invite")
@needs_account
@needs_network
def api_invite():
    """Invite a family member by email or mobile. "Can edit" lets their account edit this trip;
    the invite link goes out by WhatsApp or email (notifier.py)."""
    if session.get("trip_of"):
        return fail("Only the trip owner can invite people.", 403)
    state = current_state()
    data = payload()
    contact = (data.get("contact") or "").strip()
    kind = services.validate_contact(contact)
    if not kind:
        return fail("Enter a valid email or Pakistani mobile number (03XX-XXXXXXX).")
    if any(i["contact"].lower() == contact.lower() for i in state.invites):
        return fail("This person is already invited.")
    if contact.lower() in ((state.profile.get("email") or "").lower(), state.profile.get("phone") or "-"):
        return fail("That's you. Invite someone else.")
    invite = state_store.create_invite(state, contact, kind, data.get("role") == "edit")
    link = url_for("join_trip", token=invite["token"], _external=True)
    sent = notifier.invite(state.outbox, contact, kind, state.profile.get("name", "A traveller"), invite["role"],
                           link, state.owner_key)
    channel = "WhatsApp" if kind == "phone" else "email"
    status = sent[0]["status"] if sent else "Not set up"
    message = (f"Invite sent by {channel}" if status in ("Sending", "Sent") else
               f"Invite added. {channel.capitalize()} isn't set up, so share this link yourself: {link}")
    return ok(invite=public_invite(invite), invites=[public_invite(i) for i in state.invites], link=link,
              message=message)


def public_invite(invite):
    return {k: invite.get(k) for k in ("id", "contact", "via", "role", "status", "member_name")}


@app.post("/api/invite/remove")
def api_invite_remove():
    if session.get("trip_of"):
        return fail("Only the trip owner can remove people.", 403)
    state = current_state()
    state.invites = [i for i in state.invites if i["id"] != payload().get("id")]
    return ok(invites=[public_invite(i) for i in state.invites])


@app.get("/join/<token>")
def join_trip(token):
    """A family member opens their invite link. "Can edit" switches them to the shared trip."""
    owner_state, invite = state_store.trip_for_invite(token)
    if owner_state is None:
        return render_template("join.html", view="join", problem="This invite link is not valid any more. "
                               "Ask the trip owner to invite you again."), 404
    user = current_user()
    if not user:
        return redirect(url_for("auth.login", next=request.path))
    if f"u:{user['id']}" == owner_state.owner_key:
        session.pop("trip_of", None)
        return redirect(url_for("itinerary"))
    if user["role"] != "traveller" or not state_store.invite_matches(invite, user):
        return render_template("join.html", view="join", problem=f"This invite was sent to {invite['contact']}. "
                               "Sign in with the account that uses that email or mobile number."), 403
    with WRITE_LOCK:
        state_store.accept_invite(owner_state, invite, user)
        state_store.save_user_state(owner_state)
        if invite["role"] == "Can edit":
            session["trip_of"] = int(owner_state.owner_key[2:])
            return redirect(url_for("itinerary"))
        token = create_share_token(owner_state)
    return redirect(url_for("shared", token=token))


@app.post("/api/trip/switch")
@needs_account
def api_trip_switch():
    """Switch between your own trip and a family member's trip you can edit."""
    user = current_user()
    owner_id = payload().get("owner")
    if owner_id in (None, "", "mine") or owner_id == user["id"]:
        session.pop("trip_of", None)
        return ok(message="Back to your own trip")
    if not any(oid == owner_id for oid, _ in state_store.family_trips(user["id"])):
        return fail("You can't edit that trip.", 403)
    session["trip_of"] = owner_id
    return ok(message=f"Editing {state_store.state_for_user(owner_id).profile['name']}'s trip")


# ---------------------------------------------------------------------------
# Messages outbox: WhatsApp / email about bookings, cancellations and invites
# ---------------------------------------------------------------------------
def visible_messages():
    """Owners see their business's messages; a traveller sees the ones about their own trip."""
    user, state = current_user(), current_state()
    if user and user["role"] in ("restaurant", "hotel"):
        return [m for m in state.outbox if m.get("kind") == user["role"]]
    keys = {state.owner_key, own_state().owner_key}
    return [m for m in state.outbox if m.get("traveller") in keys]


# ---------------------------------------------------------------------------
# In-app User Guide (USER_GUIDE.md): each role sees only its own sections
# ---------------------------------------------------------------------------
def guide_role():
    """The signed-in owner's role, else traveller. In demo mode ?role= previews another role."""
    user = current_user()
    role = user["role"] if user and user["role"] in guide.ROLES else "traveller"
    asked = request.args.get("role")
    if app.config["DEMO_MODE"] and asked in guide.ROLES:
        role = asked
    return role


@app.route("/guide")
def user_guide():
    role = guide_role()
    image_url = lambda name: url_for("guide_image", name=name)
    return render_template("guide.html", view="guide", role=role, role_titles=guide.ROLE_TITLES,
                           sections=guide.for_role(role, image_url),
                           owner_view=role if role != "traveller" else "")


@app.route("/guide/img/<name>")
def guide_image(name):
    return send_from_directory(guide.SCREENSHOTS, name, max_age=3600)


@app.route("/outbox")
def outbox():
    return render_template("outbox.html", view="outbox", messages=visible_messages(),
                           channels=notifier.channel_status())


@app.post("/api/outbox/retry")
def api_outbox_retry():
    """Send a Failed / Not set up message again (e.g. after adding the keys to .env)."""
    allowed = {m["id"] for m in visible_messages()}
    message_id = payload().get("id")
    if message_id not in allowed:
        return fail("Message not found", 404)
    entry = notifier.retry(current_state().outbox, message_id)
    return ok(status=entry["status"], message=f"{entry['status']}: {entry['error']}" if entry["error"] else entry["status"])


# ---------------------------------------------------------------------------
# In-app notifications (the bell): owners see their business's, travellers their own
# ---------------------------------------------------------------------------
def notification_role():
    user = current_user()
    if owner_side():
        return owner_side()
    return user["role"] if user and user["role"] in ("restaurant", "hotel") else "traveller"


def bell_context(state):
    """The bell on every screen. Owners: bookings waiting for their answer (the number) plus
    notifications (a dot when only those are new). Travellers: unread notifications (the number)."""
    role = notification_role()
    notifications = state.notifications_for(role)
    unread = sum(1 for n in notifications if not n["read"])
    alerts = []
    if role == "restaurant":
        alerts = [{"id": b["id"], "who": b["name"], "status": b["status"],
                   "what": f"{b['party']} people · {services.nice_date(b['date'], '%a %d %b')}, "
                           f"{restaurant_service.ampm(b['time'])}"}
                  for b in state.current_bookings if b["status"] in ("Pending", state_store.CANCEL_REQUESTED)]
    elif role == "hotel":
        alerts = [{"id": b["id"], "who": b["guest"], "status": b["status"],
                   "what": f"Rm {b['room']} · {hotel_service.booking_dates(b)[0].strftime('%a %d %b')}, "
                           f"{b['nights']} night{'s' if b['nights'] != 1 else ''}"}
                  for b in state.hotel_bookings if b["status"] in ("Pending", state_store.CANCEL_REQUESTED)]
    count = len(alerts) if role != "traveller" else unread
    return {"role": role, "unread": unread, "alerts": alerts, "count": count,
            "dot": role != "traveller" and not count and unread > 0,
            "dashboard": {"restaurant": "restaurant_dashboard.dashboard", "hotel": "hotel_dashboard.dashboard"}.get(role)}


@app.post("/api/notifications/read")
def api_notifications_read():
    role = payload().get("role") or notification_role()
    if role in ("restaurant", "hotel") and owner_role_required(role) is not None:
        return fail("Sign in as the owner to do this.", 403)
    current_state().mark_notifications_read(role)
    return ok()


@app.post("/api/calendar/sync")
@needs_account
@needs_network
def api_calendar_sync():
    state = current_state()
    if not payload().get("consent"):
        return fail("Allow calendar access to continue (PRD assumption 10).")
    state.calendar_synced = True
    state.calendar_synced_at = dt.datetime.now().strftime("%d %b %Y, %H:%M")
    return ok(synced_at=state.calendar_synced_at, events=services.calendar_events(state))


@app.post("/api/calendar/disconnect")
def api_calendar_disconnect():
    state = current_state()
    state.calendar_synced = False
    state.calendar_synced_at = ""
    return ok()


@app.get("/api/calendar/events")
def api_calendar_events():
    return jsonify(services.calendar_events(current_state()))


@app.get("/api/calendar.ics")
def api_calendar_ics():
    return Response(services.build_ics(current_state()), mimetype="text/calendar",
                    headers={"Content-Disposition": "attachment; filename=our-travel-itinerary.ics"})


if __name__ == "__main__":
    app.run(debug=True, port=int(os.environ.get("PORT", 5000)))
