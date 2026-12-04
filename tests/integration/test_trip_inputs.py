"""Shared trip inputs (INTERACTIONS 1.x, 2.1-2.2, 6.3): /api/trip, /api/destination/select, /api/reset."""

import pytest

from ._util import day


def test_reset_restores_the_sample_itinerary(api, current):
    current()                                   # open a page first so the session exists
    api.post("/api/reset", empty=True)
    assert current().blocks == []
    code, body = api.post("/api/reset")
    assert code == 200 and body["ok"]
    assert [b["id"] for b in current().blocks][:2] == ["b-khi-isb", "b-isb"]


def test_start_empty_trip_clears_the_itinerary(api, current):
    assert current().item_count() == 5          # the sketch's sample itinerary
    code, body = api.post("/api/reset", empty=True)
    assert body["ok"] and current().item_count() == 0


def test_valid_trip_is_saved(api, current):
    code, body = api.post("/api/trip", from_city="karachi", to_city="lahore", adults=2, children_under_10=1)
    assert code == 200 and body["ok"], body
    st = current()
    assert (st.from_city, st.to_city, st.adults, st.children_under_10) == ("karachi", "lahore", 2, 1)
    assert body["summary"].startswith("Karachi → Lahore · ")
    assert body["summary"].endswith("2 adults + 1 child")


@pytest.mark.parametrize("data, field", [
    ({"end_date": "2000-01-01"}, "end_date"),                         # return before start
    ({"from_city": "lahore", "to_city": "lahore"}, "to_city"),         # From = To
    ({"to_city": "atlantis"}, "to_city"),                              # not in the preset list
    ({"from_city": "atlantis"}, "from_city"),
    ({"start_date": "31/12/2026"}, "start_date"),                       # bad date format
    ({"adults": 0}, "adults"),
    ({"adults": 10}, "adults"),
    ({"children_under_10": -1}, "children_under_10"),
    ({"children_under_10": 7}, "children_under_10"),
])
def test_invalid_trip_is_rejected_and_state_unchanged(api, current, data, field):
    before = {k: getattr(current(), k) for k in ("start_date", "end_date", "from_city", "to_city", "adults",
                                                 "children_under_10")}
    code, body = api.post("/api/trip", **data)
    assert code == 400 and field in body["errors"]
    assert {k: getattr(current(), k) for k in before} == before


def test_non_numeric_party_size_is_a_validation_error(api):
    code, body = api.post("/api/trip", adults="two")
    assert code == 400


def test_moving_start_past_return_drags_the_return_date(api, current):
    code, body = api.post("/api/trip", start_date=day(20))
    assert body["ok"]
    assert current().end_date == day(20)


@pytest.mark.parametrize("budget, expected", [("60000", 60000), ("1,000,000", 1_000_000), ("5000", 5000)])
def test_budget_is_saved(api, current, budget, expected):
    code, body = api.post("/api/trip", max_budget_pkr=budget)
    assert body["ok"] and current().max_budget_pkr == expected
    assert body["trip"]["max_budget_pkr"] == expected


@pytest.mark.parametrize("budget", ["1000", "4999", "10000001", "abc"])
def test_out_of_range_or_non_numeric_budget_is_rejected(api, current, budget):
    code, body = api.post("/api/trip", max_budget_pkr=budget)
    assert code == 400 and "max_budget_pkr" in body["errors"]
    assert current().max_budget_pkr is None


def test_blank_budget_clears_it(api, current):
    api.post("/api/trip", max_budget_pkr="60000")
    api.post("/api/trip", max_budget_pkr="")
    assert current().max_budget_pkr is None


def test_landmark_card_fills_to_and_keeps_dates_and_party(api, current):
    st = current()
    dates = (st.start_date, st.end_date, st.adults)
    code, body = api.post("/api/destination/select", id="islamabad")
    assert body["to_city"] == "islamabad" and body["to_name"] == "Islamabad"
    st = current()
    assert st.to_city == "islamabad" and (st.start_date, st.end_date, st.adults) == dates


def test_landmark_card_of_the_from_city_is_rejected(api, current):
    code, body = api.post("/api/destination/select", id="karachi")       # default From is Karachi
    assert code == 400 and "already travelling from" in body["error"]
    assert current().to_city == ""


def test_landmark_card_already_on_the_trip_plan_is_rejected(api, current):
    api.post("/api/trip", to_city="islamabad")
    api.post("/api/plan", action="add", city="gilgit")
    code, body = api.post("/api/destination/select", id="gilgit")
    assert code == 400 and "already a stop" in body["error"]


def test_unknown_landmark_card_is_rejected(api):
    code, body = api.post("/api/destination/select", id="atlantis")
    assert code == 400


def test_city_autocomplete_and_nearest_city(api):
    code, cities = api.get_json("/api/cities?q=isla")
    assert code == 200 and any(c["id"] == "islamabad" for c in cities)
    code, body = api.get_json("/api/nearest?lat=33.68&lng=73.04")
    assert body["ok"] and body["id"] == "islamabad"
    code, body = api.get_json("/api/nearest?lat=abc")
    assert code == 400


@pytest.mark.parametrize("key", ["edit_mode", "accessibility_mode", "speak_aloud", "sidebar_open", "offline_mode"])
def test_ui_toggle_flips_and_flips_back(api, current, key):
    before = getattr(current(), key)
    code, body = api.post("/api/ui", key=key)
    assert body["ok"] and body["value"] is (not before) and getattr(current(), key) is (not before)
    api.post("/api/ui", key=key)
    assert getattr(current(), key) is before


def test_ui_toggle_accepts_an_explicit_value_and_rejects_unknown_keys(api, current):
    api.post("/api/ui", key="edit_mode", value=True)
    api.post("/api/ui", key="edit_mode", value=True)
    assert current().edit_mode is True
    code, body = api.post("/api/ui", key="guest")
    assert code == 400
