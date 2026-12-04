"""restaurant_service.py: opening hours, time formatting, price and offer maths."""

import copy
import datetime as dt

import pytest

import restaurant_service as rs
from mock_data import OPERATING_HOURS

TODAY = dt.date.today()


def hours():
    return copy.deepcopy(OPERATING_HOURS)


def entry(status="Active", until_offset=0, **extra):
    return dict({"status": status, "until": (TODAY + dt.timedelta(days=until_offset)).isoformat()}, **extra)


# ---------------------------------------------------------------------------
# Time formatting and opening checks
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("hhmm, text", [
    ("09:00", "9am"), ("17:30", "5:30pm"), ("00:00", "12am"), ("12:00", "12pm"), ("12:05", "12:05pm"),
    ("23:59", "11:59pm"), ("bad", "bad"), ("", ""), (None, ""),
])
def test_ampm(hhmm, text):
    assert rs.ampm(hhmm) == text


@pytest.mark.parametrize("day_index, hhmm, is_open", [
    (0, "09:00", True),       # Monday 9-5: opening minute counts
    (0, "08:59", False),
    (0, "16:59", True),
    (0, "17:00", False),      # closing minute does not
    (5, "23:59", True),       # Saturday 9am-12am: closes at midnight
    (5, "08:30", False),
])
def test_is_open_at(day_index, hhmm, is_open):
    assert rs.is_open_at(hours()[day_index], hhmm) is is_open


def test_closed_day_is_never_open():
    day = dict(hours()[0], closed=True)
    assert rs.is_open_at(day, "12:00") is False


# ---------------------------------------------------------------------------
# Hours validation and summary
# ---------------------------------------------------------------------------
def test_default_hours_are_valid():
    assert rs.validate_hours(hours()) is None


def test_closed_day_needs_no_times():
    h = hours()
    h[2] = {"day": "Wednesday", "closed": True}
    assert rs.validate_hours(h) is None


@pytest.mark.parametrize("change, message", [
    (lambda h: h[:6], "Please send hours for all seven days."),
    (lambda h: "Monday 9-5", "Please send hours for all seven days."),
    (lambda h: [h[1], h[0]] + h[2:], "Days are out of order."),
    (lambda h: h[:3] + [dict(h[3], open="25:00")] + h[4:], "Thursday: use a valid opening and closing time."),
    (lambda h: h[:3] + [dict(h[3], close="5pm")] + h[4:], "Thursday: use a valid opening and closing time."),
    (lambda h: [dict(h[0], close="09:00")] + h[1:], "Monday: opening and closing time cannot be the same."),
])
def test_validate_hours_errors(change, message):
    assert rs.validate_hours(change(hours())) == message


def test_hours_summary_groups_days_with_the_same_hours():
    assert rs.hours_summary(hours()) == [
        {"label": "Mon, Thu–Fri", "text": "9am – 5pm"},
        {"label": "Tue", "text": "10am – 5pm"},
        {"label": "Wed", "text": "11am – 5pm"},
        {"label": "Sat", "text": "9am – 12am"},
        {"label": "Sun", "text": "8am – 12am"},
    ]


@pytest.mark.parametrize("indices, label", [
    (list(range(7)), "Every day"), (list(range(5)), "Weekdays"), ([5, 6], "Weekends"),
    ([0, 1, 2, 4], "Mon–Wed, Fri"), ([6], "Sun"),
])
def test_day_group_labels(indices, label):
    assert rs._label_for(indices) == label


def test_hours_summary_shows_closed_days():
    h = [dict(d, open="09:00", close="17:00", closed=i >= 5) for i, d in enumerate(hours())]
    assert rs.hours_summary(h) == [{"label": "Weekdays", "text": "9am – 5pm"},
                                   {"label": "Weekends", "text": "Closed"}]


# ---------------------------------------------------------------------------
# Prices, offers and promotions
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("price, mode, value, expected", [
    (300, "percent", 10, 330),
    (300, "percent", -50, 150),
    (450, "percent", 5, 470),        # 472.5 rounds to the nearest 10
    (300, "amount", 100, 400),
    (300, "amount", -120, 180),
    (20, "percent", -90, 10),        # never below the minimum price
    (49000, "percent", 50, 50000),   # never above the maximum
])
def test_adjust_price(price, mode, value, expected):
    assert rs.adjust_price(price, mode, value) == expected


@pytest.mark.parametrize("value, expected", [("300", 300), (299.6, 300), (10, 10), (9, None), (50001, None),
                                             ("x", None), (None, None)])
def test_clean_price(value, expected):
    assert rs.clean_price(value) == expected


def test_clean_price_rejects_infinite_values():
    assert rs.clean_price(1e400) is None


@pytest.mark.parametrize("e, expected", [
    (entry(until_offset=0), True),
    (entry(until_offset=3), True),
    (entry(until_offset=-1), False),
    (entry(status="Ended", until_offset=3), False),
])
def test_is_active(e, expected):
    assert rs.is_active(e) is expected


def test_offer_percent_takes_the_best_active_offer_without_stacking():
    offers = [entry(percent=10, item_ids=["rice-biryani"]),
              entry(percent=25, item_ids=["rice-biryani", "rice-egg"]),
              entry(percent=50, item_ids=["rice-biryani"], status="Ended"),
              entry(percent=40, item_ids=["rice-biryani"], until_offset=-1)]
    assert rs.offer_percent("rice-biryani", offers) == 25
    assert rs.offer_percent("rice-egg", offers) == 25
    assert rs.offer_percent("st-soup", offers) == 0


def test_is_promoted_only_for_active_promotions():
    promos = [entry(item_ids=["rice-biryani"]), entry(item_ids=["rice-egg"], status="Ended")]
    assert rs.is_promoted("rice-biryani", promos) is True
    assert rs.is_promoted("rice-egg", promos) is False


@pytest.mark.parametrize("price, percent, expected", [(300, 10, 270), (450, 15, 380), (300, 0, 300)])
def test_discounted(price, percent, expected):
    assert rs.discounted(price, percent) == expected


def test_customer_summary_shows_owner_offer_on_biryani(trip):
    trip.release_offer("Lunch deal", 20, ["rice-biryani"], 3)
    trip.set_availability("rice-egg", False)
    s = rs.customer_summary(trip)
    assert (s["biryani_from"], s["biryani_was"]) == (240, 300)
    assert s["offers"][0]["item_names"] == ["Biryani"]
    assert s["sold_out"] == ["Egg Fried"]
