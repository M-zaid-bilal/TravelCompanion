"""TripState itinerary mutations: city blocks, stays, dining, sights, fares, day items, notes."""

import pytest

import services

from .builders import iso


def test_ensure_city_block_creates_then_reuses(empty_trip):
    block, created = empty_trip.ensure_city_block("lahore")
    again, created_again = empty_trip.ensure_city_block("lahore")
    assert created is True and created_again is False and again is block
    assert (block["start"], block["end"], block["kind"], block["source"]) == (iso(0), iso(3), "plan", "search")


def test_ensure_city_block_ignores_other_dates_and_transit(empty_trip):
    first, _ = empty_trip.ensure_city_block("lahore", iso(0), iso(1))
    later, created = empty_trip.ensure_city_block("lahore", iso(10), iso(12))
    assert created and later is not first
    empty_trip.blocks.append({"id": "t", "kind": "transit", "city": "swat", "start": iso(20), "end": iso(20)})
    _, created = empty_trip.ensure_city_block("swat", iso(20), iso(20))
    assert created


def test_blocks_stay_sorted_by_date(empty_trip):
    empty_trip.ensure_city_block("swat", iso(10), iso(11))
    empty_trip.ensure_city_block("lahore", iso(2), iso(3))
    starts = [b["start"] for b in empty_trip.blocks]
    assert starts == sorted(starts)


def test_add_stay_adds_check_in_and_out(empty_trip):
    block, error = empty_trip.add_stay("lhr-avari")
    assert error is None
    assert block["kind"] == "stay"
    assert block["stay"] == {"id": "lhr-avari", "name": "Avari Lahore", "nights": 3, "status": "Saved"}
    assert [(e["kind"], e["date"], e["time"]) for e in block["events"]] == [
        ("checkin", iso(0), "14:00"), ("checkout", iso(3), "12:00")]


def test_add_stay_again_replaces_the_stay_and_its_events(empty_trip):
    empty_trip.add_stay("lhr-avari")
    block, _ = empty_trip.add_stay("lhr-pc", prebook=True)
    assert block["stay"]["status"] == "Pre-booked"
    assert [e["text"] for e in block["events"]] == ["Check-in at Pearl Continental Lahore",
                                                    "Check-out from Pearl Continental Lahore"]


@pytest.mark.parametrize("method, item_id, error", [
    ("add_stay", "nope", "Unknown stay"),
    ("add_dining", "nope", "Unknown restaurant"),
    ("add_sight", "nope", "Unknown sightseeing spot"),
])
def test_unknown_items_are_rejected(empty_trip, method, item_id, error):
    assert getattr(empty_trip, method)(item_id) == (None, error)
    assert empty_trip.blocks == []


@pytest.mark.parametrize("method, item_id, name, field", [
    ("add_dining", "lhr-butt", "Butt Karahi", "dining"),
    ("add_sight", "lhr-fort", "Lahore Fort", "sights"),
])
def test_dining_and_sights_are_added_once(empty_trip, method, item_id, name, field):
    block, error = getattr(empty_trip, method)(item_id)
    assert error is None and block[field] == [name]
    assert getattr(empty_trip, method)(item_id) == (None, f"{name} is already planned")


def test_add_fare_adds_outbound_and_return(empty_trip):
    empty_trip.to_city = "lahore"
    option = services.estimate_fares("karachi", "lahore", 2, 1)[0]
    out, back = empty_trip.add_fare(option)
    assert (out["start"], back["start"]) == (iso(0), iso(3))
    assert out["leg"] == "Khi - Lhr" and back["leg"] == "Lhr - Khi"
    assert out["kind"] == back["kind"] == "transit" and out["source"] == "fare"
    assert f"PKR {option['total']:,}" in out["notes"]


def test_add_day_item_goes_into_the_block_covering_that_day_in_time_order(empty_trip):
    block, _ = empty_trip.ensure_city_block("lahore")
    empty_trip.add_day_item(iso(1), "Dinner", time="20:00")
    same = empty_trip.add_day_item(iso(1), "Museum", time="10:00")
    empty_trip.add_day_item(iso(1), "Walk")
    assert same is block
    assert [e["text"] for e in block["events"]] == ["Museum", "Dinner", "Walk"]


def test_add_day_item_prefers_a_city_block_over_transit(empty_trip):
    empty_trip.to_city = "lahore"
    empty_trip.add_fare(services.estimate_fares("karachi", "lahore", 2, 1)[0])
    city, _ = empty_trip.ensure_city_block("lahore")
    assert empty_trip.add_day_item(iso(0), "Lunch") is city


def test_add_day_item_with_no_block_makes_a_one_day_block(empty_trip):
    empty_trip.to_city = "swat"
    block = empty_trip.add_day_item(iso(30), "Hike")
    assert (block["city"], block["start"], block["end"], block["source"]) == ("swat", iso(30), iso(30), "day")


def test_add_day_item_without_destination_defaults_to_islamabad(empty_trip):
    assert empty_trip.add_day_item(iso(30), "Hike")["city"] == "islamabad"


def test_remove_event(empty_trip):
    block = empty_trip.add_day_item(iso(1), "Walk")
    event_id = block["events"][0]["id"]
    assert empty_trip.remove_event(block["id"], event_id) == "removed"
    assert block["events"] == []
    assert empty_trip.remove_event("no-block", "e") == "removed"
    assert empty_trip.remove_event(block["id"], "no-event") == "removed"


def test_set_notes_keeps_500_characters(empty_trip):
    block, _ = empty_trip.ensure_city_block("lahore")
    empty_trip.set_notes(block["id"], "x" * 600)
    assert len(block["notes"]) == 500
    empty_trip.set_notes("missing", "ignored")          # unknown block is a no-op


def test_remove_block_clears_a_leg_filter_that_no_longer_exists(trip):
    trip.active_leg = "Pesh"
    trip.remove_block("b-pew")
    assert trip.find_block("b-pew") is None
    assert trip.active_leg == ""


def test_remove_block_keeps_a_leg_filter_that_still_exists(trip):
    trip.active_leg = "ISB"
    trip.remove_block("b-pew")
    assert trip.active_leg == "ISB"


def test_seed_itinerary_has_fixed_dates(trip):
    assert trip.itinerary_range() == ("2026-08-27", "2026-09-18")
    assert [l["label"] for l in trip.legs()] == ["ISB", "Lhr", "Pesh", "Khi - ISB", "Pesh - Khi"]
