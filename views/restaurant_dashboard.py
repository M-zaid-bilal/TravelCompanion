"""
views/restaurant_dashboard.py
Clean Restaurant Dashboard (Restaurant Owner / Vendor) and the JSON endpoints it
uses: operating hours, bookings, promotions, plus the traveller "Book table"
endpoint that feeds the owner's Current Bookings list.
"""

import datetime as dt

from flask import Blueprint, render_template, url_for

import recommender
import restaurant_service as rs
import reviews
import services
from views.auth import return_to_traveller
from helpers import current_state, fail, needs_network, ok, payload
from state import CANCEL_REQUESTED
from views.owner_context import owner_context

bp = Blueprint("restaurant_dashboard", __name__)

PROMOTE_DAYS = (1, 3, 7, 14)
AUDIENCES = ("Travellers to Karachi", "All travellers")


@bp.route("/restaurant")
def dashboard():
    state = current_state()
    return render_template("restaurant/dashboard.html", view="restaurant_dashboard", **owner_context(state),
                           **reviews.template_context(state, "dining", state.restaurant_profile["id"], owner=True, limit=3))


# ---------------------------------------------------------------------------
# Operating hours (shared Edit sheet on both owner screens)
# ---------------------------------------------------------------------------
@bp.post("/api/restaurant/hours")
def api_hours():
    state = current_state()
    error = state.update_hours(payload().get("hours"))
    if error:
        return fail(error)
    return ok(message="Operating hours updated", summary=rs.hours_summary(state.operating_hours))


# ---------------------------------------------------------------------------
# Bookings
# ---------------------------------------------------------------------------
@bp.post("/api/restaurant/bookings/confirm-all")
def api_confirm_all():
    state = current_state()
    changed = state.confirm_all_bookings()
    if not changed:
        return ok(message="All bookings were already confirmed", changed=0)
    return ok(message=f"{changed} booking{'s' if changed != 1 else ''} confirmed. Guests will get an SMS.", changed=changed)


@bp.post("/api/restaurant/bookings/status")
def api_booking_status():
    data = payload()
    status = data.get("status")
    if status not in ("Confirmed", "Declined", "Pending"):
        return fail("Unknown booking status")
    state = current_state()
    existing = state.find_booking(data.get("id"))
    if not existing:
        return fail("Booking not found")
    if existing["status"] in (CANCEL_REQUESTED, "Cancelled"):
        return fail("The guest asked to cancel this booking. Approve the cancellation or keep the booking.")
    booking = state.set_booking_status(existing["id"], status)
    return ok(message=f"{booking['name']}'s booking {status.lower()}")


@bp.post("/api/restaurant/bookings/cancellation")
def api_booking_cancellation():
    """Owner answers a traveller's request to cancel a table: approve, or keep the booking."""
    state = current_state()
    data = payload()
    existing = state.find_booking(data.get("id"))
    if not existing:
        return fail("Booking not found")
    if existing["status"] != CANCEL_REQUESTED:
        return fail(f"There is no cancellation request on this booking (it is {existing['status'].lower()}).")
    booking = state.decide_table_cancellation(existing["id"], bool(data.get("approve")))
    if booking["status"] == "Cancelled":
        return ok(message=f"{booking['name']}'s table cancelled. Guest notified.")
    return ok(message=f"{booking['name']}'s table kept as {booking['status'].lower()}. Guest notified.")


@bp.post("/api/restaurant/book")
@needs_network
def api_book_table():
    """Traveller side: Customer -> Dining -> Ali's Kitchen -> Book table."""
    state = current_state()
    data = payload()
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    try:
        party = int(data.get("party", 0))
        date = dt.date.fromisoformat(data.get("date", ""))
    except (TypeError, ValueError):
        return fail("Choose a valid date and party size.")
    time = data.get("time", "")
    if len(name) < 2:
        return fail("Please enter the guest name.")
    if not 1 <= party <= 20:
        return fail("Party size must be between 1 and 20.")
    if services.validate_contact(phone) != "phone":
        return fail("Use a Pakistani mobile number like 0300-1234567.")
    window_error = services.booking_window_error(date, what="Table bookings")
    if window_error:
        return fail(window_error)
    if not rs.TIME_RE.match(time):
        return fail("Choose an arrival time.")
    day = state.operating_hours[date.weekday()]
    if not rs.is_open_at(day, time):
        return fail(f"Ali's Kitchen is open {rs.day_hours_text(day)} on {day['day']}. Pick a time inside those hours.")
    booking = state.add_booking(name, party, phone, date.isoformat(), time, from_traveller=True)
    recommender.log_city(state, state.restaurant_profile["city"], "booking")
    return ok(message=f"Table for {party} requested for {date.strftime('%a %d %b')}, {rs.ampm(time)}. The restaurant will confirm; you'll see it in your itinerary.",
              booking=booking)


# ---------------------------------------------------------------------------
# Promote popular dishes / menu items
# ---------------------------------------------------------------------------
@bp.post("/api/restaurant/promote")
def api_promote():
    state = current_state()
    data = payload()
    item_ids = [i for i in data.get("item_ids", []) if state.find_menu_item(i)]
    if not item_ids:
        return fail("Pick at least one dish to promote.")
    sold_out = [state.find_menu_item(i)["name"] for i in item_ids if not state.find_menu_item(i)["available"]]
    if sold_out:
        return fail(f"{', '.join(sold_out)} is marked sold out. Make it available first.")
    try:
        days = int(data.get("days", 3))
    except (TypeError, ValueError):
        days = 0
    if days not in PROMOTE_DAYS:
        return fail("Choose 1, 3, 7 or 14 days.")
    audience = data.get("audience", AUDIENCES[0])
    if audience not in AUDIENCES:
        return fail("Choose who should see the promotion.")
    promotion = state.promote(item_ids, days, audience)
    names = [state.find_menu_item(i)["name"] for i in item_ids]
    return ok(message=f"Promoting {', '.join(names)} to {audience.lower()} for {days} day{'s' if days != 1 else ''}",
              promotion=promotion)


@bp.post("/api/restaurant/promote/end")
def api_promote_end():
    current_state().end_promotion(payload().get("id"))
    return ok(message="Promotion stopped")


@bp.post("/api/restaurant/view-as-traveller")
def api_view_as_traveller():
    """Demo shortcut: set a trip to Karachi so the owner can see the traveller's Dining card."""
    return_to_traveller()          # demo mode: back to the traveller who switched to this owner
    state = current_state()
    if state.from_city == "karachi":
        state.from_city = "lahore"
    state.to_city = "karachi"
    return ok(url=url_for("results", tab="dining"))
