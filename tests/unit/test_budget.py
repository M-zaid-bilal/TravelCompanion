"""budget.py: the whole-trip estimate (travel + stays + food) and how each option fits."""

import pytest

import budget
import services
from mock_data import STAYS


def must(value):
    """The estimate / fit exists (the type checker can't know the trip has a destination)."""
    assert value is not None
    return value


def estimate(trip, **kw):
    return must(budget.estimate(trip, **kw))


def fare_fit(trip, *args):
    return must(budget.fare_fit(trip, *args))


def stay_fit(trip, *args):
    return must(budget.stay_fit(trip, *args))


def meal_fit(trip, *args):
    return must(budget.meal_fit(trip, *args))


@pytest.fixture
def family(empty_trip):
    """Karachi -> Islamabad, 2 adults + 1 child, default 3 nights."""
    empty_trip.from_city, empty_trip.to_city = "karachi", "islamabad"
    empty_trip.adults, empty_trip.children_under_10 = 2, 1
    return empty_trip


def cheapest_two_way(trip):
    return min(o["total"] for o in services.estimate_fares("karachi", "islamabad", trip.adults, trip.children_under_10))


def test_no_destination_means_no_estimate(empty_trip):
    empty_trip.to_city = ""
    assert budget.estimate(empty_trip) is None


def test_estimate_is_cheapest_travel_plus_cheapest_stay_plus_food(family):
    est = estimate(family)
    nights = family.nights()
    cheapest_stay = min(s["price"] for s in STAYS["islamabad"])
    assert est["travel"] == cheapest_two_way(family)
    assert est["stays"] == cheapest_stay * nights * 1                          # 2 adults -> 1 room
    assert est["food"] == round(budget.MEALS_PER_DAY * nights * 2.5 * budget.MEAL_PER_PERSON)
    assert est["total"] == est["travel"] + est["stays"] + est["food"]
    assert [line["how"] for line in est["lines"]] == ["cheapest", "cheapest", "allowance"]


@pytest.mark.parametrize("adults, rooms", [(1, 1), (2, 1), (3, 2), (4, 2), (5, 3)])
def test_one_room_per_two_adults(family, adults, rooms):
    family.adults = adults
    assert budget.rooms(family) == rooms


def test_children_count_half_for_food(family):
    family.children_under_10 = 0
    without = estimate(family)["food"]
    family.children_under_10 = 2
    assert estimate(family)["food"] == round(without * 3 / 2)


def test_no_budget_means_always_within_and_no_fits(family):
    est = estimate(family)
    assert est["budget"] is None and est["within"] and est["left"] is None
    assert budget.fare_fit(family, "karachi>islamabad", 1_000_000) is None
    assert budget.stay_fit(family, "islamabad", 1) is None
    assert budget.meal_fit(family, 2000) is None


def test_budget_within_and_over(family):
    total = estimate(family)["total"]
    family.max_budget_pkr = total
    est = estimate(family)
    assert est["within"] and est["left"] == 0 and est["percent"] == 100
    family.max_budget_pkr = total - 1
    est = estimate(family)
    assert not est["within"] and est["left"] == -1


def test_fare_option_changes_only_the_travel_part(family):
    base = estimate(family)
    family.max_budget_pkr = base["total"] + 5000
    pricier = base["travel"] + 10000
    fit = fare_fit(family, "karachi>islamabad", pricier)
    assert fit["total"] == base["total"] + 10000 and not fit["within"] and fit["diff"] == 5000
    assert fare_fit(family, "karachi>islamabad", base["travel"])["within"]


def test_stay_option_changes_only_the_stay_part(family):
    base = estimate(family)
    family.max_budget_pkr = base["total"]
    fit = stay_fit(family, "islamabad", base["stays"] + 1)
    assert fit["total"] == base["total"] + 1 and not fit["within"] and fit["diff"] == 1


def test_chosen_fare_replaces_the_cheapest(family):
    option = max(services.estimate_fares("karachi", "islamabad", 2, 1), key=lambda o: o["total"])
    family.add_fare(option)
    est = estimate(family)
    assert est["travel"] == option["total"]                 # counted once, not for both blocks
    assert est["lines"][0]["how"] == "chosen"


def test_chosen_stay_replaces_the_cheapest(family):
    serena = next(s for s in STAYS["islamabad"] if s["id"] == "isb-serena")
    family.add_stay("isb-serena")
    est = estimate(family)
    assert est["stays"] == serena["price"] * family.nights() * 1
    assert est["lines"][1]["how"] == "chosen" and "Serena" in est["lines"][1]["what"]


def test_multi_stop_trip_counts_every_leg_and_stop(family):
    family.plan_add_stop("gilgit", 2)
    est = estimate(family)
    keys = [key for key, *_ in budget.trip_legs(family)]
    assert keys == ["karachi>islamabad", "islamabad>gilgit", "gilgit>karachi"]
    assert len([l for l in est["lines"] if l["how"] != "allowance"]) == 3 + 2      # 3 legs + 2 stops


def test_chosen_leg_fare_on_a_multi_stop_trip(family):
    family.plan_add_stop("gilgit", 2)
    option = services.estimate_fares("islamabad", "gilgit", 2, 1, one_way=True)[-1]
    family.set_leg_fare("islamabad", "gilgit", option, option["total"])
    est = estimate(family)
    leg = next(l for l in est["lines"] if l["what"] == "Islamabad → Gilgit")
    assert leg["cost"] == option["total"] and leg["how"] == "chosen"


def test_meal_fit_uses_the_food_money_left(family):
    base = estimate(family)
    family.max_budget_pkr = base["travel"] + base["stays"] + budget.meals(family) * 2000
    assert meal_fit(family, 1600)["within"]          # 1600/2 × 2.5 people = 2000 per meal
    assert not meal_fit(family, 1700)["within"]
    family.max_budget_pkr = base["travel"]                  # nothing left for food
    assert meal_fit(family, 100)["per_meal"] == 0
