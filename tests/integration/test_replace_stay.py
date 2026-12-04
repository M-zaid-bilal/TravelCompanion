"""
Saving or pre-booking another stay for a stop whose stay has a live hotel booking
(option A): the app asks first; Replace sends the hotel a cancellation request and
keeps the old booking visible as 'Cancellation requested' until the hotel answers.
"""

import pytest


def stays(block):
    return ([block["stay"]] if block["stay"] else []) + block.get("replaced_stays", [])


@pytest.mark.parametrize("prebook", [False, True])
def test_another_stay_asks_first_and_changes_nothing(api, empty_state, confirmed_hotel_booking, prebook):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena", prebook=prebook)
    assert code == 200 and body["needs_confirm"]
    r = body["replace"]
    assert r["title"] == "Islamabad" and r["new"] == "Serena Hotel Islamabad" and r["requested"] is True
    assert r["line"].startswith("Margalla View Hotel: stay in Rm") and "(confirmed)" in r["line"]
    assert booking["status"] == "Confirmed" and block["stay"]["booking_id"] == booking["id"]


def test_replace_requests_cancellation_and_keeps_the_old_booking_visible(api, empty_state, confirmed_hotel_booking):
    block, booking = confirmed_hotel_booking
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    assert body["ok"] and "Cancellation request sent to Margalla View Hotel" in body["message"]
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Confirmed"
    assert block["stay"]["id"] == "isb-serena"
    old = block["replaced_stays"][0]
    assert old["booking_id"] == booking["id"] and old["status"] == "Cancellation requested"
    html = api.page("/itinerary")
    assert "Serena Hotel Islamabad" in html and "Cancellation requested" in html


def test_pending_booking_is_replaced_the_same_way(api, empty_state, pending_hotel_booking):
    block, booking = pending_hotel_booking
    api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Pending"
    assert block["replaced_stays"][0]["booking_id"] == booking["id"]


def test_hotel_approves_the_replaced_booking_and_it_leaves_the_stop(api, empty_state, confirmed_hotel_booking):
    block, booking = confirmed_hotel_booking
    api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="none")
    assert booking["status"] == "Cancelled"
    assert "replaced_stays" not in block and block["stay"]["id"] == "isb-serena"
    assert empty_state.find_block(block["id"]) is block                 # the stop itself stays


def test_hotel_keeps_the_replaced_booking_and_traveller_sees_both(api, empty_state, confirmed_hotel_booking):
    block, booking = confirmed_hotel_booking
    api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=False)
    assert booking["status"] == "Confirmed"
    old = block["replaced_stays"][0]
    assert old["status"] == "Confirmed by hotel" and old["kept"] is True
    assert "kept this booking" in api.page("/itinerary")


def test_same_hotel_twice_is_refused(api, empty_state, pending_hotel_booking):
    """Bug 6: pre-booking Margalla again made a second booking and orphaned the first."""
    _, booking = pending_hotel_booking
    n = len(empty_state.hotel_bookings)
    for prebook in (True, False):                                       # Save would downgrade it too
        code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=prebook)
        assert code == 400 and "You already have Margalla View" in body["error"]
    assert len(empty_state.hotel_bookings) == n and booking["status"] == "Pending"


def test_offline_replace_that_needs_the_hotel_is_blocked(api, empty_state, confirmed_hotel_booking):
    _, booking = confirmed_hotel_booking
    api.post("/api/ui", key="offline_mode", value=True)
    code, _ = api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    assert code == 503 and booking["status"] == "Confirmed"


def test_replacing_a_stay_without_a_live_booking_needs_no_question(api, empty_state):
    api.post("/api/hotel/view-as-traveller")
    api.post("/api/itinerary/add", type="stay", id="isb-serena")
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla")
    assert body["ok"] and not body.get("needs_confirm")


def test_untick_after_replace_lists_and_keeps_the_waiting_booking(api, empty_state, confirmed_hotel_booking):
    block, booking = confirmed_hotel_booking
    api.post("/api/itinerary/add", type="stay", id="isb-serena", replace=True)
    _, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert any("cancellation already requested" in line for line in body["preview"]["cancel"])
    assert any(line.startswith("Stay: Serena") for line in body["preview"]["remove"])
    api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert block["stay"] is None and block["replaced_stays"][0]["booking_id"] == booking["id"]
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="none")
    assert empty_state.find_block(block["id"]) is None
