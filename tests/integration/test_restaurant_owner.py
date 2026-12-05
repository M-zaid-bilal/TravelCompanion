"""Restaurant Owner screens (INTERACTIONS 7.x, 8.x): hours, bookings, promotions, menu, offers, alert."""

import pytest

from mock_data import WEEK_DAYS

HOURS = [{"day": d, "open": "10:00", "close": "18:00", "closed": False} for d in WEEK_DAYS]


def _hours(**changes):
    """HOURS with day 0 (Monday) changed."""
    out = [dict(h) for h in HOURS]
    out[0].update(changes)
    return out


# ----- Operating hours ---------------------------------------------------------
def test_edit_operating_hours(api, state):
    code, body = api.post("/api/restaurant/hours", hours=HOURS)
    assert body["ok"] and body["summary"] == [{"label": "Every day", "text": "10am – 6pm"}]
    assert state.operating_hours[0]["open"] == "10:00"


def test_hours_summary_groups_days_with_the_same_hours(api):
    hours = [dict(h) for h in HOURS]
    for h in hours[5:]:
        h.update(open="09:00", close="00:00")
    code, body = api.post("/api/restaurant/hours", hours=hours)
    assert body["summary"] == [{"label": "Weekdays", "text": "10am – 6pm"},
                               {"label": "Weekends", "text": "9am – 12am"}]


@pytest.mark.parametrize("hours", [
    _hours(open="99:00"),                   # invalid time
    _hours(open="10:00", close="10:00"),    # opens and closes at the same time
    HOURS[:6],                              # a day missing
    list(reversed(HOURS)),                  # days out of order
    "every day",                            # not a list
])
def test_invalid_hours_are_rejected(api, state, hours):
    before = [dict(h) for h in state.operating_hours]
    code, body = api.post("/api/restaurant/hours", hours=hours)
    assert code == 400 and state.operating_hours == before


def test_closed_day_needs_no_times(api, state):
    code, body = api.post("/api/restaurant/hours", hours=_hours(closed=True, open="", close=""))
    assert body["ok"] and state.operating_hours[0]["closed"] is True


# ----- Bookings ---------------------------------------------------------------
def test_confirm_all_bookings(api, state):
    code, body = api.post("/api/restaurant/bookings/confirm-all")
    assert body["ok"] and body["changed"] == 3
    assert all(b["status"] == "Confirmed" for b in state.current_bookings)
    code, body = api.post("/api/restaurant/bookings/confirm-all")
    assert body["changed"] == 0 and "already confirmed" in body["message"]


def test_sample_phone_bookings_send_no_traveller_update(api, state):
    api.post("/api/restaurant/bookings/confirm-all")
    assert state.traveller_updates == []


@pytest.mark.parametrize("status", ["Confirmed", "Declined", "Pending"])
def test_single_booking_status_change(api, state, status):
    code, body = api.post("/api/restaurant/bookings/status", id="bk-2", status=status)
    assert body["ok"] and state.find_booking("bk-2")["status"] == status


def test_unknown_booking_status_or_id_is_rejected(api):
    assert api.post("/api/restaurant/bookings/status", id="bk-2", status="Maybe")[0] == 400
    assert api.post("/api/restaurant/bookings/status", id="bk-x", status="Confirmed")[0] == 400


def test_declined_bookings_leave_current_bookings(api, state):
    api.post("/api/restaurant/bookings/status", id="bk-2", status="Declined")
    html = api.page("/restaurant")
    assert 'data-id="bk-2"' not in html and 'data-id="bk-1"' in html


def test_booking_outside_opening_hours_shows_a_warning(api):
    """The sample 8am booking (bk-1) is before most days' 9am+ opening."""
    import datetime as dt
    if dt.date.today().weekday() == 6:                    # Sunday opens at 8am
        pytest.skip("8am is inside Sunday's hours")
    assert "⚠" in api.page("/restaurant")


# ----- Promote ------------------------------------------------------------------
def test_promote_a_dish(api, state):
    code, body = api.post("/api/restaurant/promote", item_ids=["rice-biryani"], days=3, audience="All travellers")
    assert body["ok"] and body["promotion"]["status"] == "Active"
    assert state.active_promotions[0]["item_ids"] == ["rice-biryani"]


@pytest.mark.parametrize("data", [
    {"item_ids": [], "days": 3},
    {"item_ids": ["no-such-dish"], "days": 3},
    {"item_ids": ["rice-biryani"], "days": 5},
    {"item_ids": ["rice-biryani"], "days": "x"},
    {"item_ids": ["rice-biryani"], "days": 3, "audience": "Everyone on Earth"},
])
def test_invalid_promotion_is_rejected(api, state, data):
    code, body = api.post("/api/restaurant/promote", data)
    assert code == 400 and state.active_promotions == []


def test_sold_out_dish_cannot_be_promoted(api, state):
    api.post("/api/restaurant/menu/availability", item_id="rice-biryani", available=False)
    code, body = api.post("/api/restaurant/promote", item_ids=["rice-biryani"], days=3)
    assert code == 400 and "sold out" in body["error"]


def test_stop_a_promotion(api, state):
    _, body = api.post("/api/restaurant/promote", item_ids=["rice-biryani"], days=3)
    api.post("/api/restaurant/promote/end", id=body["promotion"]["id"])
    assert state.active_promotions[0]["status"] == "Ended"


# ----- Menu prices -----------------------------------------------------------------
def test_inline_price_edit(api, state):
    code, body = api.post("/api/restaurant/menu/price", item_id="rice-biryani", tier=0, price=320)
    assert body["ok"] and (body["old"], body["price"]) == (300, 320)
    assert body["message"] == "Biryani (Single): PKR 300 → PKR 320"
    assert state.find_menu_item("rice-biryani")["tiers"][0]["price"] == 320


@pytest.mark.parametrize("data", [
    {"item_id": "rice-biryani", "tier": 0, "price": 1},          # below PKR 10
    {"item_id": "rice-biryani", "tier": 0, "price": 50001},      # above PKR 50,000
    {"item_id": "rice-biryani", "tier": 0, "price": "abc"},
    {"item_id": "rice-biryani", "tier": 9, "price": 320},        # no such column
    {"item_id": "rice-biryani", "tier": "x", "price": 320},
    {"item_id": "no-such-dish", "tier": 0, "price": 320},
])
def test_invalid_inline_price_is_rejected(api, state, data):
    code, body = api.post("/api/restaurant/menu/price", data)
    assert code == 400 and state.find_menu_item("rice-biryani")["tiers"][0]["price"] == 300


def test_per_item_change_price(api, state):
    code, body = api.post("/api/restaurant/menu/item-prices", item_id="st-soup", prices=[260, 600])
    assert body["ok"] and [t["price"] for t in state.find_menu_item("st-soup")["tiers"]] == [260, 600]


@pytest.mark.parametrize("prices", [[260], [260, 600, 900], [260, 5]])
def test_per_item_change_price_needs_every_portion_in_range(api, state, prices):
    code, body = api.post("/api/restaurant/menu/item-prices", item_id="st-soup", prices=prices)
    assert code == 400 and [t["price"] for t in state.find_menu_item("st-soup")["tiers"]] == [250, 570]


def test_menu_level_change_price_on_ticked_rows(api, state):
    code, body = api.post("/api/restaurant/menu/bulk-price", scope="selected", item_ids=["gravy-manchurian"],
                          mode="percent", value=10)
    assert body["ok"] and body["changed"] == ["Manchurian"]
    assert [t["price"] for t in state.find_menu_item("gravy-manchurian")["tiers"]] == [330, 440, 770]


def test_menu_level_change_price_on_whole_menu_by_amount(api, state):
    code, body = api.post("/api/restaurant/menu/bulk-price", scope="all", mode="amount", value=-50)
    assert len(body["changed"]) == 10
    assert state.find_menu_item("rice-biryani")["tiers"][0]["price"] == 250


@pytest.mark.parametrize("data", [
    {"mode": "percent", "value": 0, "item_ids": ["rice-egg"]},
    {"mode": "percent", "value": 150, "item_ids": ["rice-egg"]},
    {"mode": "percent", "value": -60, "item_ids": ["rice-egg"]},
    {"mode": "amount", "value": 6000, "item_ids": ["rice-egg"]},
    {"mode": "double", "value": 10, "item_ids": ["rice-egg"]},
    {"mode": "percent", "value": "ten", "item_ids": ["rice-egg"]},
    {"mode": "percent", "value": 10, "item_ids": []},
])
def test_invalid_menu_level_change_price_is_rejected(api, state, data):
    code, body = api.post("/api/restaurant/menu/bulk-price", data)
    assert code == 400 and state.find_menu_item("rice-egg")["tiers"][0]["price"] == 200


def test_mark_dish_sold_out_and_available_again(api, state):
    code, body = api.post("/api/restaurant/menu/availability", item_id="drink-shake", available=False)
    assert body["ok"] and body["available"] is False
    api.post("/api/restaurant/menu/availability", item_id="drink-shake", available=True)
    assert state.find_menu_item("drink-shake")["available"] is True
    assert api.post("/api/restaurant/menu/availability", item_id="nope", available=True)[0] == 400


# ----- Offers -------------------------------------------------------------------------
def test_release_offer(api, state):
    code, body = api.post("/api/restaurant/offers", title="Weekend Deal", percent=20, days=7, item_ids=["rice-egg"])
    assert body["ok"] and body["offer"]["percent"] == 20 and state.active_offers[0]["title"] == "Weekend Deal"


@pytest.mark.parametrize("data", [
    {"title": "WD", "percent": 20, "days": 7, "item_ids": ["rice-egg"]},
    {"title": "W" * 41, "percent": 20, "days": 7, "item_ids": ["rice-egg"]},
    {"title": "Weekend Deal", "percent": 4, "days": 7, "item_ids": ["rice-egg"]},
    {"title": "Weekend Deal", "percent": 51, "days": 7, "item_ids": ["rice-egg"]},
    {"title": "Weekend Deal", "percent": 20, "days": 0, "item_ids": ["rice-egg"]},
    {"title": "Weekend Deal", "percent": 20, "days": 31, "item_ids": ["rice-egg"]},
    {"title": "Weekend Deal", "percent": 20, "days": 7, "item_ids": []},
    {"title": "Weekend Deal", "percent": "x", "days": 7, "item_ids": ["rice-egg"]},
])
def test_invalid_offer_is_rejected(api, state, data):
    code, body = api.post("/api/restaurant/offers", data)
    assert code == 400 and state.active_offers == []


def test_end_offer(api, state):
    _, body = api.post("/api/restaurant/offers", title="Weekend Deal", percent=20, days=7, item_ids=["rice-egg"])
    api.post("/api/restaurant/offers/end", id=body["offer"]["id"])
    assert state.active_offers[0]["status"] == "Ended"


# ----- Live booking alert (Menu Mgmt) -----------------------------------------------------
def test_hide_and_show_booking_notification(api, state):
    code, body = api.post("/api/restaurant/notification", visible=False)
    assert body["ok"] and body["visible"] is False and state.booking_notification_visible is False
    code, body = api.post("/api/restaurant/notification")            # no value: toggles
    assert body["visible"] is True


def test_menu_page_shows_the_live_booking_alert(api, state):
    html = api.page("/restaurant/menu")
    assert "<b>Rida</b> booked a table" in html
