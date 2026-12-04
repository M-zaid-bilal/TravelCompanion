"""Multi-destination trip plan (INTERACTIONS 12.x, 4.2a, 5.11) through /api/plan and the pages."""

import datetime as dt

import pytest

from ._util import TODAY

START = TODAY + dt.timedelta(days=10)


def iso(offset):
    return (START + dt.timedelta(days=offset)).isoformat()


@pytest.fixture
def two_stops(api, empty_state):
    """Karachi -> Islamabad (3n) -> Gilgit (2n) -> Karachi."""
    api.post("/api/trip", from_city="karachi", to_city="islamabad", start_date=iso(0), end_date=iso(3))
    code, body = api.post("/api/plan", action="add", city="gilgit", nights=2)
    assert body["ok"], body
    return empty_state


def test_add_a_stop(api, empty_state):
    api.post("/api/trip", from_city="karachi", to_city="islamabad", start_date=iso(0), end_date=iso(3))
    code, body = api.post("/api/plan", action="add", city="gilgit", nights=2)
    assert body["ok"] and [p["city"] for p in body["plan"]] == ["islamabad", "gilgit"]


def test_stop_dates_follow_each_other_and_extend_the_trip(api, two_stops):
    plan = two_stops.plan()
    assert plan[1]["start"] == plan[0]["end"] == iso(3)
    assert two_stops.end_date == iso(5)


def test_summary_shows_the_whole_route(api, two_stops):
    code, body = api.post("/api/plan", action="nights", index=1, nights=2)
    assert "Karachi → Islamabad → Gilgit → Karachi" in body["summary"]


def test_adding_a_stop_needs_a_first_destination(api, empty_state):
    code, body = api.post("/api/plan", action="add", city="gilgit")
    assert code == 400 and "first destination" in body["error"]


@pytest.mark.parametrize("city, fragment", [("karachi", "where you start"), ("gilgit", "already on your trip plan"),
                                            ("atlantis", "Pick a city")])
def test_invalid_stop_is_rejected(api, two_stops, city, fragment):
    code, body = api.post("/api/plan", action="add", city=city)
    assert code == 400 and fragment in body["error"]


def test_plan_is_limited_to_four_destinations(api, two_stops):
    assert api.post("/api/plan", action="add", city="lahore")[1]["ok"]
    assert api.post("/api/plan", action="add", city="swat")[1]["ok"]
    code, body = api.post("/api/plan", action="add", city="naran")
    assert code == 400 and "up to 4" in body["error"]


def test_itinerary_gets_a_block_per_stop_and_a_travel_block_per_leg(api, two_stops):
    html = api.page("/itinerary")
    for leg in ("ISB", "Glt", "Khi - ISB", "ISB - Glt", "Glt - Khi"):
        assert f'data-leg="{leg}"' in html, leg


def test_search_switcher_shows_the_chosen_stop(api, two_stops):
    html = api.page("/results?stop=1&tab=fares")
    assert 'class="plan-stop on"' in html and "stop 2 of 2" in html
    assert two_stops.active_stop == 1


def test_last_stop_shows_the_leg_in_and_the_trip_home_one_way(api, two_stops):
    html = api.page("/results?stop=1&tab=fares")
    assert "Islamabad → Gilgit" in html and "trip home" in html and "total one-way" in html


def test_add_a_fare_for_one_leg(api, two_stops):
    code, body = api.post("/api/itinerary/add", type="fare", id="fl-0", leg="islamabad>gilgit")
    assert body["ok"], body
    assert "PIA (Flight) ISB → GIL" in api.page("/itinerary")


@pytest.mark.parametrize("leg", ["islamabad>lahore", "atlantis>gilgit"])
def test_fare_for_a_leg_not_on_the_plan_is_rejected(api, two_stops, leg):
    assert api.post("/api/itinerary/add", type="fare", id="fl-0", leg=leg)[0] == 400


def test_stay_is_saved_into_the_right_stop(api, two_stops):
    api.post("/api/itinerary/add", type="stay", id="isb-serena")
    block = next(b for b in two_stops.blocks if b["stay"])
    assert block["city"] == "islamabad" and (block["start"], block["end"]) == (iso(0), iso(3))


def test_change_nights_moves_later_stops(api, two_stops):
    code, body = api.post("/api/plan", action="nights", index=0, nights=4)
    assert body["ok"] and body["plan"][1]["start"] == iso(4) and body["end_date"] == iso(6)


@pytest.mark.parametrize("nights", [0, 15])
def test_nights_outside_1_to_14_are_rejected(api, two_stops, nights):
    assert api.post("/api/plan", action="nights", index=0, nights=nights)[0] == 400


def test_check_in_dates_move_with_the_stop(api, two_stops):
    api.post("/api/itinerary/add", type="stay", id="isb-serena")
    api.post("/api/plan", action="move", index=1, delta=-1)          # Gilgit first now
    block = next(b for b in two_stops.blocks if b["stay"])
    checkin = next(e for e in block["events"] if e["kind"] == "checkin")
    assert checkin["date"] == iso(2) and block["stay"]["nights"] == 3


def test_reorder_stops(api, two_stops):
    code, body = api.post("/api/plan", action="move", index=1, delta=-1)
    assert body["ok"] and body["plan"][0]["city"] == "gilgit"
    assert api.post("/api/plan", action="move", index=0, delta=-1)[0] == 400


def test_change_the_start_city(api, two_stops):
    code, body = api.post("/api/plan", action="from", city="lahore")
    assert body["ok"] and body["plan"][0]["from"] == "lahore"
    assert "Lahore → Islamabad → Gilgit → Lahore" in body["summary"]


def test_travel_legs_follow_the_new_start_city(api, two_stops):
    api.post("/api/plan", action="from", city="lahore")
    html = api.page("/itinerary")
    assert 'data-leg="Lhr - ISB"' in html and 'data-leg="Khi - ' not in html


def test_start_city_cannot_be_one_of_the_destinations(api, two_stops):
    code, body = api.post("/api/plan", action="from", city="gilgit")
    assert code == 400 and two_stops.from_city == "karachi"


def test_new_return_date_lengthens_the_last_stop(api, two_stops):
    code, body = api.post("/api/trip", end_date=iso(8))
    assert body["ok"] and two_stops.plan()[-1]["nights"] == 5


def test_return_date_must_leave_a_night_in_the_last_stop(api, two_stops):
    code, body = api.post("/api/trip", end_date=iso(3))
    assert code == 400 and "at least one night" in body["error"]
    assert two_stops.end_date == iso(5)


def test_to_cannot_duplicate_a_later_stop(api, two_stops):
    code, body = api.post("/api/trip", to_city="gilgit")
    assert code == 400 and "later stop" in body["error"] and two_stops.to_city == "islamabad"


def test_from_cannot_be_a_stop_via_the_trip_form(api, two_stops):
    code, body = api.post("/api/trip", from_city="gilgit")
    assert code == 400 and two_stops.from_city == "karachi"


def test_remove_a_stop_back_to_one_destination(api, two_stops):
    code, body = api.post("/api/plan", action="remove", index=1)
    assert body["ok"] and len(body["plan"]) == 1 and "Gilgit removed" in body["message"]
    assert "total two-way" in api.page("/results?tab=fares")


def test_last_destination_cannot_be_removed(api, two_stops):
    api.post("/api/plan", action="remove", index=1)
    assert api.post("/api/plan", action="remove", index=0)[0] == 400


def test_saved_stay_survives_removing_its_stop(api, two_stops):
    api.post("/api/itinerary/add", type="stay", id="isb-serena")
    api.post("/api/plan", action="remove", index=0)
    block = next(b for b in two_stops.blocks if b["stay"])
    assert block["stay"]["name"] == "Serena Hotel Islamabad" and block["source"] == "search"


def test_removed_empty_stop_loses_its_block(api, two_stops):
    api.post("/api/plan", action="remove", index=1)
    assert not any(b["city"] == "gilgit" for b in two_stops.blocks)


def test_unknown_plan_action_is_rejected(api, two_stops):
    assert api.post("/api/plan", action="teleport")[0] == 400
