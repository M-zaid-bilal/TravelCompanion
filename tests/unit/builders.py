"""
Builders for unit tests: make owner bookings by calling TripState methods directly,
the same way app.py's endpoints do, without Flask.
"""

import datetime as dt

TODAY = dt.date.today()


def iso(days=0):
    """Today + N days as an ISO date string."""
    return (TODAY + dt.timedelta(days=days)).isoformat()


def prebook_margalla(trip):
    """What POST /api/itinerary/add {type: stay, id: isb-margalla, prebook: true} does."""
    start, end = trip.dates_for_city("islamabad")
    nights = max(1, (dt.date.fromisoformat(end) - dt.date.fromisoformat(start)).days)
    booking = trip.add_hotel_booking(trip.profile["name"], trip.profile["phone"], "standard", start, nights)
    assert booking is not None, "no Standard room free"
    block, error = trip.add_stay("isb-margalla", prebook=True)
    assert error is None
    block["stay"]["name"] = f"{block['stay']['name']} · Rm {booking['room']}"
    block["stay"]["booking_id"] = booking["id"]
    block["stay"]["status"] = "Awaiting hotel"
    return block, booking


def book_table(trip, date=None, time="14:00", party=2):
    """What POST /api/restaurant/book does for a traveller. Returns (block, event, booking)."""
    booking = trip.add_booking("Test Guest", party, "0300-1234567", date or trip.start_date, time,
                               from_traveller=True)
    block, event = next((b, e) for b in trip.blocks for e in b["events"] if e.get("booking_id") == booking["id"])
    return block, event, booking
