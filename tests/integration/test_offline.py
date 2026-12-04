"""Offline mode (INTERACTIONS 6.2, NFR4): live features return 503, saved data stays viewable."""

import pytest

from ._util import GUEST, TABLE_TIME, day

NEEDS_NETWORK = [
    ("/api/share", {}),
    ("/api/invite", {"contact": "family@example.com"}),
    ("/api/calendar/sync", {"consent": True}),
    ("/api/password", {"current": "travel123", "new": "newpass99", "confirm": "newpass99"}),
    ("/api/reviews", {"kind": "stay", "id": "isb-serena", "stars": 5, "text": "Offline review attempt",
                      "trip_type": "Solo"}),
    ("/api/reviews/helpful", {"kind": "dining", "id": "khi-alis", "review_id": "rv-ak-1"}),
    ("/api/reviews/reply", {"kind": "dining", "id": "khi-alis", "review_id": "rv-ak-1", "text": "Thanks!"}),
    ("/api/reviews/remove", {"id": "isb-margalla", "review_id": "rv-x"}),
    ("/api/restaurant/book", dict(GUEST, date=day(0), time=TABLE_TIME)),
    ("/api/payments/pay", {"id": "pay-x", "method": "card"}),
]


@pytest.mark.signed_in
@pytest.mark.parametrize("url, data", NEEDS_NETWORK, ids=[n[0] for n in NEEDS_NETWORK])
def test_live_features_are_blocked_offline(api, state, set_offline, url, data):
    set_offline()
    code, body = api.post(url, data)
    assert code == 503 and "offline" in body["error"]


def test_fare_add_is_blocked_offline(api, empty_state, set_offline):
    api.post("/api/trip", to_city="lahore")
    set_offline()
    code, body = api.post("/api/itinerary/add", type="fare", id="fl-0")
    assert code == 503 and empty_state.item_count() == 0


def test_partner_hotel_prebook_is_blocked_offline(api, islamabad_trip, set_offline):
    before = len(islamabad_trip.hotel_bookings)
    set_offline()
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert code == 503 and len(islamabad_trip.hotel_bookings) == before


@pytest.mark.parametrize("url", ["/itinerary", "/minimal", "/mega", "/results"])
def test_saved_itinerary_and_home_still_open_offline(api, state, set_offline, url):
    set_offline()
    html = api.page(url)
    assert "You're offline" in html


def test_itinerary_editing_still_works_offline(api, state, set_offline):
    set_offline()
    code, body = api.post("/api/itinerary/notes", block_id="b-lhr", notes="Offline note")
    assert body["ok"] and state.find_block("b-lhr")["notes"] == "Offline note"


def test_offline_search_does_not_log_a_search(api, empty_state, set_offline):
    api.post("/api/trip", to_city="lahore")
    set_offline()
    api.page("/results?tab=stays")
    assert ("lahore", "search") not in empty_state.rec_history


@pytest.mark.signed_in
def test_back_online_features_work_again(api, state, set_offline):
    set_offline()
    set_offline(False)
    code, body = api.post("/api/share")
    assert body["ok"]
