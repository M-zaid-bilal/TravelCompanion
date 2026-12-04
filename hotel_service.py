"""
hotel_service.py
Pure helper logic for the Hotel Owner side: daily rates, occupancy, booking
date ranges, room availability for a stay, and the live summary travellers
see on Margalla View Hotel in Customer -> Stays.
"""

import datetime as dt

from mock_data import RATE_STEP, ROOM_TYPES
from services import booking_horizon

TYPE_BY_ID = {t["id"]: t for t in ROOM_TYPES}
OCCUPIED = {"booked", "booked_online", "held"}
STATUS_TEXT = {"available": "Available", "booked": "Booked", "booked_online": "Booked (online)",
               "held": "Held · pending", "closed": "Closed"}
MIN_RATE, MAX_RATE = 1000, 500000
HOLDS_ROOM = ("Pending", "Confirmed", "Cancel requested")


def is_confirmed(booking):
    """Confirmed, including while a cancellation request on it is still unanswered."""
    return booking["status"] == "Confirmed" or (booking["status"] == "Cancel requested"
                                                 and booking.get("cancel_prev") == "Confirmed")


def today():
    return dt.date.today()


def rate_for(state, date_iso, type_id):
    """Daily override if the owner applied one for that date, otherwise the base rate."""
    return state.daily_rates.get(date_iso, {}).get(type_id, state.room_rates[type_id])


def in_window(date_iso):
    """True if the date is between today and the end of the booking window."""
    try:
        day = dt.date.fromisoformat(date_iso or "")
    except ValueError:
        return False
    return today() <= day <= booking_horizon()


def month_days(year, month):
    """Bookable dates (today .. end of window) in one calendar month."""
    first = dt.date(year, month, 1)
    last = dt.date(year + (month == 12), month % 12 + 1, 1) - dt.timedelta(days=1)
    start, end = max(first, today()), min(last, booking_horizon())
    return [(start + dt.timedelta(days=i)).isoformat() for i in range((end - start).days + 1)]


def window_months():
    """(year, month) for every month the booking window touches."""
    months, day, last = [], today().replace(day=1), booking_horizon()
    while day <= last:
        months.append((day.year, day.month))
        day = (day + dt.timedelta(days=32)).replace(day=1)
    return months


def occupancy(rooms):
    occupied = sum(1 for r in rooms if r["status"] in OCCUPIED)
    total = len(rooms)
    return {"occupied": occupied, "total": total, "percent": round(100 * occupied / total) if total else 0,
            "available": sum(1 for r in rooms if r["status"] == "available"),
            "closed": sum(1 for r in rooms if r["status"] == "closed")}


def booking_dates(booking):
    start = dt.date.fromisoformat(booking["start"])
    return start, start + dt.timedelta(days=booking["nights"])


def overlaps(booking, start, end):
    b_start, b_end = booking_dates(booking)
    return b_start < end and start < b_end


def covers_today(booking):
    b_start, b_end = booking_dates(booking)
    return b_start <= today() < b_end


def free_rooms(state, type_id, start, end):
    """Rooms of a type with no clash for the stay. Rooms in use today only count if the stay starts later."""
    # A booking waiting for the owner to approve its cancellation still holds its room.
    taken = {b["room"] for b in state.hotel_bookings
             if b["status"] in HOLDS_ROOM and overlaps(b, start, end)}
    out = []
    for r in state.hotel_rooms:
        if r["type"] != type_id or r["status"] == "closed" or r.get("stop_sale") or r["number"] in taken:
            continue
        if start <= today() and r["status"] in OCCUPIED:
            continue
        out.append(r)
    return out


def clean_rate(value):
    try:
        rate = int(round(float(value) / 100.0)) * 100
    except (TypeError, ValueError, OverflowError):        # OverflowError: inf / 1e400
        return None
    return rate if MIN_RATE <= rate <= MAX_RATE else None


def booking_total(state, booking):
    start, _ = booking_dates(booking)
    return sum(rate_for(state, (start + dt.timedelta(days=i)).isoformat(), booking["type"])
               for i in range(booking["nights"]))


def customer_summary(state, start_iso=None, end_iso=None):
    """What travellers see on the Margalla View Hotel card in Customer -> Stays (for a stop's dates)."""
    try:
        start = dt.date.fromisoformat(start_iso or state.start_date)
        end = max(start + dt.timedelta(days=1), dt.date.fromisoformat(end_iso or state.end_date))
    except ValueError:
        start, end = today(), today() + dt.timedelta(days=1)
    rooms_left = len(free_rooms(state, "standard", start, end))
    rate = rate_for(state, start.isoformat(), "standard")
    return {"rate": rate, "base": state.room_rates["standard"], "rooms_left": rooms_left,
            "nights": (end - start).days, "sold_out": rooms_left == 0}


STEP = RATE_STEP
