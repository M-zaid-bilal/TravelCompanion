"""
Shared fixtures for the pytest suite.

Layers:
  tests/unit/         pure functions and TripState methods, no Flask
  tests/integration/  JSON endpoints and pages through Flask's test client
  tests/regression/   one test per bug that was found and fixed
  tests/e2e/          real browser (Playwright), opt-in:  pytest -m e2e

Every test gets its own Flask test client, so its own session cookie and its
own fresh TripState (see helpers.current_state). Tests never depend on order.
"""

import datetime as dt
import os
import tempfile

import pytest

# Tests never touch instance/travel.db: point the app at a throwaway database before importing it.
os.environ["OTC_DB"] = os.path.join(tempfile.mkdtemp(prefix="otc-tests-"), "test.db")
os.environ.setdefault("OTC_DEMO", "1")
# Real use hashes passwords with scrypt (slow on purpose); tests use a cheap method so they run fast.
os.environ.setdefault("OTC_HASH_METHOD", "pbkdf2:sha256:1000")
os.environ.setdefault("OTC_DB_FAST", "1")
# Never send real WhatsApp / email from the tests, even if .env has the keys (tests that check
# sending turn it back on with fake senders).
os.environ["OTC_SEND_MESSAGES"] = "0"

import db  # noqa: E402
import state as state_store  # noqa: E402
from app import app as flask_app  # noqa: E402
from state import TripState  # noqa: E402

from support import DEMO_TRAVELLER, live_state  # noqa: E402

TODAY = dt.date.today()


# ---------------------------------------------------------------------------
# Isolation: every test starts with a fresh database, sessions and shared world
# ---------------------------------------------------------------------------
@pytest.fixture(autouse=True)
def fresh_world():
    db.wipe_db()                    # only the demo accounts remain
    state_store.forget_all()        # no guest / account states in memory
    state_store.reset_world()       # the sample restaurant + hotel
    # Most tests exercise features, not access control: owner screens are open unless a
    # test asks for the real check with the owner_login fixture.
    flask_app.config.update(OWNER_LOGIN_REQUIRED=False, DEMO_MODE=True)
    yield
    flask_app.config.update(OWNER_LOGIN_REQUIRED=True)


@pytest.fixture
def owner_login():
    """Turn on the real check: /restaurant and /hotel need that owner signed in."""
    flask_app.config["OWNER_LOGIN_REQUIRED"] = True


# ---------------------------------------------------------------------------
# Pure state (unit tests)
# ---------------------------------------------------------------------------
@pytest.fixture
def trip():
    """A fresh TripState with the sample data, outside Flask."""
    return TripState()


@pytest.fixture
def empty_trip(trip):
    """A fresh TripState with an empty itinerary."""
    trip.saved_itinerary = {"title": "Travel Itinerary", "blocks": []}
    return trip


# ---------------------------------------------------------------------------
# Flask (integration tests)
# ---------------------------------------------------------------------------
class Api:
    """Small wrapper around the test client: api.post(url, **json) -> (status, json)."""

    def __init__(self, client):
        self.client = client

    def post(self, url, data=None, **kwargs):
        resp = self.client.post(url, json={**(data or {}), **kwargs})
        return resp.status_code, (resp.get_json(silent=True) or {})

    def get_json(self, url):
        resp = self.client.get(url)
        return resp.status_code, (resp.get_json(silent=True) or {})

    def page(self, url):
        """Rendered HTML of a page (asserts it loaded)."""
        resp = self.client.get(url)
        assert resp.status_code == 200, f"GET {url} -> {resp.status_code}"
        return resp.get_data(as_text=True)


@pytest.fixture
def app():
    flask_app.config.update(TESTING=True)
    return flask_app


@pytest.fixture
def client(app, request):
    """A browser. Tests marked @pytest.mark.signed_in start signed in as the demo traveller."""
    with app.test_client() as c:
        if request.node.get_closest_marker("signed_in"):
            c.get("/minimal")
            resp = c.post("/api/auth/login", json=DEMO_TRAVELLER)
            assert resp.get_json()["ok"], resp.get_json()
        yield c


@pytest.fixture
def api(client):
    return Api(client)


@pytest.fixture
def state(client):
    """The TripState behind this test's session (same object the endpoints change)."""
    return live_state(client)


@pytest.fixture
def empty_state(api):
    """This session, reset to an empty itinerary."""
    api.client.get("/minimal")                  # create the session first: /api/reset reuses its id
    api.post("/api/reset", empty=True)
    return live_state(api.client)


# ---------------------------------------------------------------------------
# Ready-made scenarios
# ---------------------------------------------------------------------------
def _new_hotel_booking(api, st):
    """Pre-book Margalla View (partner hotel) for an Islamabad trip; returns (block, booking)."""
    api.post("/api/hotel/view-as-traveller")
    known = {b["id"] for b in st.hotel_bookings}
    _, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert body.get("ok"), body
    booking = next(b for b in st.hotel_bookings if b["id"] not in known)
    block = next(b for b in st.blocks if b["stay"] and b["stay"].get("booking_id") == booking["id"])
    return block, booking


@pytest.fixture
def pending_hotel_booking(api, empty_state):
    """Islamabad ticked with +, Margalla View pre-booked (Pending). Returns (block, booking)."""
    api.post("/api/itinerary/quick-add", id="islamabad")
    return _new_hotel_booking(api, empty_state)


@pytest.fixture
def confirmed_hotel_booking(api, pending_hotel_booking):
    """Same as pending_hotel_booking, after the hotel accepted it."""
    block, booking = pending_hotel_booking
    api.post("/api/hotel/bookings/decide", id=booking["id"], accept=True)
    assert booking["status"] == "Confirmed"
    return block, booking


@pytest.fixture
def cancel_requested_booking(api, confirmed_hotel_booking):
    """Confirmed Margalla booking that the traveller removed (status 'Cancel requested')."""
    block, booking = confirmed_hotel_booking
    _, body = api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert body.get("ok") and booking["status"] == "Cancel requested", body
    return block, booking


@pytest.fixture
def table_booking(api, empty_state):
    """Karachi ticked with +, a table at Ali's Kitchen booked by the traveller. Returns (block, event, booking)."""
    api.post("/api/restaurant/view-as-traveller")
    api.post("/api/itinerary/quick-add", id="karachi")
    _, body = api.post("/api/restaurant/book", name="Test Guest", phone="0300-1234567", party=2,
                          date=empty_state.start_date, time="14:00")
    assert body.get("ok"), body
    booking_id = body["booking"]["id"]
    block, event = next((b, e) for b in empty_state.blocks for e in b["events"] if e.get("booking_id") == booking_id)
    return block, event, empty_state.find_booking(booking_id)


@pytest.fixture
def new_hotel_booking(api, empty_state):
    """Factory: call it to make another pre-booked Margalla booking. Returns (block, booking)."""
    return lambda: _new_hotel_booking(api, empty_state)
