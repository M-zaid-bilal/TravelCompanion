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
from views.auth import return_to_traveller
from helpers import current_state, fail, ok, payload
from mock_data import ROOM_TYPES
from state import CANCEL_REQUESTED

bp = Blueprint("hotel_dashboard", __name__)

ROOM_ACTIONS = {"available", "closed", "booked"}   # owner can set these by hand


def booking_view(state, b):
    start, end = hs.booking_dates(b)
    same_month = start.month == end.month
    dates = start.strftime("%b %d") if b["nights"] == 1 else (
        f"{start.strftime('%b %d')}–{end.strftime('%d') if same_month else end.strftime('%b %d')}")
    if b["status"] == "Cancelled":
        # the payment itself lives in the traveller's account; the booking records whether it was paid
        fee_text = (f"Fee PKR {b['cancel_fee']:,} · {'paid' if b.get('fee_paid') else 'unpaid'}"
                    if b.get("cancel_fee") else "No charge")
    else:
        fee_text = ""
    return dict(b, type_name=hs.TYPE_BY_ID[b["type"]]["name"], dates=dates,
                end=end.isoformat(), total=hs.booking_total(state, b), fee_text=fee_text,
                # Walk-in / phone guests pay at the desk; online guests only ever pay a cancellation fee in the app
                pays_at_desk=b["source"] != "Online")


def hotel_context(state):
    rate_date = request.args.get("date") or state.hotel_rate_date
    if not hs.in_window(rate_date):
        rate_date = hs.today().isoformat()
    state.hotel_rate_date = rate_date
    bookings = [booking_view(state, b) for b in state.hotel_bookings]
    pending = [b for b in bookings if b["status"] == "Pending"]
    cancel_requests = [b for b in bookings if b["status"] == CANCEL_REQUESTED]
    rooms = [dict(r, type_name=hs.TYPE_BY_ID[r["type"]]["name"], type_short=hs.TYPE_BY_ID[r["type"]]["short"],
                  status_text=hs.STATUS_TEXT[r["status"]] + (" · not for sale" if r.get("stop_sale") else ""),
                  locked=r["status"] in hs.OCCUPIED)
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
            "arrivals": [b for b in bookings if b["start"] == d and b["status"] not in ("Declined", "Cancelled")],
            "in_house": sum(1 for b in state.hotel_bookings if hs.is_confirmed(b) and hs.overlaps(b, day, day + dt.timedelta(days=1))),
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
        "cancel_requests": cancel_requests,
        "alert_count": len(pending) + len(cancel_requests),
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


@bp.post("/api/hotel/bookings/cancellation")
def api_cancellation():
    """Owner answers a traveller's cancellation request: approve, or keep the booking."""
    state = current_state()
    data = payload()
    existing = state.find_hotel_booking(data.get("id"))
    if not existing:
        return fail("Booking not found")
    if existing["status"] != CANCEL_REQUESTED:
        return fail(f"There is no cancellation request on this booking (it is {existing['status'].lower()}).")
    approve = bool(data.get("approve"))
    fee = 0
    if approve:
        total = hs.booking_total(state, existing)
        charge = data.get("charge", "none")
        if charge == "full":
            fee = total
        elif charge == "custom":
            try:
                fee = int(round(float(data.get("fee"))))
            except (TypeError, ValueError):
                return fail("Enter the cancellation fee in PKR.")
            if not 1 <= fee <= total:
                return fail(f"The fee must be between PKR 1 and the full stay, PKR {total:,}.")
        elif charge != "none":
            return fail("Choose no charge, full charge or a custom fee.")
    booking = state.decide_hotel_cancellation(existing["id"], approve, fee)
    if booking["status"] == "Cancelled":
        charged = f"Fee PKR {fee:,} sent to the guest to pay" if fee else "No charge"
        return ok(message=f"{booking['guest']} · Rm {booking['room']} cancelled. {charged}. Room released, guest notified.")
    return ok(message=f"{booking['guest']} · Rm {booking['room']} kept as {booking['status'].lower()}. Guest notified.")


@bp.post("/api/hotel/bookings/paid")
def api_paid_at_desk():
    """Walk-in / phone booking paid at the desk (cash or cheque)."""
    state = current_state()
    booking = state.find_hotel_booking(payload().get("id"))
    if not booking:
        return fail("Booking not found")
    if booking["source"] == "Online":
        return fail("Online bookings aren't paid at the desk in this prototype; only a cancellation fee is paid in the app.")
    if booking["status"] in ("Declined", "Cancelled"):
        return fail(f"This booking was {booking['status'].lower()}.")
    if booking.get("paid_at_desk"):
        return fail("Already marked paid at the desk.")
    state.mark_paid_at_desk(booking["id"])
    return ok(message=f"{booking['guest']} · Rm {booking['room']} marked paid at the desk "
                      f"(PKR {hs.booking_total(state, booking):,})")


@bp.post("/api/hotel/rooms/paid")
def api_room_paid():
    """A walk-in guest in a room (no booking record) paid at the desk."""
    state = current_state()
    try:
        number = int(payload().get("number"))
    except (TypeError, ValueError):
        return fail("Unknown room")
    room = state.find_room(number)
    if not room:
        return fail("Unknown room")
    if room["status"] != "booked":
        return fail(f"Rm {number} has no walk-in guest.")
    state.mark_room_paid_at_desk(number)
    return ok(message=f"Rm {number}: walk-in marked paid at the desk")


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
    was_walk_in, paid = room["status"] == "booked", bool(room.get("paid_at_desk"))
    off_sale = bool(room.get("stop_sale"))
    checkout = status == "available" and room["status"] in hs.OCCUPIED
    state.set_room_status(number, status)
    if checkout:
        note = "" if not was_walk_in else (" Paid at the desk." if paid else
                                           " Payment was not marked as received at the desk.")
        after = "closed (you stopped selling it)" if off_sale else "available"
        return ok(message=f"Rm {number} checked out and {after}.{note}", occupancy=hs.occupancy(state.hotel_rooms))
    text = {"available": "is available for booking", "closed": "is closed (not sold to travellers)",
            "booked": "is marked booked (walk-in)"}[status]
    return ok(message=f"Rm {number} {text}", occupancy=hs.occupancy(state.hotel_rooms))


@bp.post("/api/hotel/rooms/sale")
def api_room_sale():
    """ON/OFF on a room with a guest today: stop or resume selling it for new bookings.
    (A free room uses /api/hotel/rooms/status: available / closed.)"""
    state = current_state()
    data = payload()
    try:
        number = int(data.get("number"))
    except (TypeError, ValueError):
        return fail("Unknown room")
    room = state.find_room(number)
    if not room:
        return fail("Unknown room")
    if room["status"] not in hs.OCCUPIED:
        return fail(f"Rm {number} has no guest today. Use the switch to open or close it.")
    on = bool(data.get("on"))
    state.set_room_sale(number, on)
    text = ("is on sale again for new bookings" if on else
            "won't be sold for new bookings. The current guest stays; it closes when they check out")
    return ok(message=f"Rm {number} {text}.", occupancy=hs.occupancy(state.hotel_rooms))


@bp.post("/api/hotel/view-as-traveller")
def api_view_as_traveller():
    """Demo shortcut: set a trip to Islamabad so the owner can see the traveller's Stays card."""
    from flask import url_for
    return_to_traveller()          # demo mode: back to the traveller who switched to this owner
    state = current_state()
    if state.from_city == "islamabad":
        state.from_city = "karachi"
    state.to_city = "islamabad"
    return ok(url=url_for("results", tab="stays"))
