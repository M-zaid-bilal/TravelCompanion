"""Itinerary building and editing (INTERACTIONS 3.5, 4.4, 4.7-4.10, 5.x) without owner bookings."""

import pytest

from ._util import day


# ---------------------------------------------------------------------------
# + quick-add / ✓ un-tick on Trending cards
# ---------------------------------------------------------------------------
def test_quick_add_creates_a_block_for_the_trip_dates_with_the_landmark(api, empty_state):
    code, body = api.post("/api/itinerary/quick-add", id="swat")
    assert body["ok"] and body["count"] == 1
    block = empty_state.trending_block("swat")
    assert (block["start"], block["end"]) == (empty_state.start_date, empty_state.end_date)
    assert block["sights"] == ["Swat Valley"]                           # the card's landmark is added
    assert "swat" in empty_state.quick_added_ids()


def test_quick_add_twice_is_refused(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    code, body = api.post("/api/itinerary/quick-add", id="swat")
    assert code == 400 and body["already"] and body["count"] == 1


def test_quick_add_unknown_destination_is_refused(api, empty_state):
    code, body = api.post("/api/itinerary/quick-add", id="atlantis")
    assert code == 400 and empty_state.item_count() == 0


def test_untick_always_asks_first_even_with_nothing_else_planned(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    code, body = api.post("/api/itinerary/quick-remove", id="swat")
    assert code == 200 and body["needs_confirm"] is True
    preview = body["preview"]
    assert preview["cancel"] == [] and preview["remove"] == []
    assert preview["title"] == "Swat" and preview["plan_stop"] is False
    assert preview["block_id"] == empty_state.trending_block("swat")["id"]
    assert "–" in preview["dates"]
    assert body["edit_url"] == "/itinerary#block-" + preview["block_id"]
    # asking changes nothing
    assert body["count"] == 1 and "swat" in empty_state.quick_added_ids()


def test_confirming_the_untick_removes_the_destination(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    code, body = api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    assert body["ok"] and body["count"] == 0 and body["requests"] == 0
    assert "Swat removed from your itinerary." in body["message"]
    assert empty_state.trending_block("swat") is None


def test_untick_twice_is_refused(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    code, body = api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    assert code == 400 and "not in your itinerary" in body["error"]


def test_untick_unknown_destination_is_refused(api, empty_state):
    code, body = api.post("/api/itinerary/quick-remove", id="atlantis")
    assert code == 400


def test_card_can_be_ticked_again_after_untick(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    code, body = api.post("/api/itinerary/quick-add", id="swat")
    assert body["ok"] and "swat" in empty_state.quick_added_ids()


def test_untick_with_added_plans_lists_them_and_confirm_removes_them_too(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    api.post("/api/itinerary/add", type="sight", id="swt-kalam")
    count = empty_state.item_count()
    code, body = api.post("/api/itinerary/quick-remove", id="swat")
    assert body["needs_confirm"] and body["count"] == count
    assert body["preview"]["cancel"] == []
    assert any(line.startswith("Sightseeing:") for line in body["preview"]["remove"])
    code, body = api.post("/api/itinerary/quick-remove", id="swat", confirm=True)
    assert body["ok"] and body["count"] == count - 1 and empty_state.trending_block("swat") is None


def test_untick_preview_lists_dining_events_and_own_notes(api, empty_state):
    api.post("/api/itinerary/quick-add", id="islamabad")
    block = empty_state.trending_block("islamabad")
    api.post("/api/itinerary/add", type="dining", id=next(iter(_dining_ids("islamabad"))))
    api.post("/api/itinerary/day-item", date=block["start"], text="Museum visit", kind="activity", time="10:00")
    api.post("/api/itinerary/notes", block_id=block["id"], notes="Bring jackets")
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    remove = body["preview"]["remove"]
    assert any(x.startswith("Dining:") for x in remove)
    assert any("Museum visit" in x for x in remove)
    assert "Your notes" in remove


def test_untick_keeps_a_trip_plan_stop_block_but_empties_it(api, empty_state):
    api.post("/api/trip", to_city="islamabad")
    api.post("/api/plan", action="add", city="gilgit", nights=2)
    api.post("/api/itinerary/quick-add", id="islamabad")
    block = empty_state.trending_block("islamabad")
    assert block["source"] == "plan"
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad")
    assert body["preview"]["plan_stop"] is True
    code, body = api.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    assert body["ok"] and "still a stop on your trip plan" in body["message"]
    kept = empty_state.find_block(block["id"])
    assert kept is not None and kept["sights"] == [] and "islamabad" not in empty_state.quick_added_ids()


@pytest.mark.parametrize("view", ["/mega", "/minimal"])
def test_home_views_render_quick_add_buttons_and_the_ticked_state(api, empty_state, view):
    html = api.page(view)
    assert 'data-quick-add="swat"' in html and 'class="quick-add added"' not in html
    api.post("/api/itinerary/quick-add", id="swat")
    html = api.page(view)
    assert 'class="quick-add added" data-quick-add="swat"' in html


# ---------------------------------------------------------------------------
# Adding from Search results
# ---------------------------------------------------------------------------
def _dining_ids(city):
    from mock_data import all_dining
    return [k for k, v in all_dining().items() if v["city"] == city and k != "khi-alis"]


def test_add_sightseeing_from_results(api, empty_state):
    code, body = api.post("/api/itinerary/add", type="sight", id="isb-faisal")
    assert body["ok"] and "Faisal Mosque" in body["message"]
    assert "Faisal Mosque" in next(b for b in empty_state.blocks if b["city"] == "islamabad")["sights"]
    code, body = api.post("/api/itinerary/add", type="sight", id="isb-faisal")
    assert code == 400 and "already planned" in body["error"]


def test_add_dining_from_results(api, empty_state):
    dining_id = _dining_ids("lahore")[0]
    code, body = api.post("/api/itinerary/add", type="dining", id=dining_id)
    assert body["ok"]
    code, body = api.post("/api/itinerary/add", type="dining", id=dining_id)
    assert code == 400


def test_save_stay_adds_check_in_and_check_out(api, empty_state):
    api.post("/api/trip", to_city="islamabad")
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena")
    assert body["ok"] and body["message"] == "Serena Hotel Islamabad saved to itinerary"
    block = next(b for b in empty_state.blocks if b["stay"])
    assert block["stay"]["status"] == "Saved" and block["kind"] == "stay"
    kinds = sorted(e["kind"] for e in block["events"])
    assert kinds == ["checkin", "checkout"]


def test_prebook_non_partner_stay_is_marked_pre_booked(api, empty_state):
    api.post("/api/trip", to_city="islamabad")
    code, body = api.post("/api/itinerary/add", type="stay", id="isb-serena", prebook=True)
    assert body["ok"] and "pay at hotel" in body["message"]
    assert next(b for b in empty_state.blocks if b["stay"])["stay"]["status"] == "Pre-booked"


@pytest.mark.parametrize("data", [{"type": "stay", "id": "nope"}, {"type": "dining", "id": "nope"},
                                  {"type": "sight", "id": "nope"}, {"type": "rocket", "id": "x"},
                                  {"type": "fare", "id": "nope"}])
def test_adding_unknown_items_is_refused(api, empty_state, data):
    api.post("/api/trip", to_city="lahore")
    code, body = api.post("/api/itinerary/add", **data)
    assert code == 400 and empty_state.item_count() == 0


def test_fare_add_creates_outbound_and_return_blocks(api, empty_state):
    api.post("/api/trip", from_city="karachi", to_city="lahore")
    code, body = api.post("/api/itinerary/add", type="fare", id="fl-0")
    assert body["ok"] and "outbound + return" in body["message"]
    transit = [b for b in empty_state.blocks if b["kind"] == "transit"]
    assert [(b["start"], b["leg"]) for b in transit] == [(empty_state.start_date, "Khi - Lhr"),
                                                         (empty_state.end_date, "Lhr - Khi")]


# ---------------------------------------------------------------------------
# Itinerary page controls
# ---------------------------------------------------------------------------
def test_add_item_from_calendar_day_on_an_empty_date_creates_a_one_day_block(api, empty_state):
    code, body = api.post("/api/itinerary/day-item", date=day(30), text="Lunch", kind="meal", city="lahore")
    assert body["ok"]
    block = empty_state.find_block(body["block_id"])
    assert (block["start"], block["end"], block["city"]) == (day(30), day(30), "lahore")
    assert block["events"][0]["text"] == "Lunch" and empty_state.selected_date == day(30)


def test_add_item_from_calendar_day_goes_into_the_covering_block(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    code, body = api.post("/api/itinerary/day-item", date=block["start"], text="Boating", time="09:00")
    assert body["block_id"] == block["id"] and block["events"][-1]["text"] == "Boating"


def test_empty_calendar_day_item_is_refused(api, empty_state):
    code, body = api.post("/api/itinerary/day-item", date=day(1), text="   ")
    assert code == 400


def test_sample_calendar_day_item(api, state):
    """check_app: 'Add item from calendar day' on the sample itinerary (a date inside the Islamabad block)."""
    code, body = api.post("/api/itinerary/day-item", date="2026-08-28", text="Lunch", kind="meal")
    assert body["ok"] and body["block_id"] == "b-isb"


def test_remove_a_plain_event_removes_it(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    api.post("/api/itinerary/day-item", date=block["start"], text="Hike")
    event = block["events"][0]
    code, body = api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert body["outcome"] == "removed" and block["events"] == []


def test_sightseeing_chip_add_and_remove(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    api.post("/api/itinerary/sight", block_id=block["id"], name="Mingora Bazaar")
    assert "Mingora Bazaar" in block["sights"]
    api.post("/api/itinerary/sight", block_id=block["id"], name="Mingora Bazaar", action="remove")
    assert "Mingora Bazaar" not in block["sights"]
    code, body = api.post("/api/itinerary/sight", block_id=block["id"], name=" ")
    assert code == 400


def test_dining_chip_remove(api, empty_state):
    api.post("/api/itinerary/add", type="sight", id="isb-faisal")
    block = empty_state.blocks[0]
    block["dining"].append("Monal Restaurant")
    api.post("/api/itinerary/dining/remove", block_id=block["id"], name="Monal Restaurant")
    assert block["dining"] == []


def test_notes_are_saved_and_capped(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    code, body = api.post("/api/itinerary/notes", block_id=block["id"], notes="x" * 600)
    assert body["message"] == "Notes saved" and len(block["notes"]) == 500


def test_offline_cache_badge_toggles(api, state):
    code, body = api.post("/api/itinerary/offline-cache", block_id="b-pew")
    assert body["cached"] is True and state.find_block("b-pew")["offline"] is True
    code, body = api.post("/api/itinerary/offline-cache", block_id="b-pew")
    assert body["cached"] is False


def test_select_date_returns_the_covering_block(api, state):
    code, body = api.post("/api/itinerary/select-date", date="2026-08-28")
    assert body["block_id"] == "b-isb" and state.selected_date == "2026-08-28"
    code, body = api.post("/api/itinerary/select-date", date="2030-01-01")
    assert body["block_id"] is None
    code, body = api.post("/api/itinerary/select-date", date="28/08/2026")
    assert code == 400


def test_location_pill_toggles_active_leg(api, state):
    code, body = api.post("/api/itinerary/leg", leg="ISB")
    assert body["active_leg"] == "ISB"
    code, body = api.post("/api/itinerary/leg", leg="ISB")
    assert body["active_leg"] == ""


# ---------------------------------------------------------------------------
# Trash icon (no owner bookings)
# ---------------------------------------------------------------------------
def test_trash_always_previews_first(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"])
    assert body["needs_confirm"] and body["preview"]["block_id"] == block["id"]
    assert empty_state.find_block(block["id"]) is not None


def test_trash_confirm_removes_the_block_and_unticks_its_card(api, empty_state):
    api.post("/api/itinerary/quick-add", id="swat")
    block = empty_state.trending_block("swat")
    code, body = api.post("/api/itinerary/block/remove", block_id=block["id"], confirm=True)
    assert body["ok"] and body["requests"] == 0 and body["count"] == 0
    assert "swat" not in empty_state.quick_added_ids()


def test_trash_on_a_missing_block_is_refused(api, empty_state):
    code, body = api.post("/api/itinerary/block/remove", block_id="b-gone", confirm=True)
    assert code == 400


def test_trash_removes_a_seed_block(api, state):
    code, body = api.post("/api/itinerary/block/remove", block_id="b-lhr")
    assert "Stay: Serena Hotel (LHR) (Booked)" in body["preview"]["remove"]
    api.post("/api/itinerary/block/remove", block_id="b-lhr", confirm=True)
    assert state.find_block("b-lhr") is None and state.item_count() == 4
