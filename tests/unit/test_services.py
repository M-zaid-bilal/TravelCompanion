"""services.py: fares, booking window, contact validation, date helpers, city search."""

import datetime as dt
import math

import pytest

import services
from mock_data import CITIES, INTERNATIONAL_AIRLINES

TODAY = dt.date.today()


# ---------------------------------------------------------------------------
# Fares (FR2)
# ---------------------------------------------------------------------------
def test_no_fares_for_same_or_missing_city():
    assert services.estimate_fares("karachi", "karachi", 2, 0) == []
    assert services.estimate_fares("", "lahore", 2, 0) == []
    assert services.estimate_fares("karachi", "", 2, 0) == []


def test_domestic_route_offers_flight_bus_and_train_sorted_by_total():
    options = services.estimate_fares("karachi", "lahore", 2, 1)
    assert {o["mode"] for o in options} == {"flight", "bus", "train"}
    totals = [o["total"] for o in options]
    assert totals == sorted(totals)
    assert options[0].get("cheapest") is True
    assert sum(1 for o in options if o.get("cheapest")) == 1


@pytest.mark.parametrize("mode, child_share", [("flight", 0.75), ("bus", 0.5), ("train", 0.5)])
def test_children_under_10_pay_a_discounted_fare(mode, child_share):
    options = [o for o in services.estimate_fares("karachi", "lahore", 2, 2) if o["mode"] == mode]
    assert options
    for o in options:
        assert o["per_child"] == int(round(o["per_adult"] * child_share / 100.0)) * 100
        assert o["total"] == o["per_adult"] * 2 + o["per_child"] * 2


def test_fares_are_whole_hundreds_of_pkr():
    for o in services.estimate_fares("karachi", "islamabad", 3, 2):
        assert o["per_adult"] % 100 == 0 and o["per_child"] % 100 == 0


def test_international_route_is_flights_only_with_that_citys_carriers():
    options = services.estimate_fares("karachi", "dubai", 2, 0)
    assert {o["mode"] for o in options} == {"flight"}
    assert {o["carrier"] for o in options} == set(INTERNATIONAL_AIRLINES["dubai"])


def test_mountain_city_gets_private_car_priced_per_vehicle():
    options = services.estimate_fares("islamabad", "gilgit", 3, 2)
    car = next(o for o in options if o["mode"] == "car")
    vehicles = math.ceil(5 / 4)
    assert car["total"] == car["per_adult"] * vehicles
    assert car["per_child"] == 0
    assert not any(o["mode"] == "train" for o in options)       # Gilgit is not on the rail network


def test_one_way_is_about_half_of_two_way():
    two_way = {o["id"]: o for o in services.estimate_fares("karachi", "lahore", 2, 1)}
    one_way = services.estimate_fares("karachi", "lahore", 2, 1, one_way=True)
    for o in one_way:
        assert o["one_way"] is True
        assert o["per_adult"] == int(round(two_way[o["id"]]["per_adult"] / 200.0)) * 100
        assert o["total"] == o["per_adult"] * 2 + o["per_child"] * 1


def test_one_way_private_car_total_counts_vehicles():
    one_way = services.estimate_fares("islamabad", "naran", 6, 0, one_way=True)
    car = next(o for o in one_way if o["mode"] == "car")
    assert car["total"] == car["per_adult"] * 2


# ---------------------------------------------------------------------------
# Booking window
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("day, months, expected", [
    (dt.date(2026, 1, 31), 1, dt.date(2026, 2, 28)),      # month-end clamp
    (dt.date(2028, 1, 31), 1, dt.date(2028, 2, 29)),      # leap year
    (dt.date(2026, 10, 31), 1, dt.date(2026, 11, 30)),
    (dt.date(2026, 12, 15), 1, dt.date(2027, 1, 15)),     # year rollover
    (dt.date(2026, 8, 31), 6, dt.date(2027, 2, 28)),
    (dt.date(2026, 1, 15), -1, dt.date(2025, 12, 15)),    # backwards over a year
    (dt.date(2026, 3, 31), -1, dt.date(2026, 2, 28)),
    (dt.date(2026, 5, 10), 0, dt.date(2026, 5, 10)),
])
def test_add_months(day, months, expected):
    assert services.add_months(day, months) == expected


def test_booking_horizon_is_six_months_ahead():
    assert services.booking_horizon(dt.date(2026, 1, 31)) == dt.date(2026, 7, 31)
    assert services.booking_horizon() == services.add_months(TODAY, services.BOOKING_WINDOW_MONTHS)


def test_booking_window_accepts_today_through_the_horizon():
    last = services.booking_horizon()
    assert services.booking_window_error(TODAY) is None
    assert services.booking_window_error(TODAY, last) is None


def test_booking_window_rejects_the_past():
    assert services.booking_window_error(TODAY - dt.timedelta(days=1)) == "Pick today or a future date."


@pytest.mark.parametrize("start_offset, end_offset", [(0, 1), (1, 1)])
def test_booking_window_rejects_dates_after_the_horizon(start_offset, end_offset):
    last = services.booking_horizon()
    start = TODAY if start_offset == 0 else last + dt.timedelta(days=1)
    error = services.booking_window_error(start, last + dt.timedelta(days=end_offset), what="Hotel bookings")
    assert error.startswith("Hotel bookings open up to 6 months ahead")
    assert last.strftime("%d %b %Y") in error


# ---------------------------------------------------------------------------
# Contact validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value, kind", [
    ("ayesha.khan@example.com", "email"),
    ("  someone@mail.pk  ", "email"),
    ("0300-1234567", "phone"),
    ("03001234567", "phone"),
    ("+923001234567", "phone"),
    ("0300 1234567", "phone"),
    ("021-35871234", None),          # landline, not a mobile
    ("12345", None),
    ("user@nodot", None),
    ("", None),
    (None, None),
])
def test_validate_contact(value, kind):
    assert services.validate_contact(value) == kind


# ---------------------------------------------------------------------------
# Date helpers
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("value, expected", [
    ("2026-08-27", "27 Aug"),
    ("2026-12-01", "01 Dec"),
    ("not-a-date", "not-a-date"),
    ("", ""),
    (None, ""),
])
def test_nice_date(value, expected):
    assert services.nice_date(value) == expected


def test_slash_date():
    assert services.slash_date("2026-08-27") == "27/08/2026"


@pytest.mark.parametrize("start, end, expected", [
    ("2026-08-30", "2026-09-02", ["2026-08-30", "2026-08-31", "2026-09-01", "2026-09-02"]),
    ("2026-12-31", "2027-01-01", ["2026-12-31", "2027-01-01"]),
    ("2026-08-27", "2026-08-27", ["2026-08-27"]),
    ("2026-08-27", "2026-08-26", []),
])
def test_date_range_is_inclusive(start, end, expected):
    assert services.date_range(start, end) == expected


# ---------------------------------------------------------------------------
# City search
# ---------------------------------------------------------------------------
def test_empty_search_lists_every_city_local_first():
    hits = services.search_cities("")
    assert len(hits) == len(CITIES)
    regions = [c["region"] for c in hits]
    assert regions == sorted(regions, key=lambda r: r != "local")
    local_names = [c["name"] for c in hits if c["region"] == "local"]
    assert local_names == sorted(local_names)


@pytest.mark.parametrize("query, expected_id", [
    ("lahore", "lahore"), ("  ISB ", "islamabad"), ("uae", "dubai"), ("kar", "karachi")])
def test_search_matches_name_code_or_country(query, expected_id):
    assert expected_id in [c["id"] for c in services.search_cities(query)]


def test_search_with_no_match_is_empty():
    assert services.search_cities("atlantis") == []


# ---------------------------------------------------------------------------
# Trip / password validation
# ---------------------------------------------------------------------------
def test_validate_trip_flags_bad_inputs():
    errors = services.validate_trip({"start_date": "2026-08-10", "end_date": "2026-08-01", "from_city": "karachi",
                                     "to_city": "karachi", "adults": 0, "children_under_10": 7})
    assert set(errors) == {"end_date", "to_city", "adults", "children_under_10"}


@pytest.mark.parametrize("current, new, confirm, ok", [
    ("travel123", "newpass99", "newpass99", True),
    ("wrong", "newpass99", "newpass99", False),
    ("travel123", "short1", "short1", False),
    ("travel123", "travel123", "travel123", False),
    ("travel123", "newpass99", "newpass98", False),
])
def test_validate_password(current, new, confirm, ok):
    assert (services.validate_password("travel123", current, new, confirm) is None) is ok
