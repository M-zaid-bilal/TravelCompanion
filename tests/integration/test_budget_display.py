"""
Brief: the app "accepts ... budget, then all possible options ... are displayed
accordingly". The trip budget changes what Search shows and the itinerary card.
"""

import re

import pytest

import budget


@pytest.fixture
def trip(api, empty_state):
    api.post("/api/trip", from_city="karachi", to_city="islamabad", adults=2, children_under_10=1)
    return empty_state


def badges(html):
    return len(re.findall(r'class="fit ok"', html)), len(re.findall(r'class="fit over"', html))


def test_without_a_budget_there_are_no_badges_but_an_estimate(api, trip):
    html = api.page("/results?tab=stays")
    assert badges(html) == (0, 0)
    assert "Set a trip budget" in html and "Within budget only" not in html


def test_a_generous_budget_marks_everything_within(api, trip):
    api.post("/api/trip", max_budget_pkr="10000000")
    ok, over = badges(api.page("/results?tab=stays"))
    assert ok > 0 and over == 0


def test_a_small_budget_changes_what_is_marked(api, trip):
    """The examiner's check: type a small budget and the same lists look different."""
    api.post("/api/trip", max_budget_pkr="10000000")
    generous = badges(api.page("/results?tab=fares"))
    cheapest = budget.estimate(trip)["total"]
    api.post("/api/trip", max_budget_pkr=str(cheapest))
    tight = badges(api.page("/results?tab=fares"))
    assert tight[1] > generous[1] and tight[0] > 0           # some over now, the cheapest still fits


def test_budget_line_says_within_or_over(api, trip):
    cheapest = budget.estimate(trip)["total"]
    api.post("/api/trip", max_budget_pkr=str(cheapest + 1000))
    assert "(within budget)" in api.page("/results")
    api.post("/api/trip", max_budget_pkr=str(max(5000, cheapest - 1000)))
    assert "over)" in api.page("/results")


def test_within_budget_filter_hides_the_rest_and_says_how_many(api, trip):
    cheapest = budget.estimate(trip)["total"]
    api.post("/api/trip", max_budget_pkr=str(cheapest + 2000))
    def cards(page):                     # the stay cards only: not the Recommended box, not other tabs
        stays = page[page.index("Showing <b>"):page.index('id="panel-dining"')]
        return stays[stays.index("</section>") + 10:] if "ttlPicks" in stays else stays
    all_ok, all_over = badges(cards(api.page("/results?tab=stays")))
    html = api.page("/results?tab=stays&fit=1")
    ok, over = badges(cards(html))
    assert over == 0 and ok == all_ok
    assert re.search(r"\d+ stays? over budget hidden", html) and "show all" in html


def test_filter_is_ignored_without_a_budget(api, trip):
    assert badges(api.page("/results?tab=stays&fit=1")) == (0, 0)
    assert "over budget hidden" not in api.page("/results?tab=stays&fit=1")


def test_stay_filters_keep_the_budget_filter(api, trip):
    api.post("/api/trip", max_budget_pkr="200000")
    html = api.page("/results?tab=stays&fit=1")
    assert '<input type="hidden" name="fit" value="1">' in html


def test_restaurants_show_their_meal_cost_against_the_food_money(api, trip):
    api.post("/api/restaurant/view-as-traveller")
    api.post("/api/trip", from_city="lahore", to_city="karachi", max_budget_pkr="60000")
    html = api.page("/results?tab=dining")
    assert "Meal for your group" in html
    assert "fits your food budget" in html or "per meal left" in html


def test_itinerary_shows_the_budget_card(api, trip):
    api.post("/api/trip", max_budget_pkr="200000")
    html = api.page("/itinerary")
    assert "Trip budget" in html and "left" in html and 'role="progressbar"' in html
    assert "Karachi → Islamabad and back" in html and "cheapest option" in html


def test_itinerary_card_follows_what_you_choose(api, trip):
    api.post("/api/trip", max_budget_pkr="200000")
    api.post("/api/itinerary/add", type="stay", id="isb-serena")
    html = api.page("/itinerary")
    assert "Serena Hotel Islamabad" in html and "your choice" in html


def test_itinerary_card_says_when_over_budget(api, trip):
    api.post("/api/trip", max_budget_pkr="5000")
    assert "over budget" in api.page("/itinerary")


def test_itinerary_without_a_budget_shows_the_estimate(api, trip):
    html = api.page("/itinerary")
    assert "Estimated trip cost" in html and "set a trip budget" in html


def picks(html):
    box = html[html.index("Recommended for you"):html.index("</ol>", html.index("Recommended for you"))] \
        if "</ol>" in html[html.index("Recommended for you"):] else html[html.index("Recommended for you"):]
    return re.findall(r'href="#stay-([\w-]+)"', box)


def test_recommended_picks_prefer_stays_within_budget(api, trip):
    cheapest = budget.estimate(trip)["total"]
    api.post("/api/trip", max_budget_pkr=str(cheapest + 30000))
    html = api.page("/results?tab=stays")
    ids = picks(html)
    fits = {s_id for s_id in ids if re.search(rf'id="stay-{s_id}".*?class="fit ok"', html, re.S)}
    first_over = next((i for i, s_id in enumerate(ids) if s_id not in fits), len(ids))
    assert all(s_id in fits for s_id in ids[:first_over]) and all(s_id not in fits for s_id in ids[first_over:])
    assert ids and ids[0] in fits


def test_with_the_filter_on_picks_are_all_within_budget(api, trip):
    cheapest = budget.estimate(trip)["total"]
    api.post("/api/trip", max_budget_pkr=str(cheapest + 2000))
    html = api.page("/results?tab=stays&fit=1")
    box = html[html.index("Recommended for you"):]
    box = box[:box.index("Showing") if "Showing" in box else len(box)]
    assert "over budget" not in box.split("</section>")[0]


def test_when_only_camping_fits_a_family_is_told_the_closest_hotel(api, trip):
    cheapest = budget.estimate(trip)["total"]                    # cheapest Islamabad stay is the campsite
    api.post("/api/trip", max_budget_pkr=str(cheapest + 2000))
    html = api.page("/results?tab=stays")
    assert "No hotel fits your budget" in html and "Margalla View Hotel" in html.split("No hotel fits")[1][:200]
    assert picks(html) == ["isb-margalla", "isb-hotelone", "isb-marriott"]   # least over first, no campsite
    filtered = api.page("/results?tab=stays&fit=1")
    assert picks(filtered) == [] and "No hotel fits your budget" in filtered  # the campsite is listed, not recommended
