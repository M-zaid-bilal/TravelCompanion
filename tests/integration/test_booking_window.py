"""6-month booking window (services.BOOKING_WINDOW_MONTHS) for rates, tables and hotel pre-bookings."""

import datetime as dt

import pytest

import services

from ._util import GUEST, TABLE_TIME, day

INSIDE, OUTSIDE = 150, 200          # days ahead
RATES = {"standard": 14000, "deluxe": 19000, "suite": 27000}


def test_hotel_rates_can_be_set_five_months_ahead(api):
    code, body = api.post("/api/hotel/rates", date=day(INSIDE), rates=RATES)
    assert body["ok"], body


def test_hotel_rates_on_the_last_day_of_the_window(api):
    code, body = api.post("/api/hotel/rates", date=services.booking_horizon().isoformat(), rates=RATES)
    assert body["ok"], body


def test_hotel_rates_beyond_six_months_are_rejected(api):
    code, body = api.post("/api/hotel/rates", date=day(OUTSIDE), rates=RATES)
    assert code == 400 and "6 months" in body["error"]


def test_table_can_be_booked_five_months_ahead(api, karachi_trip):
    code, body = api.post("/api/restaurant/book", dict(GUEST, name="Future Guest"), date=day(INSIDE), time=TABLE_TIME)
    assert body["ok"], body


def test_table_booking_beyond_six_months_is_rejected(api, karachi_trip):
    code, body = api.post("/api/restaurant/book", dict(GUEST, name="Future Guest"), date=day(OUTSIDE), time=TABLE_TIME)
    assert code == 400 and "6 months" in body["error"]


def test_hotel_can_be_pre_booked_five_months_ahead(api, islamabad_trip):
    api.post("/api/trip", start_date=day(INSIDE), end_date=day(INSIDE + 3))
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert body["ok"], body


@pytest.mark.parametrize("stay_id", ["isb-margalla", "isb-serena"])
def test_pre_book_beyond_six_months_is_rejected(api, islamabad_trip, stay_id):
    api.post("/api/trip", start_date=day(OUTSIDE), end_date=day(OUTSIDE + 3))
    code, body = api.post("/api/itinerary/add", type="stay", id=stay_id, prebook=True)
    assert code == 400 and "6 months" in body["error"]
    assert islamabad_trip.item_count() == 0


def test_pre_book_whose_check_out_crosses_the_window_end_is_rejected(api, islamabad_trip):
    horizon = services.booking_horizon()
    start = (horizon - dt.timedelta(days=1)).isoformat()
    end = (horizon + dt.timedelta(days=2)).isoformat()
    api.post("/api/trip", start_date=start, end_date=end)
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena", prebook=True)
    assert code == 400


def test_saving_a_stay_beyond_the_window_is_still_allowed(api, islamabad_trip):
    """Only pre-booking is limited; Save just plans it."""
    api.post("/api/trip", start_date=day(OUTSIDE), end_date=day(OUTSIDE + 3))
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena")
    assert body["ok"]


def test_stays_tab_explains_the_window(api, islamabad_trip):
    api.post("/api/trip", start_date=day(OUTSIDE), end_date=day(OUTSIDE + 3))
    assert "Hotel bookings open up to 6 months ahead" in api.page("/results?tab=stays")
