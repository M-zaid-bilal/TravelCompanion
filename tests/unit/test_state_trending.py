"""TripState Trending tick / untick (quick_add, quick_remove, removal_preview) and the trash icon."""

import pytest

AUTO_NOTE = "Added from Trending (Faisal Masjid)."


@pytest.fixture
def ticked(empty_trip):
    block, error = empty_trip.quick_add("islamabad")
    assert error is None
    return empty_trip, block


@pytest.fixture
def plan_stop(empty_trip):
    """Islamabad is a trip-plan stop (Karachi -> Lahore -> Islamabad)."""
    empty_trip.to_city = "lahore"
    empty_trip.plan_add_stop("islamabad", 2)
    return empty_trip, next(b for b in empty_trip.blocks if b.get("source") == "plan" and b["city"] == "islamabad")


# ---------------------------------------------------------------------------
# quick_add (+)
# ---------------------------------------------------------------------------
def test_quick_add_tags_the_block_and_records_what_it_added(ticked):
    trip, block = ticked
    assert block["trending"] == ["islamabad"]
    assert block["quick_add"] == {"islamabad": {"created": True, "added_sight": True, "note": AUTO_NOTE}}
    assert block["sights"] == ["Faisal Masjid"]
    assert block["notes"] == AUTO_NOTE
    assert block["source"] == "search"
    assert trip.quick_added_ids() == {"islamabad"}
    assert trip.trending_block("islamabad") is block


def test_quick_add_on_a_plan_stop_leaves_its_source_alone(plan_stop):
    trip, block = plan_stop
    added, _ = trip.quick_add("islamabad")
    assert added is block
    assert block["source"] == "plan"
    assert block["quick_add"]["islamabad"]["created"] is False


def test_quick_add_keeps_existing_notes_and_landmark(empty_trip):
    block, _ = empty_trip.ensure_city_block("islamabad")
    block["notes"], block["sights"] = "My own note", ["Faisal Masjid"]
    empty_trip.quick_add("islamabad")
    assert block["notes"] == "My own note"
    assert block["sights"] == ["Faisal Masjid"]
    assert block["quick_add"]["islamabad"] == {"created": False, "added_sight": False, "note": None}


@pytest.mark.parametrize("card, error", [("atlantis", "Unknown destination"),
                                         ("islamabad", "Islamabad is already in your itinerary")])
def test_quick_add_errors(ticked, card, error):
    trip, _ = ticked
    assert trip.quick_add(card) == (None, error)


def test_trending_block_is_none_when_not_ticked(empty_trip):
    assert empty_trip.trending_block("lahore") is None
    assert empty_trip.quick_added_ids() == set()


# ---------------------------------------------------------------------------
# quick_remove (untick)
# ---------------------------------------------------------------------------
def test_untick_always_previews_first_even_with_only_the_plus(ticked):
    trip, block = ticked
    result, error = trip.quick_remove("islamabad")
    assert error is None and result["done"] is False
    preview = result["preview"]
    assert preview["cancel"] == [] and preview["remove"] == []    # landmark + auto note are not listed
    assert preview["needs_confirm"] is False
    assert trip.find_block(block["id"]) is block and block["trending"] == ["islamabad"]


def test_confirmed_untick_removes_the_block(ticked):
    trip, block = ticked
    result, _ = trip.quick_remove("islamabad", confirm=True)
    assert result["done"] is True and result["requests"] == [] and result["kept"] is False
    assert trip.find_block(block["id"]) is None
    assert trip.quick_added_ids() == set()


def test_untick_a_plan_stop_keeps_its_empty_block(plan_stop):
    trip, block = plan_stop
    trip.quick_add("islamabad")
    trip.add_dining("isb-kabul")
    result, _ = trip.quick_remove("islamabad", confirm=True)
    assert result["kept"] is True
    assert trip.find_block(block["id"]) is block
    assert (block["sights"], block["dining"], block["notes"], block["source"]) == ([], [], "", "plan")
    assert "trending" not in block and "quick_add" not in block


@pytest.mark.parametrize("card, error", [("atlantis", "Unknown destination"),
                                         ("lahore", "Lahore is not in your itinerary")])
def test_quick_remove_errors(ticked, card, error):
    trip, _ = ticked
    assert trip.quick_remove(card) == (None, error)


# ---------------------------------------------------------------------------
# removal_preview
# ---------------------------------------------------------------------------
def test_preview_lists_what_the_traveller_added_after_the_plus(ticked):
    trip, block = ticked
    trip.add_sight("isb-monument")
    trip.add_dining("isb-kabul")
    trip.add_day_item(block["start"], "Lunch", time="13:00")
    trip.set_notes(block["id"], "Bring jackets")
    preview = trip.removal_preview(block, "islamabad")
    assert preview["cancel"] == []
    assert preview["remove"][1:] == ["Sightseeing: Pakistan Monument", "Dining: Kabul Restaurant", "Your notes"]
    assert preview["remove"][0].endswith("13:00: Lunch")
    assert preview["needs_confirm"] is True


def test_preview_lists_a_landmark_that_was_there_before_the_plus(empty_trip):
    block, _ = empty_trip.ensure_city_block("islamabad")
    block["sights"].append("Faisal Masjid")
    empty_trip.quick_add("islamabad")
    assert empty_trip.removal_preview(block, "islamabad")["remove"] == ["Sightseeing: Faisal Masjid"]


def test_preview_puts_a_saved_stay_under_remove(ticked):
    trip, block = ticked
    trip.add_stay("isb-serena")
    assert trip.removal_preview(block, "islamabad")["remove"] == ["Stay: Serena Hotel Islamabad (Saved)"]


def test_preview_puts_a_live_hotel_booking_under_cancel(hotel_trip):
    trip, block, booking = hotel_trip
    preview = trip.removal_preview(block, "islamabad")
    assert len(preview["cancel"]) == 1
    assert preview["cancel"][0].startswith(f"Margalla View Hotel: stay in Rm {booking['room']}, ")
    assert preview["cancel"][0].endswith("(waiting for their answer)")
    assert preview["remove"] == []                       # check-in / check-out belong to the stay


def test_preview_does_not_list_alis_kitchen_twice_for_a_booked_table(table_trip):
    trip, block, _, _ = table_trip
    assert block["dining"] == ["Ali's Kitchen"]
    preview = trip.removal_preview(block, "karachi")
    assert len(preview["cancel"]) == 1 and preview["cancel"][0].startswith("Ali's Kitchen: table for 2 on ")
    assert preview["remove"] == []


def test_preview_marks_plan_stops(plan_stop):
    trip, block = plan_stop
    assert trip.removal_preview(block)["plan_stop"] is True


# ---------------------------------------------------------------------------
# delete_block (trash icon)
# ---------------------------------------------------------------------------
def test_delete_block_previews_then_removes_even_a_plan_stop(plan_stop):
    trip, block = plan_stop
    trip.quick_add("islamabad")
    result, _ = trip.delete_block(block["id"])
    assert result["done"] is False and trip.find_block(block["id"]) is block
    result, _ = trip.delete_block(block["id"], confirm=True)
    assert result["done"] is True and result["kept"] is False
    assert trip.find_block(block["id"]) is None
    assert "islamabad" not in trip.quick_added_ids()


def test_delete_unknown_block(empty_trip):
    assert empty_trip.delete_block("b-gone") == (None, "That block is no longer in your itinerary. Refresh the page.")
