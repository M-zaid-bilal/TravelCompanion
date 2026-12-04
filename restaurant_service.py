"""
restaurant_service.py
Pure helper logic for the Restaurant Owner (Vendor) side: time formatting,
the compressed operating-hours summary, opening-time checks, price maths and
the read-only summary that travellers see in Customer -> Dining.
"""

import datetime as dt
import re

from mock_data import WEEK_DAYS

TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
SHORT_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ---------------------------------------------------------------------------
# Time helpers
# ---------------------------------------------------------------------------
def ampm(hhmm):
    """'09:00' -> '9am', '17:30' -> '5:30pm', '00:00' -> '12am', '12:00' -> '12pm'."""
    try:
        h, m = map(int, hhmm.split(":"))
    except (AttributeError, ValueError):
        return hhmm or ""
    suffix = "am" if h < 12 else "pm"
    h12 = h % 12 or 12
    return f"{h12}{suffix}" if m == 0 else f"{h12}:{m:02d}{suffix}"


def minutes(hhmm):
    h, m = map(int, hhmm.split(":"))
    return h * 60 + m


def closing_minutes(day):
    """A closing time at or before the opening time (e.g. 00:00) means after midnight."""
    close = minutes(day["close"])
    return close + 24 * 60 if close <= minutes(day["open"]) else close


def is_open_at(day, hhmm):
    if day["closed"]:
        return False
    t = minutes(hhmm)
    return minutes(day["open"]) <= t < closing_minutes(day)


def day_hours_text(day):
    return "Closed" if day["closed"] else f"{ampm(day['open'])} – {ampm(day['close'])}"


# ---------------------------------------------------------------------------
# Compressed schedule, e.g. "Mon, Thu–Fri: 9am – 5pm"
# ---------------------------------------------------------------------------
def _label_for(indices):
    indices = sorted(indices)
    if indices == list(range(7)):
        return "Every day"
    if indices == list(range(5)):
        return "Weekdays"
    if indices == [5, 6]:
        return "Weekends"
    runs, start, prev = [], indices[0], indices[0]
    for i in indices[1:] + [None]:
        if i is not None and i == prev + 1:
            prev = i
            continue
        runs.append(SHORT_DAYS[start] if start == prev else f"{SHORT_DAYS[start]}–{SHORT_DAYS[prev]}")
        if i is not None:
            start = prev = i
    return ", ".join(runs)


def hours_summary(hours):
    """Groups days that share the same hours, keeping the order of first appearance."""
    groups = {}
    for i, day in enumerate(hours):
        key = ("closed",) if day["closed"] else (day["open"], day["close"])
        groups.setdefault(key, []).append(i)
    return [{"label": _label_for(idx), "text": day_hours_text(hours[idx[0]])} for idx in groups.values()]


def validate_hours(hours):
    if not isinstance(hours, list) or len(hours) != 7:
        return "Please send hours for all seven days."
    for expected, day in zip(WEEK_DAYS, hours):
        if day.get("day") != expected:
            return "Days are out of order."
        if day.get("closed"):
            continue
        if not TIME_RE.match(day.get("open", "")) or not TIME_RE.match(day.get("close", "")):
            return f"{expected}: use a valid opening and closing time."
        if day["open"] == day["close"]:
            return f"{expected}: opening and closing time cannot be the same."
    return None


def today_index():
    return dt.date.today().weekday()


# ---------------------------------------------------------------------------
# Prices, offers and promotions
# ---------------------------------------------------------------------------
MIN_PRICE, MAX_PRICE = 10, 50000


def clean_price(value):
    """Returns an int price or None when the value is not acceptable."""
    try:
        price = int(round(float(value)))
    except (TypeError, ValueError, OverflowError):        # OverflowError: inf / 1e400
        return None
    return price if MIN_PRICE <= price <= MAX_PRICE else None


def round10(value):
    return int(round(value / 10.0)) * 10


def adjust_price(price, mode, value):
    """Menu-level Change Price: by percent (e.g. +10 / -5) or by a fixed PKR amount."""
    new = price * (1 + value / 100.0) if mode == "percent" else price + value
    return max(MIN_PRICE, min(MAX_PRICE, round10(new)))


def is_active(entry, today=None):
    today = today or dt.date.today().isoformat()
    return entry.get("status") == "Active" and entry.get("until", "") >= today


def offer_percent(item_id, offers):
    """Best active discount for an item (offers do not stack)."""
    return max([o["percent"] for o in offers if is_active(o) and item_id in o["item_ids"]] or [0])


def is_promoted(item_id, promotions):
    return any(is_active(p) and item_id in p["item_ids"] for p in promotions)


def discounted(price, percent):
    return round10(price * (100 - percent) / 100.0) if percent else price


def customer_summary(state):
    """What travellers see on the Ali's Kitchen card in Customer -> Dining."""
    items = [it for sec in state.menu_items for it in sec["items"]]
    promoted = [it["name"] for it in items if is_promoted(it["id"], state.active_promotions) and it["available"]]
    offers = [o for o in state.active_offers if is_active(o)]
    biryani = next((it for it in items if it["id"] == "rice-biryani"), None)
    today = state.operating_hours[today_index()]
    return {
        "promoted": promoted,
        "offers": [{"title": o["title"], "percent": o["percent"],
                    "item_names": [it["name"] for it in items if it["id"] in o["item_ids"]]} for o in offers],
        "biryani_from": discounted(biryani["tiers"][0]["price"], offer_percent(biryani["id"], state.active_offers)) if biryani else None,
        "biryani_was": biryani["tiers"][0]["price"] if biryani else None,
        "today_hours": day_hours_text(today),
        "sold_out": [it["name"] for it in items if not it["available"]],
    }
