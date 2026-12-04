"""Hotel Owner dashboard (INTERACTIONS 9.x): rates, booking alerts, rooms, desk payments."""

import pytest

import hotel_service as hs

from ._util import bell_count, day

RATES = {"standard": 13000, "deluxe": 18500, "suite": 26000}


# ----- Daily rates ---------------------------------------------------------------
def test_apply_rates_saves_a_per_date_override(api, state):
    code, body = api.post("/api/hotel/rates", date=day(0), rates=RATES)
    assert body["ok"], body
    assert state.daily_rates[day(0)] == {"standard": 13000, "deluxe": 18500}   # suite equals the base rate


def test_rates_are_rounded_to_the_nearest_100(api, state):
    api.post("/api/hotel/rates", date=day(1), rates={"standard": 13049, "deluxe": 18500, "suite": 26100})
    assert state.daily_rates[day(1)]["standard"] == 13000


@pytest.mark.parametrize("rates", [
    {"standard": 30000, "deluxe": 18000, "suite": 26000},    # Standard above Deluxe
    {"standard": 12000, "deluxe": 27000, "suite": 26000},    # Deluxe above Suite
    {"standard": 900, "deluxe": 18000, "suite": 26000},      # below PKR 1,000
    {"standard": 12000, "deluxe": 18000, "suite": 600000},   # above PKR 500,000
    {"standard": "abc", "deluxe": 18000, "suite": 26000},
    {"deluxe": 18000, "suite": 26000},                       # missing type
])
def test_invalid_rates_are_rejected(api, state, rates):
    code, body = api.post("/api/hotel/rates", date=day(0), rates=rates)
    assert code == 400 and state.daily_rates == {}


@pytest.mark.parametrize("date", [day(-1), "not-a-date", None])
def test_rates_outside_the_window_are_rejected(api, state, date):
    code, body = api.post("/api/hotel/rates", date=date, rates=RATES)
    assert code == 400 and state.daily_rates == {}


def test_reset_rates_restores_the_base_rates(api, state):
    api.post("/api/hotel/rates", date=day(0), rates=RATES)
    code, body = api.post("/api/hotel/rates/reset", date=day(0))
    assert body["ok"] and day(0) not in state.daily_rates
    assert body["rates"] == {"standard": 12000, "deluxe": 18000, "suite": 26000}


def test_travellers_see_the_new_standard_rate_as_live_rate(api, state):
    api.post("/api/hotel/view-as-traveller")
    api.post("/api/hotel/rates", date=state.start_date, rates=RATES)
    html = api.page("/results?tab=stays")
    assert "Live rate" in html and "Base PKR 12,000" in html


# ----- Booking alerts ---------------------------------------------------------------
def test_accept_a_booking_alert(api, state):
    code, body = api.post("/api/hotel/bookings/decide", id="hb-1", accept=True)
    assert body["ok"] and "accepted" in body["message"]
    assert state.find_hotel_booking("hb-1")["status"] == "Confirmed"
    assert state.find_room(102)["status"] == "booked_online"          # stay starts today


def test_same_alert_cannot_be_decided_twice(api, state):
    api.post("/api/hotel/bookings/decide", id="hb-1", accept=True)
    code, body = api.post("/api/hotel/bookings/decide", id="hb-1", accept=False)
    assert code == 400 and state.find_hotel_booking("hb-1")["status"] == "Confirmed"


def test_decline_releases_a_held_room(api, state):
    assert state.find_room(102)["status"] == "held"
    api.post("/api/hotel/bookings/decide", id="hb-1", accept=False)
    assert state.find_hotel_booking("hb-1")["status"] == "Declined"
    assert state.find_room(102)["status"] == "available"


def test_accepting_a_future_stay_leaves_the_room_alone(api, state):
    before = state.find_room(104)["status"]
    api.post("/api/hotel/bookings/decide", id="hb-2", accept=True)                # starts in 2 days
    assert state.find_room(104)["status"] == before


def test_unknown_booking_alert_is_rejected(api):
    assert api.post("/api/hotel/bookings/decide", id="hb-nope", accept=True)[0] == 400


def test_bell_counts_pending_bookings(api, state):
    assert bell_count(api.page("/hotel")) == 3
    api.post("/api/hotel/bookings/decide", id="hb-1", accept=True)
    assert bell_count(api.page("/hotel")) == 2


def test_cancellation_on_a_booking_without_request_is_rejected(api, state):
    code, body = api.post("/api/hotel/bookings/cancellation", id="hb-1", approve=True)
    assert code == 400 and "no cancellation request" in body["error"]
    assert api.post("/api/hotel/bookings/cancellation", id="hb-nope", approve=True)[0] == 400


# ----- Rooms --------------------------------------------------------------------------
def test_switch_a_free_room_off_and_on(api, state):
    code, body = api.post("/api/hotel/rooms/status", number=101, status="closed")
    assert body["ok"] and state.find_room(101)["status"] == "closed" and body["occupancy"]["closed"] == 1
    api.post("/api/hotel/rooms/status", number=101, status="available")
    assert state.find_room(101)["status"] == "available"


def test_occupied_room_cannot_be_closed(api, state):
    code, body = api.post("/api/hotel/rooms/status", number=103, status="closed")
    assert code == 400 and state.find_room(103)["status"] == "booked"


@pytest.mark.parametrize("number, status", [(999, "closed"), ("abc", "closed"), (101, "held"), (101, "demolished")])
def test_unknown_room_or_status_is_rejected(api, number, status):
    assert api.post("/api/hotel/rooms/status", number=number, status=status)[0] == 400


def test_closed_rooms_are_not_sold_to_travellers(api, state):
    api.post("/api/hotel/view-as-traveller")
    left = hs.customer_summary(state)["rooms_left"]
    api.post("/api/hotel/rooms/status", number=101, status="closed")
    assert hs.customer_summary(state)["rooms_left"] == left - 1


def test_occupancy_is_shown_on_the_dashboard(api, state):
    assert "<b>75%</b> (18 of 24 rooms)" in api.page("/hotel")
    api.post("/api/hotel/rooms/status", number=101, status="booked")
    assert "(19 of 24 rooms)" in api.page("/hotel")


# ----- Desk payments --------------------------------------------------------------------
def test_phone_booking_marked_paid_at_the_desk(api, state):
    api.post("/api/hotel/bookings/decide", id="hb-3", accept=True)                 # via Phone
    code, body = api.post("/api/hotel/bookings/paid", id="hb-3")
    assert body["ok"] and state.find_hotel_booking("hb-3")["paid_at_desk"] is True
    assert "PKR 24,000" in body["message"]                                          # 2 nights Standard


def test_cannot_mark_paid_at_desk_twice(api, state):
    api.post("/api/hotel/bookings/paid", id="hb-3")
    code, body = api.post("/api/hotel/bookings/paid", id="hb-3")
    assert code == 400 and "Already" in body["error"]


def test_online_bookings_are_not_paid_at_the_desk(api, state):
    code, body = api.post("/api/hotel/bookings/paid", id="hb-1")
    assert code == 400 and not state.find_hotel_booking("hb-1").get("paid_at_desk")


def test_declined_desk_booking_cannot_be_marked_paid(api, state):
    api.post("/api/hotel/bookings/decide", id="hb-3", accept=False)
    assert api.post("/api/hotel/bookings/paid", id="hb-3")[0] == 400


def test_view_all_offers_mark_paid_at_desk_for_confirmed_phone_bookings(api, state):
    api.post("/api/hotel/bookings/decide", id="hb-3", accept=True)
    assert 'data-hotel-paid="hb-3"' in api.page("/hotel")
    api.post("/api/hotel/bookings/paid", id="hb-3")
    html = api.page("/hotel")
    assert 'data-hotel-paid="hb-3"' not in html and "Paid at desk" in html


def test_walk_in_check_out_warns_when_not_paid(api, state):
    api.post("/api/hotel/rooms/status", number=101, status="booked")
    code, body = api.post("/api/hotel/rooms/status", number=101, status="available")
    assert "not marked as received" in body["message"]


def test_walk_in_room_paid_at_desk_then_checked_out(api, state):
    api.post("/api/hotel/rooms/status", number=101, status="booked")
    code, body = api.post("/api/hotel/rooms/paid", number=101)
    assert body["ok"] and state.find_room(101)["paid_at_desk"] is True
    code, body = api.post("/api/hotel/rooms/status", number=101, status="available")
    assert "Paid at the desk" in body["message"] and "checked out" in body["message"]
    assert not state.find_room(101).get("paid_at_desk")


@pytest.mark.parametrize("number", [101, 105, 999, "abc"])    # free, booked online, unknown, garbage
def test_only_a_walk_in_room_can_be_marked_paid(api, number):
    assert api.post("/api/hotel/rooms/paid", number=number)[0] == 400


# ----- Calendar tab and rate picker (6-month window) ----------------------------------------
def test_calendar_pages_to_later_months(api):
    import datetime as dt
    later = dt.date.fromisoformat(day(150))
    html = api.page(f"/hotel?tab=calendar&month={later:%Y-%m}")
    assert later.strftime("%B %Y") in html and "Previous month" in html


def test_calendar_ignores_a_month_outside_the_window(api):
    import datetime as dt
    html = api.page("/hotel?tab=calendar&month=1999-01")
    assert dt.date.today().strftime("%B %Y") in html


def test_rate_picker_allows_the_whole_window(api):
    import services
    assert f'max="{services.booking_horizon().isoformat()}"' in api.page("/hotel")
