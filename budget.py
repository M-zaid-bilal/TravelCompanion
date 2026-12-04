"""
budget.py
The trip budget (brief: "accepts ... budget, then all possible options ... are
displayed accordingly").

The traveller's budget (state.max_budget_pkr) is for the WHOLE trip and the whole
group: travel + stays + food. This module estimates that total:

  travel  the fare chosen for each leg (Search -> Fares), else the cheapest one
  stays   the stay chosen for each stop (Search -> Stays), else the cheapest one,
          priced nights x rooms (one room per two adults, as in stay_service)
  food    MEALS_PER_DAY meals out per day at MEAL_PER_PERSON (children count half)

and says how each option in Search would change it: the trip total if you pick
that fare or stay, and whether a restaurant fits the food money that's left.
All amounts are PKR.
"""

import math

import services
from mock_data import STAYS

MEAL_PER_PERSON = 900       # an ordinary meal out, per adult (children count half)
MEALS_PER_DAY = 2


# ---------------------------------------------------------------------------
# Building blocks
# ---------------------------------------------------------------------------
def people(state):
    return state.adults + 0.5 * state.children_under_10


def rooms(state):
    return max(1, math.ceil(state.adults / 2))


def trip_legs(state):
    """Every leg the trip travels: [(key, from, to, one_way)]. Single destination: one two-way leg."""
    if not state.from_city or not state.to_city:
        return []
    plan = state.plan()
    if not state.is_multi():
        return [(f"{state.from_city}>{state.to_city}", state.from_city, state.to_city, False)]
    legs = [(f"{p['from']}>{p['city']}", p["from"], p["city"], True) for p in plan]
    last = plan[-1]["city"]
    legs.append((f"{last}>{state.from_city}", last, state.from_city, True))
    return legs


def cheapest_fare(state, a, b, one_way):
    options = services.estimate_fares(a, b, state.adults, state.children_under_10, one_way)
    return min((o["total"] for o in options), default=0)


def chosen_fares(state):
    """{leg key: cost} for fares added to the itinerary."""
    out = {}
    for block in state.blocks:
        key = block.get("fare_leg") or (block.get("leg_key") if "fare_cost" in block else None)
        if key and "fare_cost" in block:
            out[key] = block["fare_cost"]
    return out


def stay_total(state, price, nights):
    return price * max(1, nights) * rooms(state)


def cheapest_stay_price(city):
    prices = [s["price"] for s in STAYS.get(city, [])]
    return min(prices) if prices else 0


def chosen_stay(state, stop):
    """The stay saved / pre-booked in the itinerary for this stop, if any: (name, price per night)."""
    stays = {s["id"]: s for items in STAYS.values() for s in items}
    for block in state.blocks:
        if block["city"] != stop["city"] or block["kind"] == "transit" or not block.get("stay"):
            continue
        if not (block["start"] <= stop["end"] and block["end"] >= stop["start"]):
            continue
        listing = stays.get(block["stay"].get("id"))
        if listing:
            return listing["name"], listing["price"]
    return None


def meals(state):
    return MEALS_PER_DAY * max(1, state.nights())


def food_total(state):
    return round(meals(state) * people(state) * MEAL_PER_PERSON)


# ---------------------------------------------------------------------------
# The estimate
# ---------------------------------------------------------------------------
def estimate(state, fare_override=None, stay_override=None):
    """
    Trip total for the plan as it stands. fare_override = (leg key, cost) and
    stay_override = (city, total) replace that one part, to price an option
    the traveller is looking at. Returns None until the trip has a destination.
    """
    legs = trip_legs(state)
    if not legs:
        return None
    picked = chosen_fares(state)
    travel, travel_lines = 0, []
    for key, a, b, one_way in legs:
        if fare_override and fare_override[0] == key:
            cost, how = fare_override[1], "this option"
        elif key in picked:
            cost, how = picked[key], "chosen"
        else:
            cost, how = cheapest_fare(state, a, b, one_way), "cheapest"
        travel += cost
        travel_lines.append({"what": f"{services.CITIES[a]['name']} → {services.CITIES[b]['name']}"
                                     + ("" if one_way else " and back"), "cost": cost, "how": how})
    stays, stay_lines = 0, []
    for stop in state.plan():
        city_name = services.CITIES[stop["city"]]["name"]
        if stay_override and stay_override[0] == stop["city"]:
            cost, how, name = stay_override[1], "this option", None
        else:
            chosen = chosen_stay(state, stop)
            if chosen:
                name, price = chosen
                cost, how = stay_total(state, price, stop["nights"]), "chosen"
            else:
                name = None
                cost, how = stay_total(state, cheapest_stay_price(stop["city"]), stop["nights"]), "cheapest"
        stays += cost
        stay_lines.append({"what": f"{name or 'Stay'} · {city_name}, {max(1, stop['nights'])} night"
                                   f"{'s' if stop['nights'] != 1 else ''} × {rooms(state)} room{'s' if rooms(state) != 1 else ''}",
                           "cost": cost, "how": how})
    food = food_total(state)
    total = travel + stays + food
    budget = state.max_budget_pkr
    return {
        "travel": travel, "stays": stays, "food": food, "total": total,
        "lines": travel_lines + stay_lines + [{"what": f"Food: {meals(state)} meals × {people(state):g} people "
                                                       f"(PKR {MEAL_PER_PERSON:,} each, children half)",
                                               "cost": food, "how": "allowance"}],
        "budget": budget,
        "within": budget is None or total <= budget,
        "left": None if budget is None else budget - total,
        "percent": None if not budget else min(100, round(100 * total / budget)),
    }


def fit(state, total):
    """How a trip total compares with the budget (None when no budget is set)."""
    budget = state.max_budget_pkr
    if budget is None or total is None:
        return None
    return {"total": total, "within": total <= budget, "diff": abs(budget - total)}


def fare_fit(state, leg_key, option_total):
    est = estimate(state, fare_override=(leg_key, option_total))
    return fit(state, est and est["total"])


def stay_fit(state, city, option_total):
    est = estimate(state, stay_override=(city, option_total))
    return fit(state, est and est["total"])


def meal_fit(state, price_for_two):
    """A restaurant fits when one meal there for the group is within the food money per meal
    that's left after travel and stays."""
    budget = state.max_budget_pkr
    est = estimate(state)
    if budget is None or est is None:
        return None
    per_meal = max(0, budget - est["travel"] - est["stays"]) / meals(state)
    cost = round(price_for_two / 2 * people(state))
    return {"cost": cost, "per_meal": round(per_meal), "within": cost <= per_meal}
