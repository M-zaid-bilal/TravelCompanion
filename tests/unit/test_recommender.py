"""
recommender.py: S = w1*Trend + w2*ContextMatch + w3*UserSim.

recommender.EVENTS is a module-level log seeded at import from the current
date, so these tests build their own engine on a fresh EventLog and never
write to the global one (log_interaction runs against a patched EVENTS).
"""

import datetime as dt
import math

import pytest

import recommender as rec
from mock_data import DESTINATION_FEATURES, TRENDING

NOW = dt.datetime.now()


@pytest.fixture
def log():
    return rec.EventLog()


@pytest.fixture
def engine(log):
    return rec.DestinationRecommender(log)


def all_cards(result):
    return result["international"] + result["local"]


def test_cold_start_uses_half_trend_half_context(engine):
    result = engine.recommend("2026-12-20", history=None)
    assert result["cold_start"] is True
    assert result["weights"] == {"trend": 0.5, "context": 0.5, "user": 0.0}


def test_history_switches_on_user_similarity(engine):
    result = engine.recommend("2026-12-20", history={"lahore": 2.0})
    assert result["cold_start"] is False
    assert result["weights"] == {"trend": 0.35, "context": 0.35, "user": 0.30}


def test_unknown_or_zero_history_still_counts_as_cold_start(engine):
    assert engine.recommend("2026-12-20", history={"atlantis": 5, "lahore": 0})["cold_start"] is True


@pytest.mark.parametrize("history", [None, {"islamabad": 2.0, "naran": 3.0}])
def test_score_is_the_weighted_sum_of_the_three_signals(engine, log, history):
    log.seed(NOW)
    result = engine.recommend("2026-07-10", adults=2, children=1, from_city="karachi", history=history)
    w = result["weights"]
    for card in all_cards(result):
        expected = w["trend"] * card["trend"] + w["context"] * card["context"] + w["user"] * card["user"]
        if card["reason"] == "Your departure city":
            expected *= 0.3
        assert card["score"] == pytest.approx(expected, abs=0.003)


def test_every_card_is_ranked_with_a_reason(engine, log):
    log.seed(NOW)
    result = engine.recommend("2026-07-10", from_city="karachi", history={"swat": 3.0})
    cards = all_cards(result)
    assert sorted(c["id"] for c in cards) == sorted(d["id"] for items in TRENDING.values() for d in items)
    assert all(isinstance(c["reason"], str) and c["reason"] for c in cards)
    for scope in ("international", "local"):
        scores = [c["score"] for c in result[scope]]
        assert scores == sorted(scores, reverse=True)


def test_departure_city_is_pushed_down_and_labelled(engine):
    result = engine.recommend("2026-12-20", from_city="lahore")
    lahore = next(c for c in result["local"] if c["id"] == "lahore")
    assert lahore["reason"] == "Your departure city"
    assert lahore["fare"] is None


def test_over_budget_destinations_are_labelled(engine):
    result = engine.recommend("2026-12-20", from_city="karachi", budget=1000)
    away = [c for c in all_cards(result) if c["id"] != "karachi"]
    assert all(c["over_budget"] and c["reason"] == "Above your budget" for c in away)


def test_destination_in_your_plans_is_labelled(engine):
    result = engine.recommend("2026-12-20", history={"naran": 3.0})
    assert next(c for c in result["local"] if c["id"] == "naran")["reason"] == "In your plans"


def test_season_boosts_context_match(engine):
    summer = engine.context_scores(7, 2, 0, "", None)
    winter = engine.context_scores(1, 2, 0, "", None)
    assert summer["naran"]["season"] == 1.0 and winter["naran"]["season"] == 0.35
    assert summer["naran"]["score"] > winter["naran"]["score"]


def test_children_favour_family_friendly_destinations(engine):
    with_kids = engine.context_scores(12, 2, 1, "", None)
    assert with_kids["dubai"]["party"] == DESTINATION_FEATURES["dubai"]["family_score"]


def test_bad_start_date_falls_back_to_this_month(engine):
    assert engine.recommend("not-a-date")["month"] == dt.date.today().month


# ---------------------------------------------------------------------------
# Trend signal and the event log
# ---------------------------------------------------------------------------
def test_empty_log_gives_zero_trend(engine):
    assert set(engine.trend_scores().values()) == {0.0}


def test_trend_is_normalised_with_the_busiest_destination_at_one(engine, log):
    log.log("lahore", "booking")
    log.log("dubai", "view")
    trend = engine.trend_scores()
    assert trend["lahore"] == pytest.approx(1.0)
    assert 0 < trend["dubai"] < 1
    assert trend["naran"] == 0.0


def test_recent_activity_outweighs_old_activity(log):
    log.log("lahore", "add", NOW)
    log.log("dubai", "add", NOW - dt.timedelta(days=30))
    raw = log.trend_raw(NOW)
    assert raw["lahore"] == pytest.approx(rec.ACTION_WEIGHTS["add"])
    assert raw["dubai"] == pytest.approx(rec.ACTION_WEIGHTS["add"] * math.exp(-rec.DECAY_PER_DAY * 30))
    assert raw["dubai"] < raw["lahore"] / 10


def test_log_ignores_unknown_destinations_and_actions(log):
    log.log("atlantis", "view")
    log.log("lahore", "like")
    assert log.events == []


def test_count_last_7_days(log):
    log.log("swat", "view", NOW - dt.timedelta(days=2))
    log.log("swat", "view", NOW - dt.timedelta(days=10))
    assert log.count_last_7_days(NOW)["swat"] == 1


# ---------------------------------------------------------------------------
# Session history and logging
# ---------------------------------------------------------------------------
def test_user_history_counts_itinerary_cities_and_clicks(empty_trip):
    empty_trip.quick_add("lahore")
    empty_trip.rec_history = [("lahore", "view"), ("dubai", "add")]
    assert rec.user_history(empty_trip) == {"lahore": 3.0, "dubai": 3.0}


def test_user_history_ignores_transit_blocks(trip):
    history = rec.user_history(trip)          # seed: ISB, LHR, PEW stays + KHI transit
    assert "karachi" not in history and history["islamabad"] == 2.0


def test_log_interaction_writes_platform_log_and_session(empty_trip, monkeypatch):
    fresh = rec.EventLog()
    monkeypatch.setattr(rec, "EVENTS", fresh)
    rec.log_city(empty_trip, "islamabad", "search")
    rec.log_interaction(empty_trip, "atlantis", "view")
    assert [(d, a) for d, a, _ in fresh.events] == [("islamabad", "search")]
    assert empty_trip.rec_history == [("islamabad", "search")]
