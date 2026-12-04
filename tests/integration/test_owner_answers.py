"""Owner answers reach the traveller (INTERACTIONS 10.5-10.7): itinerary status + update banner."""

import pytest

from ._util import updates_banner


def test_hotel_prebook_shows_awaiting_hotel(api, pending_hotel_booking):
    block, booking = pending_hotel_booking
    assert block["stay"]["status"] == "Awaiting hotel"
    assert "Awaiting hotel" in api.page("/itinerary")


def test_hotel_accepts_itinerary_says_confirmed_by_hotel(api, pending_hotel_booking, empty_state):
    block, booking = pending_hotel_booking
    code, body = api.post("/api/hotel/bookings/decide", id=booking["id"], accept=True)
    assert body["ok"] and block["stay"]["status"] == "Confirmed by hotel"
    assert "Confirmed by hotel" in api.page("/itinerary")
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "good" and "Margalla View Hotel confirmed your stay" in update["text"]


def test_traveller_sees_the_confirmation_in_the_update_banner(api, confirmed_hotel_booking):
    assert "confirmed your stay" in updates_banner(api.page("/minimal"))


def test_hotel_declines_itinerary_says_declined_and_room_is_released(api, pending_hotel_booking, empty_state):
    block, booking = pending_hotel_booking
    api.post("/api/hotel/bookings/decide", id=booking["id"], accept=False)
    assert block["stay"]["status"] == "Declined by hotel"
    assert empty_state.find_room(booking["room"])["status"] == "available"
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "bad" and "couldn't confirm your stay" in update["text"]


def test_sample_hotel_bookings_send_no_traveller_update(api, state):
    api.post("/api/hotel/bookings/decide", id="hb-1", accept=True)
    assert state.traveller_updates == []


@pytest.mark.parametrize("owner_page", ["/hotel", "/restaurant", "/restaurant/menu"])
def test_owner_screens_do_not_show_traveller_updates(api, confirmed_hotel_booking, owner_page):
    assert 'id="travellerUpdates"' not in api.page(owner_page)


def test_table_booking_shows_awaiting_restaurant(api, table_booking):
    assert "Awaiting restaurant" in api.page("/itinerary")


@pytest.mark.parametrize("status, itinerary_text, update_text, tone", [
    ("Confirmed", "Confirmed by restaurant", "confirmed your table for 2", "good"),
    ("Declined", "Declined by restaurant", "couldn't take your table for 2", "bad"),
])
def test_restaurant_answer_updates_the_table(api, table_booking, empty_state, status, itinerary_text,
                                             update_text, tone):
    block, event, booking = table_booking
    code, body = api.post("/api/restaurant/bookings/status", id=booking["id"], status=status)
    assert body["ok"] and event["status"] == itinerary_text
    assert itinerary_text in api.page("/itinerary")
    assert update_text in empty_state.traveller_updates[0]["text"] and empty_state.traveller_updates[0]["tone"] == tone


def test_confirm_all_also_confirms_the_travellers_table(api, table_booking, empty_state):
    block, event, booking = table_booking
    api.post("/api/restaurant/bookings/confirm-all")
    assert event["status"] == "Confirmed by restaurant"
    assert len(empty_state.traveller_updates) == 1           # only the traveller's own table sends an update


def test_restaurant_dashboard_offers_confirm_and_decline_for_the_new_table(api, table_booking):
    _, _, booking = table_booking
    html = api.page("/restaurant")
    assert f'data-booking-status="Declined" data-id="{booking["id"]}"' in html


def test_dismiss_one_update(api, confirmed_hotel_booking, empty_state):
    empty_state.notify_traveller("Another owner answer", "good")          # newest first
    newest, confirmation = empty_state.traveller_updates
    api.post("/api/updates/read", id=newest["id"])
    assert newest["read"] is True and confirmation["read"] is False
    banner = updates_banner(api.page("/minimal"))
    assert "Another owner answer" not in banner and "confirmed your stay" in banner


def test_dismiss_all_clears_the_banner(api, confirmed_hotel_booking, empty_state):
    code, body = api.post("/api/updates/read")
    assert body["ok"] and empty_state.unread_updates() == []
    assert updates_banner(api.page("/minimal")) == ""
