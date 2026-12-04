"""
Regression tests: one test per bug that was found and fixed, so it can't come back.
Each docstring says what went wrong.
"""

import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def must_match(pattern, text):
    """re.search that fails the test with a clear message instead of returning None."""
    match = re.search(pattern, text)
    assert match, f"pattern not found: {pattern}"
    return match


def test_untick_never_removes_without_asking(api, empty_state):
    """Untick used to remove a destination at once when only the + was in it."""
    api.post("/api/itinerary/quick-add", id="swat")
    _, body = api.post("/api/itinerary/quick-remove", id="swat")
    assert body["needs_confirm"] is True
    assert "swat" in empty_state.quick_added_ids()
    assert empty_state.trending_block("swat") is not None


def test_ticking_a_trip_plan_stop_does_not_duplicate_it(api, empty_state):
    """quick_add overwrote block["source"] ("plan" -> "trending:..."), so the next
    trip-plan sync no longer found the stop's block and created a second one."""
    api.post("/api/trip", from_city="karachi", to_city="islamabad")
    _, body = api.post("/api/plan", action="add", city="gilgit", nights=2)
    assert body["ok"], body
    api.post("/api/itinerary/quick-add", id="gilgit")
    api.post("/api/plan", action="nights", index=0, nights=3)       # triggers sync_plan_blocks
    gilgit = [b for b in empty_state.blocks if b["city"] == "gilgit" and b["kind"] != "transit"]
    assert len(gilgit) == 1
    assert gilgit[0]["source"] == "plan" and "gilgit" in gilgit[0]["trending"]


@pytest.mark.usefixtures("table_booking")
def test_booked_restaurant_is_not_listed_twice_in_the_remove_sheet(api):
    """Ali's Kitchen appeared both under 'owner must approve' and as 'Dining: Ali's Kitchen'."""
    _, body = api.post("/api/itinerary/quick-remove", id="karachi")
    preview = body["preview"]
    assert any(line.startswith("Ali's Kitchen:") for line in preview["cancel"])
    assert not any("Ali's Kitchen" in line for line in preview["remove"])


def test_plain_accept_decline_cannot_touch_a_cancellation_request(api, cancel_requested_booking, table_booking):
    """Owners' normal Accept / Confirm / Decline buttons must not override a pending cancellation."""
    _, hotel = cancel_requested_booking
    code, _ = api.post("/api/hotel/bookings/decide", id=hotel["id"], accept=True)
    assert code == 400 and hotel["status"] == "Cancel requested"

    _, _, table = table_booking
    api.post("/api/itinerary/quick-remove", id="karachi", confirm=True)
    for status in ("Confirmed", "Declined", "Pending"):
        code, _ = api.post("/api/restaurant/bookings/status", id=table["id"], status=status)
        assert code == 400
    assert table["status"] == "Cancel requested"


@pytest.mark.usefixtures("cancel_requested_booking")
def test_custom_fee_box_accepts_normal_amounts(api):
    """The fee input had min=1 step=100, so browsers only accepted 1, 101, 201... and
    silently refused PKR 2,500."""
    html = api.page("/hotel")
    fee_input = must_match(r'<input[^>]*name="fee"[^>]*>', html).group(0)
    step = re.search(r'step="([^"]+)"', fee_input)            # optional: no step means any whole number
    minimum = int(must_match(r'min="(\d+)"', fee_input).group(1))
    if step and step.group(1) != "any":
        assert (2500 - minimum) % int(step.group(1)) == 0


@pytest.mark.usefixtures("cancel_requested_booking")
def test_charge_and_pay_radios_use_the_inline_check_style(api):
    """Radio options rendered stacked and centred because .sheet label is a column;
    they need class="check" like other inline choices."""
    for html in (api.page("/hotel"), api.page("/itinerary")):
        labels = re.findall(r'<label[^>]*>\s*<input type="radio"', html)
        assert labels, "expected radio options on the page"
        for label in labels:
            assert 'class="check"' in label


def test_trash_icon_uses_the_in_app_sheet_not_a_browser_confirm():
    """The trash icon used window.confirm(), which skipped cancellation requests and
    blocks automation; it now opens the Remove / Keep sheet."""
    js = (ROOT / "static/js/app.js").read_text()
    assert 'confirm("Delete this whole block' not in js
    assert "/api/itinerary/block/remove" in js


def test_removing_an_unknown_event_does_not_crash(trip):
    """remove_event dereferenced a missing event (found by the type checker)."""
    block_id = trip.blocks[0]["id"]
    assert trip.remove_event(block_id, "no-such-event") == "removed"
    assert trip.remove_event("no-such-block", "no-such-event") == "removed"


def test_payments_card_loses_the_red_border_once_paid(api, cancel_requested_booking, empty_state):
    """The Payments card stayed red ("something due") after everything was paid."""
    _, booking = cancel_requested_booking
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="custom", fee=1000)
    assert 'class="payments"' in api.page("/itinerary")
    api.post("/api/payments/pay", id=empty_state.payments[0]["id"], method="card")
    assert 'class="payments all-paid"' in api.page("/itinerary")


@pytest.mark.usefixtures("empty_state")
def test_plan_endpoint_handles_a_missing_message(api):
    """api_plan concatenated message (possibly None) with a string (found by the type checker).
    An invalid stop must give a clean 400, never a 500."""
    code, body = api.post("/api/plan", action="add", city="not-a-city")
    assert code == 400 and body["error"]


@pytest.mark.parametrize("field", ["adults", "children_under_10"])
@pytest.mark.parametrize("value", ["two", "", None, "1.5x"])
def test_non_number_party_size_is_a_validation_error_not_a_crash(api, field, value):
    """int() on adults / children was unguarded, so /api/trip returned a 500."""
    code, body = api.post("/api/trip", **{field: value})
    assert code == 400 and field in body["errors"]


@pytest.mark.usefixtures("state")
def test_infinite_hotel_rate_is_rejected_not_a_crash(api):
    """clean_rate let OverflowError through for inf / 1e400, so /api/hotel/rates returned a 500."""
    import datetime as dt
    rates = {"standard": float("inf"), "deluxe": 18000, "suite": 26000}
    code, body = api.post("/api/hotel/rates", date=dt.date.today().isoformat(), rates=rates)
    assert code == 400 and "rate must be between" in body["error"]


@pytest.mark.usefixtures("state")
def test_infinite_menu_price_is_rejected_not_a_crash(api):
    """clean_price let OverflowError through, so the menu price endpoints returned a 500."""
    code, body = api.post("/api/restaurant/menu/price", item_id="rice-biryani", tier=0, price=float("inf"))
    assert code == 400 and "Price must be between" in body["error"]


SORTS = ["match", "price", "rating", "nearest", "reviews"]
CAMPING_CITIES = ["gilgit", "swat", "naran", "islamabad"]


def _search_for(api, adults, children):
    import stay_service as ss
    from state import get_state
    api.post("/api/trip", adults=adults, children_under_10=children)
    with api.client.session_transaction() as sess:
        st = get_state(sess["sid"])
    return lambda city, sort: ss.search(st, city, sort=sort)


@pytest.mark.parametrize("sort", SORTS)
@pytest.mark.parametrize("city", CAMPING_CITIES)
def test_camping_sorts_after_other_stays_for_families_in_every_order(api, city, sort):
    """A flat score penalty let Rakaposhi camping (62) outrank Riveria Hotel (52) for a family in Gilgit,
    and sorting by price or rating ignored the family rule altogether."""
    result = _search_for(api, 2, 1)(city, sort)
    types = [s["type"] for s in result["stays"]]
    assert "camping" in types                                          # still shown...
    first_camp = types.index("camping")
    assert all(t == "camping" for t in types[first_camp:])             # ...but after every other stay
    assert result["picks"][0]["type"] != "camping"


@pytest.mark.parametrize("sort", ["price", "rating"])
def test_other_stays_keep_the_chosen_order_for_families(api, sort):
    """Moving camping last must not disturb how the remaining stays are sorted."""
    stays = [s for s in _search_for(api, 2, 1)("gilgit", sort)["stays"] if s["type"] != "camping"]
    key = (lambda s: (s["price"], -s["rating"])) if sort == "price" else (lambda s: (-s["rating"], -s["reviews"]))
    assert stays == sorted(stays, key=key)


def test_adults_only_price_sort_is_unchanged(api):
    """Without children the rule doesn't apply: price order is purely by price."""
    stays = _search_for(api, 2, 0)("gilgit", "price")["stays"]
    prices = [s["price"] for s in stays]
    assert prices == sorted(prices)


def test_table_set_back_to_pending_updates_the_travellers_itinerary(api, table_booking):
    """Setting a traveller's confirmed table back to Pending left the itinerary saying 'Confirmed by restaurant'."""
    _, event, booking = table_booking
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Confirmed")
    assert event["status"] == "Confirmed by restaurant"
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Pending")
    assert event["status"] == "Awaiting restaurant"
    banner = api.page("/minimal")
    assert "has not confirmed your table for 2" in banner
