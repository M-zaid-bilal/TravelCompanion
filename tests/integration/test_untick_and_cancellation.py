"""
Removing a destination / block / table that has live owner bookings (INTERACTIONS 3.5, 5.2, 9.5, 10.8):
the booking becomes 'Cancel requested', stays in the itinerary as 'Cancellation requested',
and the owner approves or keeps it.
"""

import pytest

import hotel_service as hs

from ._util import bell_count, updates_banner


# ===========================================================================
# Hotel stay: un-tick the destination
# ===========================================================================
def test_prebook_goes_into_the_ticked_islamabad_block(api, pending_hotel_booking, empty_state):
    block, booking = pending_hotel_booking
    assert empty_state.trending_block("islamabad") is block
    assert block["stay"]["booking_id"] == booking["id"] and empty_state.item_count() == 1


def test_untick_with_a_booking_asks_first_and_lists_it_under_cancel(api, confirmed_hotel_booking):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert body["needs_confirm"] is True
    preview = body["preview"]
    assert len(preview["cancel"]) == 1
    assert preview["cancel"][0].startswith(f"Margalla View Hotel: stay in Rm {booking['room']}, ")
    assert preview["cancel"][0].endswith("(confirmed)")
    assert not any(line.startswith("Stay:") for line in preview["remove"])     # not listed twice
    assert body["edit_url"] == "/itinerary#block-" + block["id"]


def test_untick_preview_for_a_pending_booking_says_waiting(api, pending_hotel_booking):
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert body["preview"]["cancel"][0].endswith("(waiting for their answer)")


def test_asking_changes_nothing(api, confirmed_hotel_booking, empty_state):
    block, booking = confirmed_hotel_booking
    count = empty_state.item_count()
    api.post("/api/itinerary/quick-remove", id="islamabad")
    assert "islamabad" in empty_state.quick_added_ids()
    assert booking["status"] == "Confirmed" and empty_state.item_count() == count


def test_removing_a_booked_destination_is_blocked_offline(api, confirmed_hotel_booking, empty_state, set_offline):
    block, booking = confirmed_hotel_booking
    set_offline()
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert code == 503 and "offline" in body["error"]
    assert "islamabad" in empty_state.quick_added_ids() and booking["status"] == "Confirmed"


def test_offline_untick_without_bookings_still_works(api, empty_state, set_offline):
    api.post("/api/itinerary/quick-add", id="swat")
    set_offline()
    code, body = api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    assert body["ok"] and empty_state.trending_block("swat") is None


def test_offline_untick_still_shows_the_preview(api, confirmed_hotel_booking, set_offline):
    set_offline()
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert code == 200 and body["needs_confirm"]


def test_confirm_sends_a_cancellation_request_to_the_hotel(api, confirmed_hotel_booking, empty_state):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert body["ok"] and body["requests"] == 1
    assert "Cancellation request sent to Margalla View Hotel" in body["message"]
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Confirmed"


def test_card_is_unticked_but_the_stay_waits_as_cancellation_requested(api, cancel_requested_booking, empty_state):
    block, booking = cancel_requested_booking
    assert "islamabad" not in empty_state.quick_added_ids()
    kept = empty_state.find_block(block["id"])
    assert kept is not None and kept["stay"]["status"] == "Cancellation requested"
    assert sorted(e["kind"] for e in kept["events"]) == ["checkin", "checkout"]
    assert kept["sights"] == [] and kept["pending_removal"] is True
    assert "Cancellation requested" in api.page("/itinerary")


def test_room_stays_held_until_the_hotel_answers(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    assert booking["status"] in hs.HOLDS_ROOM
    assert empty_state.find_room(booking["room"])["status"] == "booked_online"
    # and nobody else can take that room for those dates
    start, end = hs.booking_dates(booking)
    assert booking["room"] not in [r["number"] for r in hs.free_rooms(empty_state, "standard", start, end)]


def test_hotel_owner_sees_the_request_with_approve_and_keep(api, cancel_requested_booking):
    _, booking = cancel_requested_booking
    html = api.page("/hotel")
    assert f'data-hotel-cancel-open="{booking["id"]}"' in html and "Keep booking" in html
    assert "asks to cancel" in html


def test_bell_count_includes_cancellation_requests(api, confirmed_hotel_booking):
    before = bell_count(api.page("/hotel"))                      # the 3 sample pending bookings
    api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert bell_count(api.page("/hotel")) == before + 1


@pytest.mark.parametrize("accept", [True, False])
def test_plain_accept_or_decline_cannot_touch_a_cancellation_request(api, cancel_requested_booking, accept):
    _, booking = cancel_requested_booking
    code, body = api.post("/api/hotel/bookings/decide", id=booking["id"], accept=accept)
    assert code == 400 and booking["status"] == "Cancel requested"


def test_hotel_keeps_the_booking_back_to_confirmed(api, cancel_requested_booking, empty_state):
    block, booking = cancel_requested_booking
    code, body = api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=False)
    assert body["ok"] and "kept as confirmed" in body["message"]
    assert booking["status"] == "Confirmed" and "cancel_prev" not in booking
    assert empty_state.find_block(block["id"])["stay"]["status"] == "Confirmed by hotel"
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "bad" and "could not cancel your stay" in update["text"]
    assert "could not cancel your stay" in updates_banner(api.page("/minimal"))


def test_hotel_keeps_a_pending_booking_back_to_awaiting_hotel(api, pending_hotel_booking, empty_state):
    block, booking = pending_hotel_booking
    api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert booking["cancel_prev"] == "Pending"
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=False)
    assert booking["status"] == "Pending" and block["stay"]["status"] == "Awaiting hotel"


def test_hotel_approves_booking_cancelled_room_released_stay_gone(api, cancel_requested_booking, empty_state):
    block, booking = cancel_requested_booking
    code, body = api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True)
    assert body["ok"] and "No charge" in body["message"] and "Room released" in body["message"]
    assert booking["status"] == "Cancelled" and booking["cancel_fee"] == 0
    assert empty_state.find_room(booking["room"])["status"] == "available"
    assert not any(b["stay"] for b in empty_state.blocks)
    assert empty_state.find_block(block["id"]) is None          # nothing else waits there
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "good" and "cancelled your stay" in update["text"] and "at no charge" in update["text"]


def test_approving_twice_is_refused(api, cancel_requested_booking):
    _, booking = cancel_requested_booking
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True)
    code, body = api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True)
    assert code == 400 and booking["status"] == "Cancelled"


def test_approving_a_pending_booking_releases_the_held_room(api, pending_hotel_booking, empty_state):
    _, booking = pending_hotel_booking
    assert empty_state.find_room(booking["room"])["status"] == "held"
    api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True)
    assert empty_state.find_room(booking["room"])["status"] == "available"


def test_ticking_again_while_waiting_then_unticking_asks_again(api, cancel_requested_booking, empty_state):
    api.post("/api/itinerary/quick-add", id="islamabad")
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert body["needs_confirm"] and body["preview"]["cancel"][0].endswith("(cancellation already requested)")
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert body["ok"] and body["requests"] == 0                   # no second request
    assert "already waiting for the owner's answer" in body["message"]


def test_ticking_again_while_waiting_keeps_the_destination_after_approval(api, cancel_requested_booking, empty_state):
    block, booking = cancel_requested_booking
    api.post("/api/itinerary/quick-add", id="islamabad")
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True)
    assert "islamabad" in empty_state.quick_added_ids()
    assert empty_state.trending_block("islamabad")["stay"] is None


def test_keep_after_untick_tells_the_traveller_in_the_block_notes(api, cancel_requested_booking, empty_state):
    block, booking = cancel_requested_booking
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=False)
    assert "owner kept this booking" in empty_state.find_block(block["id"])["notes"]


# ===========================================================================
# Hotel stay: trash icon (Edit mode)
# ===========================================================================
def test_trash_asks_first_and_lists_the_booking(api, confirmed_hotel_booking, empty_state):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"])
    assert body["needs_confirm"] and len(body["preview"]["cancel"]) == 1
    assert body["preview"]["title"] == "Islamabad" and body["preview"]["block_id"] == block["id"]
    assert empty_state.find_block(block["id"]) is not None and booking["status"] == "Confirmed"


def test_trash_sends_a_cancellation_request_instead_of_deleting(api, confirmed_hotel_booking, empty_state):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    assert body["ok"] and body["requests"] == 1 and booking["status"] == "Cancel requested"
    assert "Cancellation requested" in api.page("/itinerary")
    assert "islamabad" not in empty_state.quick_added_ids()
    assert f'data-hotel-cancel-open="{booking["id"]}"' in api.page("/hotel")


def test_trash_is_blocked_offline_when_a_booking_needs_cancelling(api, confirmed_hotel_booking, set_offline):
    block, booking = confirmed_hotel_booking
    set_offline()
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    assert code == 503 and booking["status"] == "Confirmed"


def test_trash_without_bookings_works_offline(api, empty_state, set_offline):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    set_offline()
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    assert body["ok"] and empty_state.find_block(block["id"]) is None


def test_trash_after_hotel_declined_just_removes(api, pending_hotel_booking, empty_state):
    block, booking = pending_hotel_booking
    api.post("/api/hotel/bookings/decide", id=booking["id"], accept=False)
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"])
    assert body["preview"]["cancel"] == [] and any("Declined by hotel" in x for x in body["preview"]["remove"])
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    assert body["requests"] == 0 and empty_state.find_block(block["id"]) is None and booking["status"] == "Declined"


# ===========================================================================
# Restaurant table
# ===========================================================================
@pytest.fixture
def table_cancel_requested(api, table_booking):
    block, event, booking = table_booking
    code, body = api.post("/api/itinerary/quick-remove", id="karachi", confirm=True)
    assert body["ok"] and body["requests"] == 1, body
    return block, event, booking


def test_untick_karachi_preview_lists_the_table_once(api, table_booking):
    code, body = api.post("/api/itinerary/quick-remove", id="karachi")
    preview = body["preview"]
    assert len(preview["cancel"]) == 1 and preview["cancel"][0].startswith("Ali's Kitchen: table for 2 on ")
    assert not any("Ali's Kitchen" in x for x in preview["remove"])     # not repeated under Dining


def test_removing_karachi_asks_alis_kitchen_to_cancel_the_table(api, table_booking, empty_state):
    block, event, booking = table_booking
    code, body = api.post("/api/itinerary/quick-remove", id="karachi", confirm=True)
    assert body["ok"] and body["requests"] == 1
    assert "Cancellation request sent to Ali's Kitchen" in body["message"]
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Pending"
    assert event["status"] == "Cancellation requested" and event in block["events"]
    assert "karachi" not in empty_state.quick_added_ids()


def test_restaurant_owner_sees_approve_cancellation(api, table_cancel_requested):
    _, _, booking = table_cancel_requested
    assert f'data-booking-cancel="{booking["id"]}"' in api.page("/restaurant")


def test_live_alert_says_the_guest_asks_to_cancel(api, table_cancel_requested, empty_state):
    _, _, booking = table_cancel_requested
    assert empty_state.booking_notification_id == booking["id"] and empty_state.booking_notification_visible
    assert "<b>Test Guest</b> asks to cancel their table" in api.page("/restaurant/menu")


@pytest.mark.parametrize("status", ["Confirmed", "Declined", "Pending"])
def test_restaurant_cannot_plain_change_a_cancellation_request(api, table_cancel_requested, status):
    _, _, booking = table_cancel_requested
    code, body = api.post("/api/restaurant/bookings/status", id=booking["id"], status=status)
    assert code == 400 and booking["status"] == "Cancel requested"


def test_confirm_all_skips_cancellation_requests(api, table_cancel_requested):
    _, _, booking = table_cancel_requested
    api.post("/api/restaurant/bookings/confirm-all")
    assert booking["status"] == "Cancel requested"


def test_restaurant_approves_table_cancelled_and_gone(api, table_cancel_requested, empty_state):
    block, event, booking = table_cancel_requested
    code, body = api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=True)
    assert body["ok"] and booking["status"] == "Cancelled"
    assert not any(e.get("booking_id") == booking["id"] for b in empty_state.blocks for e in b["events"])
    assert "Table for 2 at Ali" not in api.page("/itinerary")
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "good" and "cancelled your table for 2" in update["text"]


def test_restaurant_keeps_the_table_back_to_awaiting(api, table_cancel_requested, empty_state):
    block, event, booking = table_cancel_requested
    code, body = api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=False)
    assert body["ok"] and booking["status"] == "Pending" and event["status"] == "Awaiting restaurant"
    assert "could not cancel your table" in empty_state.traveller_updates[0]["text"]


def test_restaurant_keeps_a_confirmed_table_back_to_confirmed(api, table_booking, empty_state):
    block, event, booking = table_booking
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Confirmed")
    api.post("/api/itinerary/quick-remove", id="karachi", confirm=True)
    api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=False)
    assert booking["status"] == "Confirmed" and event["status"] == "Confirmed by restaurant"


def test_restaurant_cancellation_without_a_request_is_rejected(api, table_booking):
    _, _, booking = table_booking
    code, body = api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=True)
    assert code == 400 and booking["status"] == "Pending"
    assert api.post("/api/restaurant/bookings/cancellation", id="bk-nope", approve=True)[0] == 400


def test_restaurant_approving_twice_is_refused(api, table_cancel_requested):
    _, _, booking = table_cancel_requested
    api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=True)
    assert api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=True)[0] == 400


# ----- ✕ on a booked table (Edit mode) ---------------------------------------------
def test_x_on_a_booked_table_sends_a_cancellation_request(api, table_booking):
    block, event, booking = table_booking
    code, body = api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert body["outcome"] == "requested" and "Cancellation request sent" in body["message"]
    assert booking["status"] == "Cancel requested" and event in block["events"]
    assert event["status"] == "Cancellation requested"


def test_x_again_just_says_it_is_still_waiting(api, table_booking):
    block, event, booking = table_booking
    api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    code, body = api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert body["outcome"] == "waiting" and event in block["events"]


def test_x_on_a_booked_table_is_blocked_offline(api, table_booking, set_offline):
    block, event, booking = table_booking
    set_offline()
    code, body = api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert code == 503 and booking["status"] == "Pending"


def test_x_on_a_declined_table_removes_it(api, table_booking):
    block, event, booking = table_booking
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Declined")
    code, body = api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert body["outcome"] == "removed" and event not in block["events"]


def test_x_then_approval_removes_the_table_but_keeps_the_block(api, table_booking, empty_state):
    block, event, booking = table_booking
    api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=True)
    assert event not in block["events"] and empty_state.find_block(block["id"]) is not None
