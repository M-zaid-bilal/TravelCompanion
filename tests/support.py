"""Helpers shared by the test layers (import as: from support import live_state)."""

from state import state_for_session

DEMO_TRAVELLER = {"email": "ayesha.khan@example.com", "password": "travel123"}
DEMO_OWNERS = {"restaurant": {"email": "ali@aliskitchen.pk", "password": "kitchen123"},
               "hotel": {"email": "owner@margallaview.pk", "password": "margalla123"}}


def live_state(client):
    """The TripState this client's session sees right now (signed-in account, else guest)."""
    with client.session_transaction() as sess:
        sid, uid, trip_of = sess.get("sid"), sess.get("uid"), sess.get("trip_of")
    if trip_of and uid:                                  # editing a family member's trip
        from state import member_can_edit, state_for_user
        family = state_for_user(trip_of)
        if family is not None and member_can_edit(family, uid):
            return family
    if sid is None:
        client.get("/minimal")
        with client.session_transaction() as sess:
            sid, uid = sess["sid"], sess.get("uid")
    return state_for_session(sid, uid)
