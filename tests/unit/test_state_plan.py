"""TripState multi-destination trip plan: plan(), stop edits and the plan <-> itinerary sync."""

import pytest

from .builders import iso


@pytest.fixture
def single(empty_trip):
    """Karachi -> Lahore, today .. today+3."""
    empty_trip.to_city = "lahore"
    return empty_trip


@pytest.fixture
def multi(single):
    """Karachi -> Lahore (3 nights) -> Islamabad (2 nights) -> back to Karachi."""
    assert single.plan_add_stop("islamabad", 2) is None
    return single


def plan_blocks(trip):
    return [b for b in trip.blocks if b.get("source") == "plan"]


def leg_keys(trip):
    return sorted(b["leg_key"] for b in trip.blocks if b.get("source") == "plan-leg")


def test_no_plan_without_a_destination(empty_trip):
    assert empty_trip.plan() == []


def test_single_destination_plan_uses_trip_dates(single):
    assert single.plan() == [{"index": 0, "city": "lahore", "from": "karachi", "start": iso(0), "end": iso(3),
                              "nights": 3}]
    assert single.is_multi() is False


def test_adding_a_stop_chains_dates_and_extends_the_trip(multi):
    plan = multi.plan()
    assert [(p["city"], p["from"], p["start"], p["end"]) for p in plan] == [
        ("lahore", "karachi", iso(0), iso(3)),
        ("islamabad", "lahore", iso(3), iso(5)),
    ]
    assert multi.end_date == iso(5)
    assert multi.is_multi() is True


@pytest.mark.parametrize("city, message", [
    ("atlantis", "Pick a city from the list."),
    ("karachi", "Karachi is where you start. The trip returns there at the end."),
    ("lahore", "Lahore is already on your trip plan."),
])
def test_plan_add_stop_validation(single, city, message):
    assert single.plan_add_stop(city) == message
    assert single.stops == []


def test_plan_add_stop_needs_a_destination_first(empty_trip):
    assert empty_trip.plan_add_stop("lahore") == "Choose your first destination (To) before adding stops."


def test_plan_has_at_most_four_destinations(multi):
    assert multi.plan_add_stop("swat") is None
    assert multi.plan_add_stop("gilgit") is None
    assert multi.plan_add_stop("naran") == "A trip plan can have up to 4 destinations."
    assert len(multi.plan()) == 4


@pytest.mark.parametrize("nights, kept", [(0, 1), (-3, 1), (99, 14), (5, 5)])
def test_plan_add_stop_clamps_nights(single, nights, kept):
    single.plan_add_stop("swat", nights)
    assert single.stops[-1]["nights"] == kept


def test_plan_remove_stop(multi):
    assert multi.plan_remove_stop(5) == "Unknown stop."
    assert multi.plan_remove_stop(1) is None
    assert multi.plan_cities() == ["lahore"]
    assert multi.end_date == iso(3)


def test_cannot_remove_the_only_destination(single):
    assert single.plan_remove_stop(0) == "Your trip needs at least one destination. Change To instead."


def test_removing_the_first_stop_makes_the_next_one_to(multi):
    multi.plan_remove_stop(0)
    assert multi.to_city == "islamabad" and multi.stops == []


def test_plan_move_stop_swaps_order_and_dates(multi):
    assert multi.plan_move_stop(1, -1) is None
    assert [(p["city"], p["nights"]) for p in multi.plan()] == [("islamabad", 2), ("lahore", 3)]
    assert multi.to_city == "islamabad"


@pytest.mark.parametrize("index, delta", [(0, -1), (1, 1), (7, -1)])
def test_plan_move_stop_out_of_range(multi, index, delta):
    assert multi.plan_move_stop(index, delta) == "That stop can't move further."


def test_plan_set_nights(multi):
    assert multi.plan_set_nights(0, 5) is None
    assert multi.plan()[1]["start"] == iso(5)
    assert multi.end_date == iso(7)


@pytest.mark.parametrize("index, nights, message", [
    (9, 3, "Unknown stop."),
    (0, 0, "Nights per stop must be between 1 and 14."),
    (1, 15, "Nights per stop must be between 1 and 14."),
])
def test_plan_set_nights_validation(multi, index, nights, message):
    assert multi.plan_set_nights(index, nights) == message


def test_single_destination_length_comes_from_trip_dates(single):
    assert single.plan_set_nights(0, 4) == ("Use the trip dates to change the length of a "
                                            "single-destination trip.")


@pytest.mark.parametrize("city, message", [
    ("atlantis", "Pick a city from the list."),
    ("islamabad", "Islamabad is a destination on your trip plan. Remove it first, or pick another start."),
    ("karachi", None),
])
def test_plan_set_from_validation(multi, city, message):
    assert multi.plan_set_from(city) == message
    assert multi.from_city == "karachi"


def test_plan_set_from_moves_the_travel_legs(multi):
    assert multi.plan_set_from("peshawar") is None
    assert leg_keys(multi) == ["islamabad>peshawar", "lahore>islamabad", "peshawar>lahore"]


# ---------------------------------------------------------------------------
# sync_plan_blocks and dates_for_city
# ---------------------------------------------------------------------------
def test_sync_creates_one_block_per_stop_and_one_per_leg_including_home(multi):
    assert [(b["city"], b["start"], b["end"]) for b in plan_blocks(multi)] == [
        ("lahore", iso(0), iso(3)), ("islamabad", iso(3), iso(5))]
    assert leg_keys(multi) == ["islamabad>karachi", "karachi>lahore", "lahore>islamabad"]
    home = next(b for b in multi.blocks if b.get("leg_key") == "islamabad>karachi")
    assert home["start"] == home["end"] == iso(5) and home["kind"] == "transit"


def test_sync_is_idempotent(multi):
    ids = [b["id"] for b in multi.blocks]
    multi.sync_plan_blocks()
    assert [b["id"] for b in multi.blocks] == ids


def test_sync_moves_a_filled_stops_stay_with_its_new_dates(multi):
    multi.add_stay("isb-serena")
    multi.plan_set_nights(0, 4)
    block = next(b for b in plan_blocks(multi) if b["city"] == "islamabad")
    assert (block["start"], block["end"], block["stay"]["nights"]) == (iso(4), iso(6), 2)
    assert {e["kind"]: e["date"] for e in block["events"]} == {"checkin": iso(4), "checkout": iso(6)}


def test_removed_empty_stop_loses_its_block(multi):
    multi.plan_remove_stop(1)
    assert [b["city"] for b in plan_blocks(multi)] == []          # back to a single destination
    assert not any(b["city"] == "islamabad" for b in multi.blocks)


def test_removed_stop_keeps_what_the_traveller_added(multi):
    multi.add_sight("isb-faisal")
    multi.plan_remove_stop(1)
    kept = next(b for b in multi.blocks if b["city"] == "islamabad")
    assert kept["source"] == "search" and kept["sights"] == ["Faisal Mosque"]


def test_dates_for_city_uses_the_stops_dates_on_a_multi_trip(multi):
    assert multi.dates_for_city("islamabad") == (iso(3), iso(5))
    assert multi.dates_for_city("swat") == (multi.start_date, multi.end_date)


def test_dates_for_city_on_a_single_trip_is_the_trip(single):
    assert single.dates_for_city("lahore") == (iso(0), iso(3))


def test_adding_a_sight_for_a_stop_lands_in_that_stops_block(multi):
    block, _ = multi.add_sight("isb-faisal")
    assert block["source"] == "plan" and (block["start"], block["end"]) == (iso(3), iso(5))
