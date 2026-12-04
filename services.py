"""
services.py
Pure business logic used by the routes: fare estimation (FR2), dining (FR10),
sightseeing (FR8), validation, and the Google Calendar / .ics helpers (FR5).
Stay recommendations and filtering (FR3/FR4) are in stay_service.py, reviews
for stays and restaurants in reviews.py.
"""

import datetime as dt
import math
import re
from urllib.parse import urlencode

from mock_data import (BUS_OPERATORS, CITIES, DINING, DOMESTIC_AIRLINES, INTERNATIONAL_AIRLINES,
                       MOUNTAIN_CITIES, SIGHTS, TRAINS)

ISO = "%Y-%m-%d"


# ---------------------------------------------------------------------------
# Formatting helpers (also registered as Jinja filters)
# ---------------------------------------------------------------------------
def pkr(value):
    return f"PKR {int(round(value)):,}"


# ---------------------------------------------------------------------------
# Booking window: how far ahead hotels and restaurants take bookings.
# One setting for the whole app (hotel rates + calendar, hotel pre-book,
# restaurant table booking). Trip planning itself is not limited.
# ---------------------------------------------------------------------------
BOOKING_WINDOW_MONTHS = 6


def add_months(day, months):
    """Same day N months later, clamped to the month's last day (31 Jan + 1 -> 28/29 Feb)."""
    month_index = day.month - 1 + months
    year, month = day.year + month_index // 12, month_index % 12 + 1
    next_first = dt.date(year + (month == 12), month % 12 + 1, 1)
    return dt.date(year, month, min(day.day, (next_first - dt.timedelta(days=1)).day))


def booking_horizon(today=None):
    """Last date that can be booked."""
    return add_months(today or dt.date.today(), BOOKING_WINDOW_MONTHS)


def booking_window_error(start, end=None, what="Bookings"):
    """None if [start, end] is bookable, otherwise a message for the traveller / owner."""
    today, last = dt.date.today(), booking_horizon()
    if start < today:
        return "Pick today or a future date."
    if (end or start) > last:
        return (f"{what} open up to {BOOKING_WINDOW_MONTHS} months ahead, until {last.strftime('%d %b %Y')}. "
                f"Choose earlier dates.")
    return None


def nice_date(value, fmt="%d %b"):
    try:
        return dt.datetime.strptime(value, ISO).strftime(fmt)
    except (TypeError, ValueError):
        return value or ""


def slash_date(value):
    return nice_date(value, "%d/%m/%Y")


# ---------------------------------------------------------------------------
# Geography
# ---------------------------------------------------------------------------
def distance_km(a_id, b_id):
    """Great-circle distance between two cities (haversine formula)."""
    a, b = CITIES[a_id], CITIES[b_id]
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def nearest_city(lat, lng):
    """Used by the map-pin 'use my location' button."""
    best, best_d = None, 1e9
    for cid, c in CITIES.items():
        d = (c["lat"] - lat) ** 2 + (c["lng"] - lng) ** 2
        if d < best_d:
            best, best_d = cid, d
    return best


def search_cities(query):
    q = (query or "").strip().lower()
    hits = [dict(c, id=cid) for cid, c in CITIES.items()
            if not q or q in c["name"].lower() or q in c["country"].lower() or q in c["code"].lower()]
    hits.sort(key=lambda c: (c["region"] != "local", c["name"]))
    return hits


# ---------------------------------------------------------------------------
# FR2 - two-way fare estimates in PKR
# ---------------------------------------------------------------------------
def _round100(x):
    return int(round(x / 100.0)) * 100


def estimate_fares(from_id, to_id, adults, children, one_way=False):
    """
    Returns a list of transport options sorted by group total.
    one_way=True prices a single leg of a multi-stop trip (half the two-way price).
    Children under 10 pay 75% on flights and 50% on bus / train.
    Private car is priced per vehicle (4 seats each).
    """
    if not from_id or not to_id or from_id == to_id:
        return []
    src, dst = CITIES[from_id], CITIES[to_id]
    km = distance_km(from_id, to_id)
    road_km = km * 1.3
    international = "international" in (src["region"], dst["region"])
    options = []

    # Flights
    if src["airport"] and dst["airport"]:
        if international:
            intl_city = to_id if dst["region"] == "international" else from_id
            carriers = INTERNATIONAL_AIRLINES.get(intl_city, ["PIA"])
            base = 2 * (30000 + 18 * km)
        else:
            carriers = DOMESTIC_AIRLINES[:4]
            base = 2 * (9000 + 14 * km)
        hours = km / 700 + (1 if not international else 2.5)
        for i, carrier in enumerate(carriers):
            factor = [1.0, 0.92, 1.07, 0.97, 1.12][i % 5]
            per_adult = _round100(base * factor)
            per_child = _round100(per_adult * 0.75)
            options.append({
                "id": f"fl-{i}", "mode": "flight", "mode_label": "Flight", "carrier": carrier,
                "per_adult": per_adult, "per_child": per_child, "unit": "per person",
                "total": per_adult * adults + per_child * children,
                "duration": f"{hours:.1f} h each way", "depart": ["07:00", "10:30", "14:15", "19:45", "22:10"][i % 5],
            })

    if not international:
        # Intercity bus
        if from_id not in MOUNTAIN_CITIES or to_id not in MOUNTAIN_CITIES:
            for i, op in enumerate(BUS_OPERATORS):
                per_adult = _round100(2 * (road_km * 7 + 500) * [1.0, 0.9, 0.85][i])
                per_child = _round100(per_adult * 0.5)
                options.append({
                    "id": f"bus-{i}", "mode": "bus", "mode_label": "Bus", "carrier": op,
                    "per_adult": per_adult, "per_child": per_child, "unit": "per person",
                    "total": per_adult * adults + per_child * children,
                    "duration": f"{road_km / 60:.0f} h each way", "depart": ["08:00", "21:00", "23:30"][i],
                })
        # Train (Pakistan Railways) when both cities are on the network
        if src["rail"] and dst["rail"]:
            for i, train in enumerate(TRAINS):
                per_adult = _round100(2 * (road_km * 4.5 + 300) * [2.2, 1.0, 0.85][i])
                per_child = _round100(per_adult * 0.5)
                options.append({
                    "id": f"tr-{i}", "mode": "train", "mode_label": "Train " + ["(AC Business)", "(Economy)", "(Economy)"][i],
                    "carrier": train, "per_adult": per_adult, "per_child": per_child, "unit": "per person",
                    "total": per_adult * adults + per_child * children,
                    "duration": f"{road_km / 55:.0f} h each way", "depart": ["16:00", "15:30", "06:00"][i],
                })
        # Private car for northern areas
        if from_id in MOUNTAIN_CITIES or to_id in MOUNTAIN_CITIES:
            vehicles = max(1, math.ceil((adults + children) / 4))
            per_vehicle = _round100(2 * road_km * 45)
            options.append({
                "id": "car-0", "mode": "car", "mode_label": "Private car", "carrier": "Toyota Corolla / Prado with driver",
                "per_adult": per_vehicle, "per_child": 0, "unit": f"per vehicle × {vehicles}",
                "total": per_vehicle * vehicles, "duration": f"{road_km / 45:.0f} h each way", "depart": "06:00",
            })

    if one_way:
        for o in options:
            o["per_adult"] = _round100(o["per_adult"] / 2)
            o["per_child"] = _round100(o["per_child"] / 2)
            o["total"] = (o["per_adult"] * vehicles_or(o, adults, children) if o["mode"] == "car"
                          else o["per_adult"] * adults + o["per_child"] * children)
            o["one_way"] = True
    options.sort(key=lambda o: o["total"])
    if options:
        options[0]["cheapest"] = True
    return options


def vehicles_or(option, adults, children):
    """Private car is priced per vehicle (4 seats each)."""
    return max(1, math.ceil((adults + children) / 4))


# ---------------------------------------------------------------------------
# FR3 / FR4 (stays) live in stay_service.py. FR10 dining + FR8 sights below.
# ---------------------------------------------------------------------------
def filter_dining(city_id, cuisine=""):
    items = DINING.get(city_id, [])
    if cuisine:
        items = [d for d in items if d["cuisine"] == cuisine]
    return sorted(items, key=lambda d: -d["rating"])


def cuisines(city_id):
    return sorted({d["cuisine"] for d in DINING.get(city_id, [])})


def sights_for(city_id):
    return sorted(SIGHTS.get(city_id, []), key=lambda s: -s["rating"])


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------
def validate_trip(data):
    errors = {}
    try:
        start = dt.datetime.strptime(data["start_date"], ISO).date()
        end = dt.datetime.strptime(data["end_date"], ISO).date()
        if end < start:
            errors["end_date"] = "Return date must be on or after the start date."
    except (KeyError, ValueError):
        errors["start_date"] = "Please choose valid dates."
    if data.get("from_city") and data["from_city"] not in CITIES:
        errors["from_city"] = "Pick a city from the list."
    if data.get("to_city") and data["to_city"] not in CITIES:
        errors["to_city"] = "Pick a city from the list."
    if data.get("from_city") and data.get("from_city") == data.get("to_city"):
        errors["to_city"] = "From and To cannot be the same city."
    if not (1 <= int(data.get("adults", 0)) <= 9):
        errors["adults"] = "Adults must be between 1 and 9."
    if not (0 <= int(data.get("children_under_10", 0)) <= 6):
        errors["children_under_10"] = "Children must be between 0 and 6."
    return errors


def password_problem(password, confirm=None):
    """None when the password is acceptable (8+ characters with letters and a number), else why not."""
    password = password or ""
    if len(password) < 8 or not re.search(r"\d", password) or not re.search(r"[A-Za-z]", password):
        return "Password needs at least 8 characters with letters and a number."
    if len(password) > 128:
        return "Password can be at most 128 characters."
    if confirm is not None and password != confirm:
        return "Password and confirmation do not match."
    return None


def validate_password(current_saved, current, new, confirm):
    if current != current_saved:
        return "Current password is incorrect."
    if len(new) < 8 or not re.search(r"\d", new) or not re.search(r"[A-Za-z]", new):
        return "New password needs at least 8 characters with letters and a number."
    if new == current:
        return "New password must be different from the current one."
    if new != confirm:
        return "New password and confirmation do not match."
    return None


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)
PK_PHONE_RE = re.compile(r"^(\+92|0)3\d{2}-?\d{7}$")


def validate_contact(value):
    value = (value or "").strip()
    if EMAIL_RE.match(value):
        return "email"
    if PK_PHONE_RE.match(value.replace(" ", "")):
        return "phone"
    return None


# ---------------------------------------------------------------------------
# FR5 - Calendar integration
# ---------------------------------------------------------------------------
def _gcal_date(value, plus_days=0):
    d = dt.datetime.strptime(value, ISO).date() + dt.timedelta(days=plus_days)
    return d.strftime("%Y%m%d")


def google_calendar_link(title, start, end, details="", location=""):
    """Real Google Calendar 'add event' template link (all-day, end exclusive)."""
    params = {
        "action": "TEMPLATE",
        "text": title,
        "dates": f"{_gcal_date(start)}/{_gcal_date(end, 1)}",
        "details": details,
        "location": location,
    }
    return "https://calendar.google.com/calendar/render?" + urlencode(params)


def calendar_events(state):
    """One calendar entry per itinerary block."""
    events = []
    for b in state.blocks:
        lines = [e["text"] for e in b["events"]]
        if b["sights"]:
            lines.append("Sightseeing: " + ", ".join(b["sights"]))
        if b["dining"]:
            lines.append("Dining: " + ", ".join(b["dining"]))
        if b["notes"]:
            lines.append("Notes: " + b["notes"])
        title = b["title"] if b["kind"] == "transit" else f"{CITIES[b['city']]['name']} — " + (
            b["stay"]["name"] if b["stay"] else "Trip plan")
        events.append({
            "title": title, "start": b["start"], "end": b["end"],
            "details": "\n".join(lines), "location": CITIES[b["city"]]["name"],
            "link": google_calendar_link(title, b["start"], b["end"], "\n".join(lines), CITIES[b["city"]]["name"]),
        })
    return events


def build_ics(state):
    def esc(text):
        return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")

    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Our Travel Companion//v1.0.0//EN", "CALSCALE:GREGORIAN"]
    for i, ev in enumerate(calendar_events(state)):
        out += [
            "BEGIN:VEVENT",
            f"UID:otc-{i}-{ev['start']}@ourtravelcompanion",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{_gcal_date(ev['start'])}",
            f"DTEND;VALUE=DATE:{_gcal_date(ev['end'], 1)}",
            f"SUMMARY:{esc(ev['title'])}",
            f"DESCRIPTION:{esc(ev['details'])}",
            f"LOCATION:{esc(ev['location'])}",
            "END:VEVENT",
        ]
    out.append("END:VCALENDAR")
    return "\r\n".join(out) + "\r\n"


def date_range(start, end):
    s = dt.datetime.strptime(start, ISO).date()
    e = dt.datetime.strptime(end, ISO).date()
    return [(s + dt.timedelta(days=i)).isoformat() for i in range((e - s).days + 1)]
