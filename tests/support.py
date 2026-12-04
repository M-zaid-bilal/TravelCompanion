"""Helpers shared by the test layers (import as: from support import live_state)."""

from state import state_for_session

DEMO_TRAVELLER = {"email": "ayesha.khan@example.com", "password": "travel123"}
DEMO_OWNERS = {"restaurant": {"email": "ali@aliskitchen.pk", "password": "kitchen123"},
               "hotel": {"email": "owner@margallaview.pk", "password": "margalla123"}}


def live_state(client):
    """The TripState this client's session sees right now (signed-in account, else guest)."""
    with client.session_transaction() as sess:
        sid, uid = sess.get("sid"), sess.get("uid")
    if sid is None:
        client.get("/minimal")
        with client.session_transaction() as sess:
            sid, uid = sess["sid"], sess.get("uid")
    return state_for_session(sid, uid)
