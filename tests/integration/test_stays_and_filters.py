"""Stay recommendations + filters on Search -> Stays (INTERACTIONS 4.5-4.6; FR3/FR4)."""

import re

import pytest


@pytest.fixture
def isb_family(api, state):
    api.post("/api/trip", from_city="karachi", to_city="islamabad", adults=2, children_under_10=1)
    return state


def test_stays_tab_shows_recommended_for_you_with_a_best_match(api, isb_family):
    html = api.page("/results?tab=stays")
    assert 'id="ttlPicks"' in html and '<span class="tag good">Best match</span>' in html
    assert html.count('<span class="tag good">Best match</span>') >= 1


def test_every_stay_card_shows_a_match_score_and_why(api, isb_family):
    html = api.page("/results?tab=stays")
    total = int(re.search(r"Showing <b>(\d+)</b> of (\d+) stays", html).group(2))
    assert html.count("match · why?") == total == 5


def test_near_tourist_spot_measures_distances_to_that_spot(api, isb_family):
    html = api.page("/results?tab=stays&spot=isb-faisal&max_km=3&sort=nearest")
    assert "distances to <b>Faisal Mosque</b>" in html
    dists = [float(x) for x in re.findall(r"([\d.]+) km to <b>Faisal Mosque</b>", html)]
    assert dists, "no distances rendered"
    assert dists == sorted(dists) and all(d <= 3 for d in dists)


def test_min_rating_and_max_price_filters(api, isb_family):
    html = api.page("/results?tab=stays&min_rating=4.5&max_price=45000")
    assert "Islamabad Marriott" in html
    assert "Serena Hotel Islamabad" not in html and "Hotel One Blue Area" not in html
    assert "Clear filters" in html


def test_type_filter(api, isb_family):
    html = api.page("/results?tab=stays&type=camping")
    assert "Margalla Hills Camping Site" in html and "Serena Hotel Islamabad" not in html


@pytest.mark.parametrize("query", ["max_km=x&min_rating=y&max_price=z", "sort=bogus", "spot=nowhere", "stop=abc"])
def test_bad_filter_values_do_not_crash(api, isb_family, query):
    assert api.page("/results?tab=stays&" + query)


def test_match_ranking_changes_with_the_party(api, isb_family):
    api.post("/api/trip", children_under_10=0, adults=1)
    solo = api.page("/results?tab=stays&sort=match")
    assert solo.index("Margalla Hills Camping Site") < solo.index("Serena Hotel Islamabad")


@pytest.mark.parametrize("dsort", ["rating", "reviews", "price", "near", "bogus"])
def test_dining_sorts_render(api, state, dsort):
    api.post("/api/trip", to_city="karachi", from_city="lahore")
    assert "Ali&#39;s Kitchen" in api.page(f"/results?tab=dining&dsort={dsort}")
