"""stay_service.py: FR3 Match score and ranking, FR4 filters."""

import pytest

import stay_service as ss
from mock_data import STAYS


def stay(**overrides):
    base = {"id": "x", "name": "X", "type": "hotel", "price": 10000, "rating": 4.4, "reviews": 500,
            "nearest_spot": "Somewhere", "spot_km": 1.0, "amenities": ["Wi-Fi"]}
    return dict(base, **overrides)


def ctx(**overrides):
    return dict({"targets": [], "adults": 2, "children": 0, "party": "Couple", "median_price": 10000}, **overrides)


def test_weights_match_the_readme():
    assert ss.WEIGHTS == {"rating": 0.30, "distance": 0.25, "value": 0.20, "party": 0.15, "reviews": 0.10}
    assert sum(ss.WEIGHTS.values()) == pytest.approx(1.0)


def test_score_is_the_weighted_sum_of_its_parts():
    score, parts, reasons, caveats = ss.score_stay(stay(), ctx())
    assert set(parts) == set(ss.WEIGHTS)
    assert all(0 <= v <= 1 for v in parts.values())
    assert score == round(100 * sum(ss.WEIGHTS[k] * v for k, v in parts.items()))


@pytest.mark.parametrize("rating, part", [(3.5, 0.0), (3.0, 0.0), (4.25, 0.5), (5.0, 1.0)])
def test_rating_part_scales_from_3_5_to_5(rating, part):
    _, parts, _, _ = ss.score_stay(stay(rating=rating), ctx())
    assert parts["rating"] == pytest.approx(part)


def test_closer_stays_score_higher_on_distance():
    near = ss.score_stay(stay(spot_km=0.5), ctx())[1]["distance"]
    far = ss.score_stay(stay(spot_km=8), ctx())[1]["distance"]
    assert near > far
    assert near == pytest.approx(1 / (1 + 0.5 / 2))


def test_far_stay_gets_a_transport_caveat():
    caveats = ss.score_stay(stay(spot_km=8), ctx())[3]
    assert any("plan for transport" in c for c in caveats)


def test_cheaper_than_median_gets_value_reason():
    _, parts, reasons, _ = ss.score_stay(stay(price=5000), ctx())
    assert parts["value"] == pytest.approx(0.75)
    assert len(reasons) <= 2
    _, _, all_reasons, _ = ss.score_stay(stay(price=5000, rating=4.0, spot_km=9), ctx())
    assert "50% below the typical price here" in all_reasons


def test_camping_with_children_is_penalised_and_flagged():
    camp = stay(type="camping", amenities=["Tents"])
    with_kids = ss.score_stay(camp, ctx(children=1, party="Family"))
    hotel_kids = ss.score_stay(dict(camp, type="hotel"), ctx(children=1, party="Family"))
    assert with_kids[0] < hotel_kids[0]
    assert "Basic facilities for young children" in with_kids[3]


def test_sold_out_halves_the_score_and_drops_reasons():
    normal = ss.score_stay(stay(rating=4.8, price=5000), ctx())
    sold = ss.score_stay(stay(rating=4.8, price=5000, sold_out=True), ctx())
    assert sold[0] == pytest.approx(normal[0] / 2, abs=1)
    assert sold[2] == [] and sold[3] == ["Sold out for your dates"]


def test_party_fit_favours_family_amenities_for_children():
    family = ss._party_fit(stay(amenities=["Family rooms", "Pool"]), 2, 1)[0]
    plain = ss._party_fit(stay(amenities=["Wi-Fi"]), 2, 1)[0]
    assert family > plain


def test_km_between_is_symmetric_and_zero_for_same_point():
    a, b = (33.68, 73.05), (31.52, 74.36)
    assert ss.km_between(a, a) == 0
    assert ss.km_between(a, b) == pytest.approx(ss.km_between(b, a))
    assert 250 < ss.km_between(a, b) < 300            # Islamabad - Lahore


def test_distance_to_listed_nearest_spot_uses_listed_km():
    serena = next(s for s in STAYS["islamabad"] if s["id"] == "isb-serena")
    assert ss.distance_to_spot(serena, {"id": "isb-faisal", "name": "Faisal Mosque"}) == serena["spot_km"]


# ---------------------------------------------------------------------------
# search(): ranking rules from the README
# ---------------------------------------------------------------------------
@pytest.fixture
def family(empty_trip):
    empty_trip.adults, empty_trip.children_under_10 = 2, 1
    return empty_trip


@pytest.mark.parametrize("city", [
    "islamabad",
    "swat",
    "naran",
    "gilgit",          # regression: camping (62) used to outrank Riveria Hotel (52) here
])
def test_camping_is_shown_but_never_ranked_first_for_children(family, city):
    result = ss.search(family, city)
    assert any(s["type"] == "camping" for s in result["stays"])
    assert result["picks"][0]["type"] != "camping"
    assert result["stays"][0]["type"] != "camping"


def test_sold_out_partner_hotel_is_never_a_top_pick(family):
    result = ss.search(family, "islamabad", overrides={"isb-margalla": {"sold_out": True, "price": 1000}})
    assert "isb-margalla" in [s["id"] for s in result["stays"]]
    assert "isb-margalla" not in [p["id"] for p in result["picks"]]


def test_top_picks_are_three_best_matches_with_one_best_match(family):
    result = ss.search(family, "islamabad")
    picks = result["picks"]
    assert len(picks) == ss.TOP_PICKS
    assert [p["match"] for p in picks] == sorted((p["match"] for p in picks), reverse=True)
    assert picks[0].get("best_match") is True
    assert all(len(s["reasons"]) <= 2 for s in result["stays"])


def test_match_breakdown_lists_every_weight(family):
    s = ss.search(family, "lahore")["stays"][0]
    assert [p["weight"] for p in s["match_parts"]] == [30, 25, 20, 15, 10]


def test_partner_override_sets_live_price(family):
    s = next(x for x in ss.search(family, "islamabad", overrides={"isb-margalla": {"price": 15000}})["stays"]
             if x["id"] == "isb-margalla")
    assert s["price"] == 15000
    assert s["total"] == 15000 * family.nights() * s["rooms"]


def test_planned_sights_become_distance_targets(family):
    family.add_sight("isb-monument")
    assert ss.search(family, "islamabad")["planned"] == ["Pakistan Monument"]


# ---------------------------------------------------------------------------
# FR4 filters and sorts
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("kwargs, check", [
    ({"max_price": 15000}, lambda s: s["price"] <= 15000),
    ({"min_rating": 4.5}, lambda s: s["rating"] >= 4.5),
    ({"stay_type": "camping"}, lambda s: s["type"] == "camping"),
    ({"spot_id": "isb-faisal", "max_km": 3}, lambda s: s["spot_dist"] is not None and s["spot_dist"] <= 3),
])
def test_filters_keep_only_matching_stays(family, kwargs, check):
    result = ss.search(family, "islamabad", **kwargs)
    assert result["stays"] and all(check(s) for s in result["stays"])
    assert len(result["stays"]) < result["total"]


@pytest.mark.parametrize("sort, key", [
    ("price", lambda s: s["price"]),
    ("rating", lambda s: -s["rating"]),
    ("reviews", lambda s: -s["reviews"]),
    ("nearest", lambda s: s["spot_dist"]),
])
def test_sorts(family, sort, key):
    stays = ss.search(family, "lahore", sort=sort)["stays"]
    assert [key(s) for s in stays] == sorted(key(s) for s in stays)


def test_spot_filter_measures_distance_to_that_spot(family):
    result = ss.search(family, "islamabad", spot_id="isb-monument")
    assert result["spot"]["name"] == "Pakistan Monument"
    assert all(s["spot_name"] == "Pakistan Monument" for s in result["stays"])
