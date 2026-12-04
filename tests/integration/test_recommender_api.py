"""Trending Destinations recommender (INTERACTIONS 11.x) through /api/recommendations and the home views."""

import datetime as dt

import pytest

from ._util import day, next_month_day


@pytest.fixture
def family_trip_from_karachi(api, empty_state):
    api.post("/api/trip", from_city="karachi", start_date=day(6), end_date=day(9), adults=2, children_under_10=1)
    return empty_state


def recs(api):
    code, body = api.get_json("/api/recommendations")
    assert code == 200
    return body


def test_every_card_is_ranked(api, family_trip_from_karachi):
    rec = recs(api)
    assert len(rec["international"]) == 5 and len(rec["local"]) == 6
    scores = [r["score"] for r in rec["local"]]
    assert scores == sorted(scores, reverse=True)


def test_no_history_uses_cold_start_weights(api, family_trip_from_karachi):
    rec = recs(api)
    assert rec["cold_start"] is True
    assert rec["weights"] == {"trend": 0.5, "context": 0.5, "user": 0}


def test_every_card_has_a_reason_pill(api, family_trip_from_karachi):
    rec = recs(api)
    assert all(r["reason"] for r in rec["international"] + rec["local"])


def test_from_city_is_ranked_last_locally_with_its_own_pill(api, family_trip_from_karachi):
    last = recs(api)["local"][-1]
    assert last["id"] == "karachi" and last["reason"] == "Your departure city"


def test_july_puts_a_northern_valley_in_the_local_top_three(api, family_trip_from_karachi):
    july = next_month_day(7)
    api.post("/api/trip", start_date=july.isoformat(), end_date=(july + dt.timedelta(days=3)).isoformat(),
             children_under_10=0)
    top3 = [r["id"] for r in recs(api)["local"][:3]]
    assert {"swat", "gilgit", "naran"} & set(top3), top3


def test_low_budget_flags_expensive_trips(api, family_trip_from_karachi):
    api.post("/api/trip", max_budget_pkr="60000")
    intl = recs(api)["international"]
    assert all(r["over_budget"] for r in intl)
    assert any(r["reason"] == "Above your budget" for r in intl)


def test_after_quick_add_the_ranking_is_personalised(api, family_trip_from_karachi):
    api.post("/api/itinerary/quick-add", id="gilgit")
    rec = recs(api)
    assert rec["cold_start"] is False and rec["weights"]["user"] > 0
    gilgit = next(r for r in rec["local"] if r["id"] == "gilgit")
    assert gilgit["reason"] == "In your plans"


def test_card_tap_is_logged_as_a_view(api, family_trip_from_karachi):
    api.post("/api/destination/select", id="lahore")
    assert ("lahore", "view") in family_trip_from_karachi.rec_history


def test_partner_prebook_is_logged_as_a_booking(api, empty_state):
    api.post("/api/hotel/view-as-traveller")
    api.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert ("islamabad", "booking") in empty_state.rec_history


@pytest.mark.parametrize("view", ["/mega", "/minimal"])
def test_home_views_show_the_reason_pills(api, family_trip_from_karachi, view):
    assert "dest-reason" in api.page(view)
