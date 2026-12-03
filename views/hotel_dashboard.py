"""
views/hotel_dashboard.py
Hotel Owner Dashboard (tabs: Dashboard / Rooms / Calendar) and its endpoints:
Real-Time Occupancy, Incoming Booking Alerts (accept / decline / view),
Daily Rates Controls (per date, Reset / Apply Rates) and Room Status toggles.
PRD: hotel owners update availability in near real time to avoid overbooking,
and get notified about new bookings.
"""

import datetime as dt

from flask import Blueprint, render_template, request

import hotel_service as hs
import services
import reviews
from helpers import current_state, fail, ok, payload
from mock_data import ROOM_TYPES

bp = Blueprint("hotel_dashboard", __name__)

ROOM_ACTIONS = {"available", "closed", "booked"}   # owner can set these by hand


def booking_view(state, b):
    start, end = hs.booking_dates(b)
    same_month = start.month == end.month
    dates = start.strftime("%b %d") if b["nights"] == 1 else (
        f"{start.strftime('%b %d')}–{end.strftime('%d') if same_month else end.strftime('%b %d')}")
    return dict(b, type_name=hs.TYPE_BY_ID[b["type"]]["name"], dates=dates,
                end=end.isoformat(), total=hs.booking_total(state, b))


def hotel_context(state):
    rate_date = request.args.get("date") or state.hotel_rate_date
    if not hs.in_window(rate_date):
        rate_date = hs.today().isoformat()
    state.hotel_rate_date = rate_date
    bookings = [booking_view(state, b) for b in state.hotel_bookings]
    pending = [b for b in bookings if b["status"] == "Pending"]
    rooms = [dict(r, type_name=hs.TYPE_BY_ID[r["type"]]["name"], type_short=hs.TYPE_BY_ID[r["type"]]["short"],
                  status_text=hs.STATUS_TEXT[r["status"]], locked=r["status"] in hs.OCCUPIED)
             for r in state.hotel_rooms]
    by_type = []
    for t in ROOM_TYPES:
        group = [r for r in state.hotel_rooms if r["type"] == t["id"]]
        by_type.append(dict(t, **hs.occupancy(group)))
    # Calendar tab: one month of the booking window at a time (?month=YYYY-MM)
    months = hs.window_months()
    try:
        month = tuple(int(x) for x in request.args.get("month", "").split("-"))
    except ValueError:
        month = ()
    if month not in months:
        month = months[0]
    i = months.index(month)
    calendar = []
    for d in hs.month_days(*month):
        day = dt.date.fromisoformat(d)
        calendar.append({
            "date": d, "label": day.strftime("%a %d %b"),
            "arrivals": [b for b in bookings if b["start"] == d and b["status"] != "Declined"],
            "in_house": sum(1 for b in state.hotel_bookings if b["status"] == "Confirmed" and hs.overlaps(b, day, day + dt.timedelta(days=1))),
            "rates": [{"type": t["name"], "rate": hs.rate_for(state, d, t["id"]),
                       "override": t["id"] in state.daily_rates.get(d, {})} for t in ROOM_TYPES],
        })
    return {
        "tab": request.args.get("tab", "dashboard"),
        "hotel": state.hotel_profile,
        "occ": hs.occupancy(state.hotel_rooms),
        "by_type": by_type,
        "bookings": bookings,
        "pending": pending,
        "pending_count": len(pending),
        "rooms": rooms,
        "rate_date": rate_date,
        "rate_min": hs.today().isoformat(),
        "rate_max": services.booking_horizon().isoformat(),
        "window_end": services.booking_horizon(),
        "window_months": services.BOOKING_WINDOW_MONTHS,
        "cal_month": dt.date(month[0], month[1], 1),
        "cal_prev": "%d-%02d" % months[i - 1] if i > 0 else None,
        "cal_next": "%d-%02d" % months[i + 1] if i + 1 < len(months) else None,
        "rates": [dict(t, rate=hs.rate_for(state, rate_date, t["id"]), base=state.room_rates[t["id"]],
                       override=t["id"] in state.daily_rates.get(rate_date, {})) for t in ROOM_TYPES],
        "rate_step": hs.STEP,
        "calendar": calendar,
    }


@bp.route("/hotel")
def dashboard():
    state = current_state()
    return render_template("hotel/dashboard.html", view="hotel_dashboard", **hotel_context(state),
                           **reviews.template_context(state, "stay", state.hotel_profile["id"], owner=True, limit=3))


@bp.post("/api/hotel/rates")
def api_apply_rates():
    state = current_state()
    data = payload()
    date = data.get("date")
    if not hs.in_window(date):
        return fail(f"Pick a date between today and {services.booking_horizon().strftime('%d %b %Y')} "
                    f"({services.BOOKING_WINDOW_MONTHS} months ahead).")
    rates = {}
    for t in ROOM_TYPES:
        rate = hs.clean_rate((data.get("rates") or {}).get(t["id"]))
        if rate is None:
            return fail(f"{t['name']} rate must be between PKR {hs.MIN_RATE:,} and PKR {hs.MAX_RATE:,}.")
        rates[t["id"]] = rate
    if not rates["standard"] < rates["deluxe"] < rates["suite"]:
        return fail("Rates should rise from Standard to Deluxe to Suite.")
    state.apply_rates(date, rates)
    label = dt.date.fromisoformat(date).strftime("%a %d %b")
    return ok(message=f"Rates applied for {label}: " + ", ".join(f"{t['name']} PKR {rates[t['id']]:,}" for t in ROOM_TYPES))


@bp.post("/api/hotel/rates/reset")
def api_reset_rates():
    state = current_state()
    date = payload().get("date")
    state.reset_rates(date)
    return ok(message="Rates for this date reset to the base rates",
              rates={t["id"]: state.room_rates[t["id"]] for t in ROOM_TYPES})


@bp.post("/api/hotel/bookings/decide")
def api_decide():
    state = current_state()
    data = payload()
    existing = state.find_hotel_booking(data.get("id"))
    if not existing:
        return fail("Booking not found")
    if existing["status"] != "Pending":
        return fail(f"This booking was already {existing['status'].lower()}.")
    booking = state.decide_hotel_booking(existing["id"], bool(data.get("accept")))
    verb = "accepted" if booking["status"] == "Confirmed" else "declined"
    return ok(message=f"{booking['guest']} · Rm {booking['room']} {verb}. Guest notified.")


@bp.post("/api/hotel/rooms/status")
def api_room_status():
    state = current_state()
    data = payload()
    status = data.get("status")
    try:
        number = int(data.get("number"))
    except (TypeError, ValueError):
        return fail("Unknown room")
    room = state.find_room(number)
    if not room:
        return fail("Unknown room")
    if status not in ROOM_ACTIONS:
        return fail("Unknown room status")
    if status == "closed" and room["status"] in hs.OCCUPIED:
        return fail(f"Rm {number} has a guest. Check them out before closing the room.")
    state.set_room_status(number, status)
    text = {"available": "is available for booking", "closed": "is closed (not sold to travellers)",
            "booked": "is marked booked (walk-in)"}[status]
    return ok(message=f"Rm {number} {text}", occupancy=hs.occupancy(state.hotel_rooms))


@bp.post("/api/hotel/view-as-traveller")
def api_view_as_traveller():
    """Demo shortcut: set a trip to Islamabad so the owner can see the traveller's Stays card."""
    from flask import url_for
    state = current_state()
    if state.from_city == "islamabad":
        state.from_city = "karachi"
    state.to_city = "islamabad"
    return ok(url=url_for("results", tab="stays"))
