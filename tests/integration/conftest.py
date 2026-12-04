"""
Fixtures for the integration layer (see tests/conftest.py for the shared ones).

`current()` always returns the TripState that is live for this test's session,
which matters after /api/reset: reset swaps in a brand-new TripState object.
"""

import pytest

import recommender
from state import get_state


@pytest.fixture(autouse=True)
def isolate_recommender_log():
    """The recommender's event log is platform-wide (shared by every session).
    Restore it after each test so rankings never depend on what other tests clicked."""
    saved = list(recommender.EVENTS.events)
    yield
    recommender.EVENTS.events[:] = saved


@pytest.fixture
def current(client):
    """Callable returning this session's live TripState."""
    def get():
        with client.session_transaction() as sess:
            sid = sess.get("sid")
        if sid is None:
            client.get("/minimal")
            with client.session_transaction() as sess:
                sid = sess["sid"]
        return get_state(sid)
    return get


@pytest.fixture
def set_offline(api):
    """set_offline() / set_offline(False): flip the prototype's 'Simulate offline' switch."""
    def toggle(value=True):
        code, body = api.post("/api/ui", key="offline_mode", value=value)
        assert body.get("value") is value
    return toggle


@pytest.fixture
def islamabad_trip(api, empty_state):
    """Empty itinerary, trip Karachi -> Islamabad (today .. today+3), nothing ticked."""
    api.post("/api/hotel/view-as-traveller")
    return empty_state


@pytest.fixture
def karachi_trip(api, empty_state):
    """Empty itinerary, trip Lahore -> Karachi (today .. today+3), nothing ticked."""
    api.post("/api/restaurant/view-as-traveller")
    return empty_state
