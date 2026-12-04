"""hotel_service.py: rates, booking window, occupancy, booking dates, room availability."""

import datetime as dt

import pytest

import hotel_service as hs
from services import booking_horizon

from .builders import iso

TODAY = dt.date.today()


def booking(start_offset, nights, status="Confirmed", room=101, type_id="standard", **extra):
    return dict({"id": f"hb-t{room}", "guest": "T", "room": room, "type": type_id, "start": iso(start_offset),
                 "nights": nights, "phone": "", "status": status, "source": "Online"}, **extra)


# ---------------------------------------------------------------------------
# Rates
# ---------------------------------------------------------------------------
def test_rate_for_uses_daily_override_else_base(trip):
    trip.daily_rates[iso(5)] = {"standard": 15000}
    assert hs.rate_for(trip, iso(5), "standard") == 15000
    assert hs.rate_for(trip, iso(5), "deluxe") == trip.room_rates["deluxe"]
    assert hs.rate_for(trip, iso(6), "standard") == trip.room_rates["standard"] == 12000


@pytest.mark.parametrize("value, expected", [
    (12000, 12000),
    ("12000", 12000),
    (12049, 12000),          # rounds to the nearest 100
    (12051, 12100),
    (999.9, 1000),
    (1000, 1000),            # lower bound
    (949, None),             # rounds to 900: below the minimum
    (500000, 500000),        # upper bound
    (500100, None),
    (-5000, None),
    ("abc", None),
    (None, None),
    ("nan", None),
])
def test_clean_rate_bounds_and_rounding(value, expected):
    assert hs.clean_rate(value) == expected


@pytest.mark.parametrize("value", ["inf", 1e400])
def test_clean_rate_rejects_infinite_values(value):
    assert hs.clean_rate(value) is None


def test_booking_total_adds_each_nights_rate(trip):
    trip.daily_rates[iso(11)] = {"standard": 20000}
    b = booking(10, 3)
    assert hs.booking_total(trip, b) == 12000 + 20000 + 12000


# ---------------------------------------------------------------------------
# Booking window and calendar months
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value, expected", [
    (TODAY.isoformat(), True),
    ((TODAY - dt.timedelta(days=1)).isoformat(), False),
    (booking_horizon().isoformat(), True),
    ((booking_horizon() + dt.timedelta(days=1)).isoformat(), False),
    ("not-a-date", False),
    ("", False),
    (None, False),
])
def test_in_window(value, expected):
    assert hs.in_window(value) is expected


def test_month_days_start_today_in_the_current_month():
    days = hs.month_days(TODAY.year, TODAY.month)
    assert days[0] == TODAY.isoformat()
    assert all(hs.in_window(d) for d in days)


def test_month_days_stop_at_the_horizon():
    last = booking_horizon()
    days = hs.month_days(last.year, last.month)
    assert days[0] == last.replace(day=1).isoformat()
    assert days[-1] == last.isoformat()


def test_month_days_outside_the_window_are_empty():
    beyond = booking_horizon() + dt.timedelta(days=40)
    assert hs.month_days(beyond.year, beyond.month) == []


def test_window_months_cover_today_to_horizon():
    months = hs.window_months()
    last = booking_horizon()
    assert months[0] == (TODAY.year, TODAY.month)
    assert months[-1] == (last.year, last.month)
    assert len(months) == 7                       # 6 months ahead touches 7 calendar months
    assert len(set(months)) == len(months)


# ---------------------------------------------------------------------------
# Occupancy
# ---------------------------------------------------------------------------
def test_occupancy_counts_booked_online_and_held_as_occupied():
    rooms = [{"status": s} for s in ("booked", "booked_online", "held", "available", "closed")]
    assert hs.occupancy(rooms) == {"occupied": 3, "total": 5, "percent": 60, "available": 1, "closed": 1}


def test_occupancy_of_no_rooms_is_zero_percent():
    assert hs.occupancy([])["percent"] == 0


def test_seed_hotel_is_75_percent_full(trip):
    occ = hs.occupancy(trip.hotel_rooms)
    assert (occ["occupied"], occ["total"], occ["percent"]) == (18, 24, 75)


# ---------------------------------------------------------------------------
# Booking dates
# ---------------------------------------------------------------------------
def test_booking_dates_end_on_checkout_day():
    start, end = hs.booking_dates(booking(2, 3))
    assert start == TODAY + dt.timedelta(days=2) and end == TODAY + dt.timedelta(days=5)


@pytest.mark.parametrize("start, end, expected", [
    (0, 2, False),     # ends the day the booking starts (check-out / check-in same day)
    (0, 3, True),
    (3, 4, True),
    (4, 9, True),      # starts on the booking's last night
    (5, 7, False),     # starts on the check-out day
    (1, 10, True),     # contains the booking
])
def test_overlaps_treats_checkout_day_as_free(start, end, expected):
    b = booking(2, 3)       # nights on day 2, 3, 4
    assert hs.overlaps(b, TODAY + dt.timedelta(days=start), TODAY + dt.timedelta(days=end)) is expected


@pytest.mark.parametrize("start_offset, nights, expected", [(0, 1, True), (-2, 3, True), (-2, 2, False), (1, 2, False)])
def test_covers_today(start_offset, nights, expected):
    assert hs.covers_today(booking(start_offset, nights)) is expected


# ---------------------------------------------------------------------------
# Free rooms
# ---------------------------------------------------------------------------
def future(trip, a=20, b=22):
    return TODAY + dt.timedelta(days=a), TODAY + dt.timedelta(days=b)


def numbers(rooms):
    return [r["number"] for r in rooms]


def test_all_rooms_of_a_type_are_free_on_far_dates(trip):
    free = numbers(hs.free_rooms(trip, "standard", *future(trip)))
    assert free == [101, 102, 104, 107, 108, 109, 110, 111, 112, 113]


@pytest.mark.parametrize("status, holds", [
    ("Pending", True), ("Confirmed", True), ("Cancel requested", True), ("Declined", False), ("Cancelled", False)])
def test_booking_status_decides_whether_the_room_is_held(trip, status, holds):
    trip.hotel_bookings.append(booking(20, 2, status=status, room=109))
    free = numbers(hs.free_rooms(trip, "standard", *future(trip)))
    assert (109 not in free) is holds


def test_cancel_requested_booking_still_holds_its_room(trip):
    trip.hotel_bookings.append(booking(21, 1, status="Cancel requested", room=111, cancel_prev="Confirmed"))
    assert 111 not in numbers(hs.free_rooms(trip, "standard", *future(trip)))


def test_non_overlapping_booking_leaves_room_free(trip):
    trip.hotel_bookings.append(booking(22, 2, room=109))                  # checks in on our check-out day
    assert 109 in numbers(hs.free_rooms(trip, "standard", *future(trip)))


def test_closed_rooms_are_never_free(trip):
    trip.find_room(113)["status"] = "closed"
    assert 113 not in numbers(hs.free_rooms(trip, "standard", *future(trip)))


def test_rooms_in_use_today_are_not_free_for_a_stay_starting_today(trip):
    free = numbers(hs.free_rooms(trip, "standard", TODAY, TODAY + dt.timedelta(days=1)))
    # 107/109/111/113 booked, 110 booked online, 102 held (hb-1 for tonight)
    assert free == [101, 104, 108]


def test_rooms_in_use_today_are_free_for_a_later_stay(trip):
    free = numbers(hs.free_rooms(trip, "standard", *future(trip)))
    assert 107 in free and 110 in free


def test_free_rooms_only_returns_the_requested_type(trip):
    assert {r["type"] for r in hs.free_rooms(trip, "suite", *future(trip))} == {"suite"}


# ---------------------------------------------------------------------------
# is_confirmed and the traveller-facing summary
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("status, prev, expected", [
    ("Confirmed", None, True),
    ("Pending", None, False),
    ("Declined", None, False),
    ("Cancel requested", "Confirmed", True),
    ("Cancel requested", "Pending", False),
    ("Cancelled", "Confirmed", False),
])
def test_is_confirmed(status, prev, expected):
    b = {"status": status}
    if prev:
        b["cancel_prev"] = prev
    assert hs.is_confirmed(b) is expected


def test_customer_summary_uses_start_dates_rate_and_rooms_left(trip):
    start, end = future(trip)
    trip.daily_rates[start.isoformat()] = {"standard": 14000}
    s = hs.customer_summary(trip, start.isoformat(), end.isoformat())
    assert s == {"rate": 14000, "base": 12000, "rooms_left": 10, "nights": 2, "sold_out": False}


def test_customer_summary_sold_out_when_no_standard_room_is_free(trip):
    for r in trip.hotel_rooms:
        if r["type"] == "standard":
            r["status"] = "closed"
    s = hs.customer_summary(trip, iso(20), iso(22))
    assert s["rooms_left"] == 0 and s["sold_out"] is True


def test_customer_summary_is_at_least_one_night(trip):
    assert hs.customer_summary(trip, iso(20), iso(20))["nights"] == 1


def test_customer_summary_falls_back_to_today_on_bad_dates(trip):
    assert hs.customer_summary(trip, "garbage", "garbage")["nights"] == 1
