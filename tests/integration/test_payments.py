"""Hotel cancellation fees and mock payments (INTERACTIONS 9.5, 14.x)."""

import re

import pytest

import hotel_service as hs


def approve(api, booking, **charge):
    return api.post("/api/hotel/bookings/cancellation", dict(id=booking["id"], approve=True, **charge))


@pytest.fixture
def due_payment(api, cancel_requested_booking, empty_state):
    """Cancellation approved with a custom PKR 2,500 fee. Returns (booking, payment)."""
    _, booking = cancel_requested_booking
    code, body = approve(api, booking, charge="custom", fee=2500)
    assert body["ok"], body
    return booking, empty_state.payments[0]


def test_pre_booking_and_hotel_confirming_charge_nothing(api, confirmed_hotel_booking, empty_state):
    assert empty_state.payments == []


@pytest.mark.parametrize("charge", [
    {"charge": "custom", "fee": 0},
    {"charge": "custom", "fee": -10},
    {"charge": "custom", "fee": "abc"},
    {"charge": "custom"},
    {"charge": "half"},
])
def test_invalid_cancellation_charge_is_rejected(api, cancel_requested_booking, empty_state, charge):
    _, booking = cancel_requested_booking
    code, body = approve(api, booking, **charge)
    assert code == 400 and booking["status"] == "Cancel requested" and empty_state.payments == []


def test_custom_fee_above_the_full_stay_is_rejected(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    total = hs.booking_total(empty_state, booking)
    code, body = approve(api, booking, charge="custom", fee=total + 1)
    assert code == 400 and f"PKR {total:,}" in body["error"]


@pytest.mark.parametrize("fee_of_total", [lambda t: 1, lambda t: t], ids=["PKR 1", "full stay"])
def test_custom_fee_boundaries_are_accepted(api, cancel_requested_booking, empty_state, fee_of_total):
    _, booking = cancel_requested_booking
    fee = fee_of_total(hs.booking_total(empty_state, booking))
    code, body = approve(api, booking, charge="custom", fee=fee)
    assert body["ok"] and empty_state.payments[0]["amount"] == fee


def test_approve_with_a_custom_fee_creates_a_due_payment(api, due_payment, empty_state):
    booking, payment = due_payment
    assert booking["status"] == "Cancelled" and booking["cancel_fee"] == 2500
    assert payment["amount"] == 2500 and payment["status"] == "Due" and payment["payee"] == "Margalla View Hotel"
    assert payment["what"].startswith(f"Cancellation fee · Rm {booking['room']}, ")
    assert booking["payment_id"] == payment["id"] and empty_state.payments_due() == [payment]


def test_traveller_is_told_the_fee_is_due(api, due_payment, empty_state):
    update = empty_state.traveller_updates[0]
    assert update["tone"] == "bad" and "cancellation fee of PKR 2,500" in update["text"]


def test_approve_with_full_charge_bills_the_whole_stay(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    code, body = approve(api, booking, charge="full")
    assert body["ok"] and empty_state.payments[0]["amount"] == hs.booking_total(empty_state, booking) == 36000


def test_full_charge_uses_the_daily_rates(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    api.post("/api/hotel/rates", date=booking["start"], rates={"standard": 13000, "deluxe": 18500, "suite": 26000})
    approve(api, booking, charge="full")
    assert empty_state.payments[0]["amount"] == 13000 + 12000 * (booking["nights"] - 1)


def test_approve_with_no_charge_creates_no_payment(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    code, body = approve(api, booking, charge="none")
    assert body["ok"] and empty_state.payments == [] and "payment_id" not in booking
    assert "at no charge" in empty_state.traveller_updates[0]["text"]


def test_itinerary_shows_payments_card_with_a_pay_button(api, due_payment):
    _, payment = due_payment
    html = api.page("/itinerary")
    assert 'id="ttlPayments"' in html and f'data-pay="{payment["id"]}"' in html and "PKR 2,500" in html


def test_itinerary_has_no_payments_card_without_fees(api, cancel_requested_booking):
    assert 'id="ttlPayments"' not in api.page("/itinerary")


def test_paying_is_blocked_offline(api, due_payment, set_offline):
    _, payment = due_payment
    set_offline()
    code, body = api.post("/api/payments/pay", id=payment["id"], method="card")
    assert code == 503 and payment["status"] == "Due"


@pytest.mark.parametrize("data", [{"method": "bitcoin"}, {}, {"method": ""}])
def test_unknown_payment_method_is_rejected(api, due_payment, data):
    _, payment = due_payment
    code, body = api.post("/api/payments/pay", dict(id=payment["id"], **data))
    assert code == 400 and payment["status"] == "Due"


def test_unknown_payment_is_rejected(api, due_payment):
    assert api.post("/api/payments/pay", id="pay-nope", method="card")[0] == 400


@pytest.mark.parametrize("method, label", [("card", "Card •••• 4242 (mock)"), ("jazzcash", "JazzCash (mock)"),
                                           ("easypaisa", "Easypaisa (mock)")])
def test_mock_pay_marks_it_paid_with_a_receipt(api, due_payment, method, label):
    booking, payment = due_payment
    code, body = api.post("/api/payments/pay", id=payment["id"], method=method)
    assert body["ok"] and payment["status"] == "Paid" and payment["method"] == label
    assert re.fullmatch(r"RC-[0-9A-F]{8}", payment["receipt"]) and body["receipt"] == payment["receipt"]
    assert "Paid PKR 2,500 to Margalla View Hotel" in body["message"]
    assert booking["fee_paid"] is True


def test_paying_twice_is_refused(api, due_payment):
    _, payment = due_payment
    api.post("/api/payments/pay", id=payment["id"], method="card")
    receipt = payment["receipt"]
    code, body = api.post("/api/payments/pay", id=payment["id"], method="jazzcash")
    assert code == 400 and "Already paid" in body["error"] and payment["receipt"] == receipt


def test_paid_fee_shows_receipt_and_no_pay_button(api, due_payment):
    _, payment = due_payment
    api.post("/api/payments/pay", id=payment["id"], method="card")
    html = api.page("/itinerary")
    assert f'data-pay="{payment["id"]}"' not in html
    assert f"receipt {payment['receipt']} · non-refundable" in html


def test_hotel_view_all_shows_the_fee_unpaid_then_paid(api, due_payment):
    _, payment = due_payment
    assert "Fee PKR 2,500 · unpaid" in api.page("/hotel")
    api.post("/api/payments/pay", id=payment["id"], method="card")
    html = api.page("/hotel")
    assert "Fee PKR 2,500 · paid" in html and "Fee PKR 2,500 · unpaid" not in html


def test_hotel_view_all_shows_no_charge(api, cancel_requested_booking):
    _, booking = cancel_requested_booking
    approve(api, booking, charge="none")
    html = api.page("/hotel")
    assert re.search(r'Cancelled</span>\s*<small class="muted">No charge</small>', html)


def test_two_fees_are_listed_newest_first(api, cancel_requested_booking, new_hotel_booking, empty_state):
    _, first = cancel_requested_booking
    approve(api, first, charge="custom", fee=1000)
    block, second = new_hotel_booking()
    api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    approve(api, second, charge="custom", fee=2000)
    assert [p["amount"] for p in empty_state.payments] == [2000, 1000]
