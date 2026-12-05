"""TripState owner operations: hotel bookings, rates, rooms, payments, restaurant tables."""

import datetime as dt

from .builders import TODAY, iso


# ---------------------------------------------------------------------------
# Hotel bookings
# ---------------------------------------------------------------------------
def test_add_hotel_booking_takes_the_first_free_room_and_holds_it_today(trip):
    booking = trip.add_hotel_booking("Guest", "0300-1234567", "standard", iso(0), 2)
    assert (booking["room"], booking["status"], booking["source"]) == (101, "Pending", "Online")
    assert trip.hotel_bookings[0] is booking
    assert trip.find_room(101)["status"] == "held"


def test_future_hotel_booking_does_not_change_todays_room_status(trip):
    booking = trip.add_hotel_booking("Guest", "", "deluxe", iso(30), 2)
    assert trip.find_room(booking["room"])["status"] in ("available", "booked", "booked_online")
    assert trip.find_room(booking["room"])["status"] != "held"


def test_add_hotel_booking_returns_none_when_sold_out(trip):
    for r in trip.hotel_rooms:
        if r["type"] == "suite":
            trip.set_room_status(r["number"], "closed")
    assert trip.add_hotel_booking("Guest", "", "suite", iso(10), 1) is None


def test_accepting_tonights_online_booking_marks_room_booked_online(trip):
    booking = trip.decide_hotel_booking("hb-1", True)
    assert booking["status"] == "Confirmed"
    assert trip.find_room(102)["status"] == "booked_online"
    assert trip.traveller_updates == []                # sample booking: not this traveller's


def test_declining_tonights_booking_frees_the_held_room(trip):
    trip.decide_hotel_booking("hb-1", False)
    assert trip.find_hotel_booking("hb-1")["status"] == "Declined"
    assert trip.find_room(102)["status"] == "available"


def test_accepting_a_later_booking_leaves_the_room_alone(trip):
    trip.decide_hotel_booking("hb-3", True)            # Phone booking from tomorrow, room 112
    assert trip.find_room(112)["status"] == "booked"


def test_decide_only_answers_pending_bookings(trip):
    trip.decide_hotel_booking("hb-1", True)
    trip.decide_hotel_booking("hb-1", False)
    assert trip.find_hotel_booking("hb-1")["status"] == "Confirmed"
    assert trip.decide_hotel_booking("hb-none", True) is None


def test_hotel_answer_reaches_the_traveller(hotel_trip):
    trip, block, booking = hotel_trip
    trip.decide_hotel_booking(booking["id"], True)
    assert block["stay"]["status"] == "Confirmed by hotel"
    assert trip.traveller_updates[0]["tone"] == "good"
    assert f"Rm {booking['room']}" in trip.traveller_updates[0]["text"]
    assert trip.unread_updates() == trip.owner_answers()                  # "request sent" is in the bell only


def test_hotel_decline_reaches_the_traveller(hotel_trip):
    trip, block, booking = hotel_trip
    trip.decide_hotel_booking(booking["id"], False)
    assert block["stay"]["status"] == "Declined by hotel"
    assert trip.traveller_updates[0]["tone"] == "bad"
    trip.mark_updates_read()
    assert trip.unread_updates() == []


# ---------------------------------------------------------------------------
# Rates and rooms
# ---------------------------------------------------------------------------
def test_apply_rates_stores_only_overrides(trip):
    trip.apply_rates(iso(5), {"standard": 13000, "deluxe": 18000, "suite": 26000})
    assert trip.daily_rates == {iso(5): {"standard": 13000}}


def test_apply_base_rates_removes_the_date(trip):
    trip.apply_rates(iso(5), {"standard": 13000})
    trip.apply_rates(iso(5), {"standard": 12000})
    assert iso(5) not in trip.daily_rates


def test_reset_rates(trip):
    trip.apply_rates(iso(5), {"suite": 30000})
    trip.reset_rates(iso(5))
    trip.reset_rates(iso(6))                            # nothing to reset is fine
    assert trip.daily_rates == {}


def test_set_room_status_clears_desk_payment_when_walk_in_leaves(trip):
    trip.set_room_status(101, "booked")
    trip.mark_room_paid_at_desk(101)
    trip.set_room_status(101, "booked")
    assert trip.find_room(101)["paid_at_desk"] is True
    trip.set_room_status(101, "available")
    assert "paid_at_desk" not in trip.find_room(101)
    assert trip.set_room_status(999, "closed") is None


def test_mark_paid_at_desk(trip):
    assert trip.mark_paid_at_desk("hb-3")["paid_at_desk"] is True
    assert trip.mark_paid_at_desk("hb-none") is None
    assert trip.mark_room_paid_at_desk(999) is None


# ---------------------------------------------------------------------------
# Payments (mock)
# ---------------------------------------------------------------------------
def fee_payment(cancel_requested_hotel_trip, fee=4000):
    trip, _, booking = cancel_requested_hotel_trip
    trip.decide_hotel_cancellation(booking["id"], True, fee)
    return trip, booking, trip.payments[0]


def test_pay_marks_due_fee_paid_with_receipt(cancel_requested_hotel_trip):
    trip, booking, payment = fee_payment(cancel_requested_hotel_trip)
    assert trip.payments_due() == [payment]
    paid = trip.pay(payment["id"], "card")
    assert paid["status"] == "Paid" and paid["method"] == "card"
    assert paid["paid_on"] == TODAY.isoformat() and paid["receipt"].startswith("RC-")
    assert booking["fee_paid"] is True
    assert trip.payments_due() == []


def test_paying_twice_is_a_no_op(cancel_requested_hotel_trip):
    trip, _, payment = fee_payment(cancel_requested_hotel_trip)
    receipt = trip.pay(payment["id"], "card")["receipt"]
    again = trip.pay(payment["id"], "wallet")
    assert again["receipt"] == receipt and again["method"] == "card"
    assert trip.pay("pay-none", "card") is None


# ---------------------------------------------------------------------------
# Restaurant tables
# ---------------------------------------------------------------------------
def test_traveller_table_goes_into_the_itinerary_awaiting_restaurant(empty_trip):
    date = (TODAY + dt.timedelta(days=2)).isoformat()
    booking = empty_trip.add_booking("Ayesha", 4, "0300-1234567", date, "19:30", from_traveller=True)
    block = empty_trip.blocks[0]
    assert (block["city"], block["start"], block["end"], block["source"]) == ("karachi", date, date, "day")
    event = block["events"][0]
    assert (event["booking_id"], event["status"], event["kind"]) == (booking["id"], "Awaiting restaurant", "meal")
    assert block["dining"] == ["Ali's Kitchen"]
    assert empty_trip.booking_notification_id == booking["id"]


def test_walk_in_table_does_not_touch_the_itinerary(empty_trip):
    booking = empty_trip.add_booking("Walk-in", 2, "", iso(0), "09:30", source="Phone")
    assert empty_trip.blocks == []
    times = [(b["date"], b["time"]) for b in empty_trip.current_bookings]
    assert times == sorted(times) and booking in empty_trip.current_bookings


def test_restaurant_confirm_reaches_the_traveller(table_trip):
    trip, _, event, booking = table_trip
    trip.set_booking_status(booking["id"], "Confirmed")
    assert event["status"] == "Confirmed by restaurant"
    assert trip.traveller_updates[0]["tone"] == "good"


def test_restaurant_decline_reaches_the_traveller(table_trip):
    trip, _, event, booking = table_trip
    trip.set_booking_status(booking["id"], "Declined")
    assert event["status"] == "Declined by restaurant"
    assert "Try another time" in trip.traveller_updates[0]["text"]


def test_answering_a_sample_booking_sends_no_update(trip):
    trip.set_booking_status("bk-1", "Confirmed")
    assert trip.find_booking("bk-1")["status"] == "Confirmed"
    assert trip.traveller_updates == []
    assert trip.set_booking_status("bk-none", "Confirmed") is None


def test_confirm_all_bookings_confirms_pending_and_tells_traveller(table_trip):
    trip, _, event, _ = table_trip
    assert trip.confirm_all_bookings() == 4             # 3 sample bookings + the traveller's
    assert all(b["status"] == "Confirmed" for b in trip.current_bookings)
    assert event["status"] == "Confirmed by restaurant"
    assert len(trip.owner_answers()) == 1
    assert trip.confirm_all_bookings() == 0
