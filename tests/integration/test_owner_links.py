"""Traveller <-> owner links (INTERACTIONS 10.1-10.4): live cards, Book table, partner pre-book."""

import pytest

from ._util import GUEST, TABLE_TIME, bell_count, day


# ----- Ali's Kitchen on Search -> Dining ------------------------------------------------
def test_dining_card_shows_book_table_and_the_released_offer(api, state):
    api.post("/api/restaurant/offers", title="Weekend Deal", percent=20, days=7, item_ids=["rice-egg"])
    api.post("/api/restaurant/view-as-traveller")
    html = api.page("/results?tab=dining")
    assert "Book table" in html and "Weekend Deal · 20% off Egg Fried" in html


def test_dining_card_shows_promoted_and_sold_out_dishes(api, state):
    api.post("/api/restaurant/promote", item_ids=["grill-fish"], days=3)
    api.post("/api/restaurant/menu/availability", item_id="drink-shake", available=False)
    api.post("/api/restaurant/view-as-traveller")
    html = api.page("/results?tab=dining")
    assert "Promoted: Fish Fry" in html and "Sold out today: Shake" in html


def test_dining_card_shows_the_discounted_biryani_price(api, state):
    api.post("/api/restaurant/offers", title="Biryani Week", percent=10, days=7, item_ids=["rice-biryani"])
    api.post("/api/restaurant/view-as-traveller")
    html = api.page("/results?tab=dining")
    assert '<span class="was">PKR 300</span>' in html and "<b>PKR 270</b>" in html


def test_preview_as_traveller_sets_a_karachi_trip(api, state):
    code, body = api.post("/api/restaurant/view-as-traveller")
    assert body["url"].endswith("/results?tab=dining")
    assert (state.from_city, state.to_city) == ("lahore", "karachi")


# ----- Book table --------------------------------------------------------------------------
def test_book_table_creates_a_pending_booking_and_raises_the_alert(api, karachi_trip):
    st = karachi_trip
    st.booking_notification_visible = False
    code, body = api.post("/api/restaurant/book", GUEST, date=day(0), time=TABLE_TIME)
    assert body["ok"], body
    booking = st.find_booking(body["booking"]["id"])
    assert booking["status"] == "Pending" and booking["from_traveller"] is True
    assert st.booking_notification_id == booking["id"] and st.booking_notification_visible is True


def test_new_booking_appears_for_the_restaurant_owner(api, karachi_trip):
    api.post("/api/restaurant/book", GUEST, date=day(0), time=TABLE_TIME)
    assert "Test Guest" in api.page("/restaurant")
    assert "<b>Test Guest</b> booked a table" in api.page("/restaurant/menu")


def test_book_table_goes_into_the_karachi_block_as_awaiting_restaurant(api, karachi_trip):
    code, body = api.post("/api/restaurant/book", GUEST, date=day(0), time=TABLE_TIME)
    block = next(b for b in karachi_trip.blocks if b["city"] == "karachi")
    event = next(e for e in block["events"] if e.get("booking_id") == body["booking"]["id"])
    assert event["status"] == "Awaiting restaurant" and event["text"] == "Table for 2 at Ali's Kitchen"
    assert "Ali's Kitchen" in block["dining"]


@pytest.mark.parametrize("change, fragment", [
    ({"time": "03:00"}, "Pick a time inside those hours"),       # outside opening hours
    ({"time": "2pm"}, "arrival time"),
    ({"name": "T"}, "guest name"),
    ({"party": 0}, "Party size"),
    ({"party": 21}, "Party size"),
    ({"party": "two"}, "valid date"),
    ({"phone": "12345"}, "Pakistani mobile"),
    ({"date": day(-1)}, "today or a future date"),
    ({"date": "tomorrow"}, "valid date"),
])
def test_invalid_table_booking_is_rejected(api, karachi_trip, change, fragment):
    before = len(karachi_trip.current_bookings)
    code, body = api.post("/api/restaurant/book", {**GUEST, "date": day(0), "time": TABLE_TIME, **change})
    assert code == 400 and fragment in body["error"]
    assert len(karachi_trip.current_bookings) == before


def test_table_cannot_be_booked_on_a_closed_day(api, karachi_trip):
    from mock_data import WEEK_DAYS
    hours = [{"day": d, "open": "09:00", "close": "17:00", "closed": True} for d in WEEK_DAYS]
    api.post("/api/restaurant/hours", hours=hours)
    code, body = api.post("/api/restaurant/book", GUEST, date=day(0), time=TABLE_TIME)
    assert code == 400 and "Closed" in body["error"]


def test_late_table_after_midnight_closing_is_accepted_on_weekends(api, karachi_trip):
    """Saturday/Sunday close at 00:00 = midnight, so 23:00 is inside the hours."""
    import datetime as dt
    saturday = dt.date.today() + dt.timedelta(days=(5 - dt.date.today().weekday()) % 7)
    code, body = api.post("/api/restaurant/book", GUEST, date=saturday.isoformat(), time="23:00")
    assert body["ok"], body


# ----- Margalla View Hotel on Search -> Stays ----------------------------------------------------
def test_stays_card_shows_live_rate_and_rooms_left(api, islamabad_trip):
    html = api.page("/results?tab=stays")
    assert "Live rate" in html and "2 Standard rooms left" in html


def test_sold_out_partner_hotel_disables_pre_book(api, islamabad_trip):
    for room in islamabad_trip.hotel_rooms:
        if room["type"] == "standard" and room["status"] == "available":
            api.post("/api/hotel/rooms/status", number=room["number"], status="closed")
    html = api.page("/results?tab=stays")
    assert "Sold out for these dates" in html
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert code == 400 and "no Standard rooms left" in body["error"]


def test_preview_as_traveller_sets_an_islamabad_trip(api, state):
    code, body = api.post("/api/hotel/view-as-traveller")
    assert body["url"].endswith("/results?tab=stays") and state.to_city == "islamabad"


@pytest.mark.signed_in
def test_prebook_partner_hotel_creates_a_pending_alert_and_holds_the_room(api, islamabad_trip):
    st = islamabad_trip
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert body["ok"] and body["message"].startswith("Request sent to Margalla View Hotel")
    booking = st.hotel_bookings[0]
    assert booking["status"] == "Pending" and booking["source"] == "Online" and booking["type"] == "standard"
    assert booking["guest"] == "Ayesha Khan" and booking["start"] == st.start_date and booking["nights"] == 3
    assert st.find_room(booking["room"])["status"] == "held"           # stay starts today
    block = next(b for b in st.blocks if b["stay"])
    assert block["stay"]["booking_id"] == booking["id"] and block["stay"]["status"] == "Awaiting hotel"
    assert block["stay"]["name"].endswith(f"· Rm {booking['room']}")


def test_prebooking_appears_as_a_hotel_alert_and_raises_the_bell(api, islamabad_trip):
    before = bell_count(api.page("/hotel"))
    api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    booking = islamabad_trip.hotel_bookings[0]
    html = api.page("/hotel")
    assert bell_count(html) == before + 1
    assert f'data-hotel-decide="{booking["id"]}" data-accept="1"' in html


def test_prebooking_a_later_stay_does_not_hold_a_room_today(api, islamabad_trip):
    api.post("/api/trip", start_date=day(20), end_date=day(22))
    api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    booking = islamabad_trip.hotel_bookings[0]
    assert booking["start"] == day(20) and islamabad_trip.find_room(booking["room"])["status"] == "available"


def test_saving_another_stay_does_not_orphan_a_live_hotel_booking(api, pending_hotel_booking, empty_state):
    _, booking = pending_hotel_booking
    api.post("/api/itinerary/add", type="stay", id="isb-serena")        # Save on another Islamabad stay
    linked = any(item.get("booking_id") == booking["id"]
                 for b in empty_state.blocks for item in [b["stay"] or {}] + b["events"])
    assert linked or booking["status"] in ("Cancel requested", "Cancelled")
