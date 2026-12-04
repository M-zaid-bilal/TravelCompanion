"""TripState cancellation requests: traveller removes a booked destination, owner approves or keeps it."""

import hotel_service as hs

from .builders import book_table, prebook_margalla


# ---------------------------------------------------------------------------
# Traveller side: removing a destination with a live booking
# ---------------------------------------------------------------------------
def test_untick_with_pending_hotel_booking_requests_cancellation(hotel_trip):
    trip, block, booking = hotel_trip
    result, _ = trip.quick_remove("islamabad", confirm=True)
    assert result["requests"] == ["hotel"] and result["kept"] is True
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Pending"
    assert block["stay"]["status"] == "Cancellation requested"
    assert [e["kind"] for e in block["events"]] == ["checkin", "checkout"]
    assert block["sights"] == [] and block["pending_removal"] is True
    assert "owner approves the cancellation" in block["notes"]


def test_cancel_requested_booking_is_still_confirmed_and_holds_its_room(cancel_requested_hotel_trip):
    trip, _, booking = cancel_requested_hotel_trip
    assert booking["cancel_prev"] == "Confirmed" and hs.is_confirmed(booking)
    start, end = hs.booking_dates(booking)
    assert booking["room"] not in [r["number"] for r in hs.free_rooms(trip, "standard", start, end)]
    assert trip.find_room(booking["room"])["status"] == "booked_online"


def test_second_removal_preview_says_cancellation_already_requested(cancel_requested_hotel_trip):
    trip, block, _ = cancel_requested_hotel_trip
    preview = trip.removal_preview(block)
    assert preview["cancel"][0].endswith("(cancellation already requested)")
    assert "Your notes" not in preview["remove"]


def test_declined_booking_is_simply_removed(hotel_trip):
    trip, block, booking = hotel_trip
    trip.decide_hotel_booking(booking["id"], False)
    assert trip.removal_preview(block, "islamabad")["cancel"] == []
    result, _ = trip.quick_remove("islamabad", confirm=True)
    assert result["requests"] == [] and result["kept"] is False
    assert booking["status"] == "Declined"


def test_removing_a_booked_table_event_asks_the_restaurant(table_trip):
    trip, block, event, booking = table_trip
    assert trip.remove_event(block["id"], event["id"]) == "requested"
    assert booking["status"] == "Cancel requested" and booking["cancel_prev"] == "Pending"
    assert event["status"] == "Cancellation requested"
    assert trip.booking_notification_id == booking["id"] and trip.booking_notification_visible
    assert trip.remove_event(block["id"], event["id"]) == "waiting"
    assert event in block["events"]


def test_untick_with_a_table_keeps_only_the_table(table_trip):
    trip, block, event, booking = table_trip
    trip.add_day_item(block["start"], "Beach walk", time="18:00")
    result, _ = trip.quick_remove("karachi", confirm=True)
    assert result["requests"] == ["restaurant"]
    assert block["events"] == [event] and event["status"] == "Cancellation requested"
    assert block["dining"] == []


# ---------------------------------------------------------------------------
# Hotel owner answers
# ---------------------------------------------------------------------------
def test_approve_without_fee_releases_room_and_drops_the_stay(cancel_requested_hotel_trip):
    trip, block, booking = cancel_requested_hotel_trip
    trip.decide_hotel_cancellation(booking["id"], True, 0)
    assert booking["status"] == "Cancelled" and booking["cancel_fee"] == 0 and "cancel_prev" not in booking
    assert trip.find_room(booking["room"])["status"] == "available"
    assert trip.find_block(block["id"]) is None                 # nothing else waiting: block goes
    assert trip.payments == []
    assert trip.traveller_updates[0]["tone"] == "good" and "at no charge" in trip.traveller_updates[0]["text"]


def test_approve_on_a_plan_stop_keeps_the_empty_block(empty_trip):
    empty_trip.to_city = "lahore"
    empty_trip.plan_add_stop("islamabad", 2)
    block, booking = prebook_margalla(empty_trip)
    empty_trip.delete_block(block["id"], confirm=True)          # stays: owner must answer
    assert booking["status"] == "Cancel requested" and empty_trip.find_block(block["id"]) is block
    empty_trip.decide_hotel_cancellation(booking["id"], True)
    assert block["stay"] is None and block["events"] == [] and "pending_removal" not in block
    assert empty_trip.find_block(block["id"]) is block          # plan stop keeps its block


def test_approve_with_fee_creates_a_due_payment(cancel_requested_hotel_trip):
    trip, _, booking = cancel_requested_hotel_trip
    trip.decide_hotel_cancellation(booking["id"], True, 5000)
    payment = trip.payments[0]
    assert (payment["amount"], payment["status"], payment["booking_id"]) == (5000, "Due", booking["id"])
    assert booking["payment_id"] == payment["id"]
    assert payment["what"].startswith(f"Cancellation fee · Rm {booking['room']}, ")
    update = trip.traveller_updates[0]
    assert update["tone"] == "bad" and "PKR 5,000" in update["text"]


def test_keep_booking_restores_status_and_itinerary(cancel_requested_hotel_trip):
    trip, block, booking = cancel_requested_hotel_trip
    trip.decide_hotel_cancellation(booking["id"], False)
    assert booking["status"] == "Confirmed" and "cancel_prev" not in booking
    assert block["stay"]["status"] == "Confirmed by hotel"
    assert "owner kept this booking" in block["notes"]
    assert trip.find_room(booking["room"])["status"] == "booked_online"
    assert trip.traveller_updates[0]["tone"] == "bad"


def test_keep_a_pending_booking_goes_back_to_awaiting_hotel(hotel_trip):
    trip, block, booking = hotel_trip
    trip.quick_remove("islamabad", confirm=True)
    trip.decide_hotel_cancellation(booking["id"], False)
    assert booking["status"] == "Pending" and block["stay"]["status"] == "Awaiting hotel"


def test_approving_a_pending_booking_today_frees_the_held_room(hotel_trip):
    trip, _, booking = hotel_trip
    assert trip.find_room(booking["room"])["status"] == "held"
    trip.quick_remove("islamabad", confirm=True)
    trip.decide_hotel_cancellation(booking["id"], True)
    assert trip.find_room(booking["room"])["status"] == "available"


def test_cancellation_decision_needs_a_request(confirmed_hotel_trip):
    trip, _, booking = confirmed_hotel_trip
    assert trip.decide_hotel_cancellation(booking["id"], True, 999) is booking
    assert booking["status"] == "Confirmed" and trip.payments == []
    assert trip.decide_hotel_cancellation("hb-none", True) is None


# ---------------------------------------------------------------------------
# Restaurant owner answers
# ---------------------------------------------------------------------------
def test_approve_table_cancellation_drops_it_from_the_itinerary(table_trip):
    trip, block, event, booking = table_trip
    trip.remove_event(block["id"], event["id"])
    trip.decide_table_cancellation(booking["id"], True)
    assert booking["status"] == "Cancelled"
    assert event not in block["events"]
    assert trip.traveller_updates[0]["tone"] == "good"


def test_keep_table_restores_previous_status(table_trip):
    trip, block, event, booking = table_trip
    trip.set_booking_status(booking["id"], "Confirmed")
    trip.remove_event(block["id"], event["id"])
    trip.decide_table_cancellation(booking["id"], False)
    assert booking["status"] == "Confirmed" and "cancel_prev" not in booking
    assert event["status"] == "Confirmed by restaurant"
    assert trip.traveller_updates[0]["tone"] == "bad"


def test_approving_the_last_waiting_table_removes_a_ticked_off_block(table_trip):
    trip, block, _, booking = table_trip
    trip.quick_remove("karachi", confirm=True)
    assert trip.find_block(block["id"]) is block
    trip.decide_table_cancellation(booking["id"], True)
    assert trip.find_block(block["id"]) is None


def test_table_cancellation_decision_needs_a_request(table_trip):
    trip, _, _, booking = table_trip
    trip.decide_table_cancellation(booking["id"], True)
    assert booking["status"] == "Pending"


def test_retick_while_waiting_clears_the_removal_note(table_trip):
    trip, block, _, _ = table_trip
    trip.quick_remove("karachi", confirm=True)
    again, error = trip.quick_add("karachi")
    assert error is None and again is block
    assert "pending_removal" not in block
    assert block["notes"] == "Added from Trending (Quaid's Mausoleum)."


def test_second_table_on_another_day_gets_its_own_block(empty_trip):
    block, _, _ = book_table(empty_trip, date=empty_trip.start_date)
    other, _, _ = book_table(empty_trip, date=empty_trip.end_date)
    assert block is not other and other["source"] == "day"
