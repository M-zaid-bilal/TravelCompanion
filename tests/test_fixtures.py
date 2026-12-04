"""Sanity checks for the shared fixtures in conftest.py."""


def test_each_test_gets_its_own_session(app, state):
    other = app.test_client()
    other.get("/minimal")
    with other.session_transaction() as sess:
        from state import get_state
        assert get_state(sess["sid"]) is not state


def test_pending_hotel_booking(pending_hotel_booking):
    block, booking = pending_hotel_booking
    assert booking["status"] == "Pending"
    assert block["stay"]["status"] == "Awaiting hotel"
    assert "islamabad" in block["trending"]


def test_cancel_requested_booking(cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    assert booking["cancel_prev"] == "Confirmed"
    assert "islamabad" not in empty_state.quick_added_ids()


def test_table_booking(table_booking):
    block, event, booking = table_booking
    assert booking["status"] == "Pending" and event["status"] == "Awaiting restaurant"
    assert "karachi" in block["trending"]
