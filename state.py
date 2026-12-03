"""
state.py
Server-side session state for the Customer prototype.

Each browser gets a session id (stored in Flask's signed cookie). The actual
TripState lives in an in-memory store on the server, so the itinerary can grow
without hitting the 4 KB cookie limit. Restarting the server resets everything.

This module also owns every itinerary mutation (quick-add, add stay, add day
item, edit notes ...) so that app.py stays a thin routing layer.
"""

import copy
import datetime as dt
import secrets
import uuid
from dataclasses import dataclass, field

import restaurant_service as rs
import hotel_service as hs
from mock_data import (CITIES, CURRENT_BOOKINGS, DEFAULT_PROFILE, HOTEL_BOOKINGS, HOTEL_PROFILE, HOTEL_ROOMS, MENU,
                       OPERATING_HOURS, POPULAR_DISHES, RECENT_ORDERS, RESTAURANT_PROFILE, ROOM_TYPES,
                       SEED_OWNER_REPLIES, all_dining, all_sights, all_stays, trending_by_id)

ISO = "%Y-%m-%d"


def parse_date(value):
    return dt.datetime.strptime(value, ISO).date()


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


def default_dates():
    """Minimalist smart default: today -> today + 3 days."""
    today = dt.date.today()
    return today.isoformat(), (today + dt.timedelta(days=3)).isoformat()


# ---------------------------------------------------------------------------
# Seed itinerary taken directly from the "Itinerary View - Customer" sketch.
# ---------------------------------------------------------------------------
def seed_itinerary():
    return {
        "title": "Travel Itinerary",
        "blocks": [
            {
                "id": "b-khi-isb", "kind": "transit", "city": "islamabad", "leg": "Khi - ISB",
                "start": "2026-08-27", "end": "2026-08-27",
                "title": "Flight PK-300 · Karachi → Islamabad", "stay": None,
                "events": [{"id": "e-1", "date": "2026-08-27", "time": "07:00", "kind": "transit",
                            "text": "Depart Jinnah Intl (KHI) on PK-300, arrive ISB 09:00"}],
                "sights": [], "dining": [], "notes": "Web check-in opens 24 hours before departure.",
                "offline": True, "source": "seed",
            },
            {
                "id": "b-isb", "kind": "stay", "city": "islamabad", "leg": "ISB",
                "start": "2026-08-27", "end": "2026-08-31", "title": "Islamabad",
                "stay": {"id": "isb-serena", "name": "Serena Hotel Islamabad", "nights": 4, "status": "Booked"},
                "events": [
                    {"id": "e-2", "date": "2026-08-27", "time": "14:00", "kind": "checkin", "text": "Check-in at Serena"},
                    {"id": "e-3", "date": "2026-08-31", "time": "12:00", "kind": "checkout", "text": "Check-out from Serena"},
                ],
                "sights": ["Faisal Mosque", "Daman-e-Koh"], "dining": ["Monal Restaurant"],
                "notes": "4 night stay. Ask for a Margalla-facing room.", "offline": True, "source": "seed",
            },
            {
                "id": "b-lhr", "kind": "stay", "city": "lahore", "leg": "Lhr",
                "start": "2026-09-01", "end": "2026-09-07", "title": "Lahore",
                "stay": {"id": "lhr-serena", "name": "Serena Hotel (LHR)", "nights": 6, "status": "Booked"},
                "events": [
                    {"id": "e-4", "date": "2026-09-01", "time": "14:00", "kind": "checkin", "text": "Check-in at Serena (LHR)"},
                    {"id": "e-5", "date": "2026-09-07", "time": "12:00", "kind": "checkout", "text": "Check-out from Serena (LHR)"},
                ],
                "sights": ["Minar-e-Pakistan", "Badshahi Mosque"], "dining": ["Andaaz Restaurant"],
                "notes": "", "offline": True, "source": "seed",
            },
            {
                "id": "b-pew", "kind": "stay", "city": "peshawar", "leg": "Pesh",
                "start": "2026-09-08", "end": "2026-09-12", "title": "Peshawar",
                "stay": {"id": "pew-pc", "name": "Pearl Continental Peshawar", "nights": 4, "status": "Pre-booked"},
                "events": [
                    {"id": "e-6", "date": "2026-09-08", "time": "15:00", "kind": "checkin", "text": "Check-in at Pearl Continental"},
                    {"id": "e-7", "date": "2026-09-12", "time": "12:00", "kind": "checkout", "text": "Check-out from Pearl Continental"},
                ],
                "sights": ["Qissa Khwani Bazaar", "Peshawar Museum"], "dining": [],
                "notes": "", "offline": False, "source": "seed",
            },
            {
                "id": "b-pew-khi", "kind": "transit", "city": "karachi", "leg": "Pesh - Khi",
                "start": "2026-09-18", "end": "2026-09-18",
                "title": "Flight PK-351 · Peshawar → Karachi", "stay": None,
                "events": [{"id": "e-8", "date": "2026-09-18", "time": "18:30", "kind": "transit",
                            "text": "Depart Bacha Khan Intl (PEW) on PK-351, arrive KHI 20:30"}],
                "sights": [], "dining": [], "notes": "", "offline": False, "source": "seed",
            },
        ],
    }


def seed_bookings():
    """Sample bookings are all for today so the dashboard always looks current."""
    today = dt.date.today().isoformat()
    return [dict(b, date=today) for b in copy.deepcopy(CURRENT_BOOKINGS)]


def seed_hotel_bookings():
    """Sample hotel bookings are placed relative to today (the sketch shows Dec 3 and Dec 4-6)."""
    out = []
    for b in copy.deepcopy(HOTEL_BOOKINGS):
        b["start"] = (dt.date.today() + dt.timedelta(days=b.pop("start_offset"))).isoformat()
        out.append(b)
    return out


def seed_replies():
    """Owner replies that already exist on the partner listings' reviews."""
    today = dt.date.today()
    return {rid: {"text": r["text"], "date": (today - dt.timedelta(days=r["days_ago"])).isoformat()}
            for rid, r in SEED_OWNER_REPLIES.items()}


def empty_itinerary():
    return {"title": "Travel Itinerary", "blocks": []}


# ---------------------------------------------------------------------------
# Trip state
# ---------------------------------------------------------------------------
@dataclass
class TripState:
    start_date: str = field(default_factory=lambda: default_dates()[0])
    end_date: str = field(default_factory=lambda: default_dates()[1])
    from_city: str = "karachi"
    to_city: str = ""
    adults: int = 2
    children_under_10: int = 1
    max_budget_pkr: int | None = None          # optional budget (two-way fare for the whole party)
    rec_history: list = field(default_factory=list)   # (destination_id, action) for the recommender
    last_search_key: str = ""
    saved_itinerary: dict = field(default_factory=seed_itinerary)
    accessibility_mode: bool = False
    speak_aloud: bool = False
    sidebar_open: bool = False
    selected_date: str = "2026-08-27"
    # Extra UI state needed to make every control functional
    edit_mode: bool = False
    active_leg: str = ""
    offline_mode: bool = False
    guest: bool = False
    profile: dict = field(default_factory=lambda: dict(DEFAULT_PROFILE))
    calendar_synced: bool = False
    calendar_synced_at: str = ""
    share_token: str = ""
    invites: list = field(default_factory=list)
    last_home: str = "minimal"

    # ----- Restaurant Owner (Vendor) side ----------------------------------
    active_role: str = "customer"                      # "customer" or "restaurant"
    restaurant_profile: dict = field(default_factory=lambda: dict(RESTAURANT_PROFILE))
    operating_hours: list = field(default_factory=lambda: copy.deepcopy(OPERATING_HOURS))
    recent_orders: list = field(default_factory=lambda: copy.deepcopy(RECENT_ORDERS))
    current_bookings: list = field(default_factory=seed_bookings)
    menu_items: list = field(default_factory=lambda: copy.deepcopy(MENU))
    popular_dishes: list = field(default_factory=lambda: copy.deepcopy(POPULAR_DISHES))
    active_offers: list = field(default_factory=list)
    active_promotions: list = field(default_factory=list)
    booking_notification_visible: bool = True
    booking_notification_id: str = "bk-3"             # booking shown in the live alert card

    # ----- Hotel Owner side -------------------------------------------------
    hotel_profile: dict = field(default_factory=lambda: dict(HOTEL_PROFILE))
    hotel_rooms: list = field(default_factory=lambda: copy.deepcopy(HOTEL_ROOMS))
    room_rates: dict = field(default_factory=lambda: {t["id"]: t["base_rate"] for t in ROOM_TYPES})
    daily_rates: dict = field(default_factory=dict)    # {"2026-12-05": {"standard": 13000, ...}}
    hotel_bookings: list = field(default_factory=seed_hotel_bookings)
    hotel_rate_date: str = field(default_factory=lambda: dt.date.today().isoformat())

    # ----- Reviews (stays + restaurants, see reviews.py) -------------------
    user_reviews: dict = field(default_factory=dict)       # {listing_id: [review, ...]} written by this traveller
    review_replies: dict = field(default_factory=seed_replies)  # {review_id: {"text", "date"}} from owners
    helpful_votes: set = field(default_factory=set)        # review ids this traveller marked helpful

    # ----- read helpers -----------------------------------------------------
    @property
    def blocks(self):
        return self.saved_itinerary["blocks"]

    def nights(self):
        try:
            return max(0, (parse_date(self.end_date) - parse_date(self.start_date)).days)
        except ValueError:
            return 0

    def itinerary_range(self):
        """Overall trip range = earliest block start to latest block end."""
        if not self.blocks:
            return self.start_date, self.end_date
        return min(b["start"] for b in self.blocks), max(b["end"] for b in self.blocks)

    def legs(self):
        """Pills shown across the itinerary header: city legs first, then transit legs."""
        city_legs, transit_legs = [], []
        for b in self.blocks:
            target = transit_legs if b["kind"] == "transit" else city_legs
            if b["leg"] not in target:
                target.append(b["leg"])
        return [{"label": l, "kind": "city"} for l in city_legs] + \
               [{"label": l, "kind": "transit"} for l in transit_legs]

    def block_for_date(self, date_str):
        """Prefer a stay/plan block over a transit block when both cover the date."""
        hits = [b for b in self.blocks if b["start"] <= date_str <= b["end"]]
        hits.sort(key=lambda b: b["kind"] == "transit")
        return hits[0] if hits else None

    def quick_added_ids(self):
        return {b.get("source")[len("trending:"):] for b in self.blocks
                if str(b.get("source", "")).startswith("trending:")}

    def item_count(self):
        return len(self.blocks)

    def find_block(self, block_id):
        return next((b for b in self.blocks if b["id"] == block_id), None)

    # ----- itinerary mutations ---------------------------------------------
    def _sort_blocks(self):
        self.blocks.sort(key=lambda b: (b["start"], b["kind"] != "transit", b["end"]))

    def ensure_city_block(self, city_id, start=None, end=None, source="search"):
        """Return the block for city_id that overlaps the trip dates, creating it if needed."""
        start = start or self.start_date
        end = end or self.end_date
        for b in self.blocks:
            if b["city"] == city_id and b["kind"] != "transit" and not (b["end"] < start or b["start"] > end):
                return b, False
        city = CITIES[city_id]
        block = {
            "id": new_id("b"), "kind": "plan", "city": city_id, "leg": city["short"],
            "start": start, "end": end, "title": city["name"], "stay": None, "events": [],
            "sights": [], "dining": [], "notes": "", "offline": False, "source": source,
        }
        self.blocks.append(block)
        self._sort_blocks()
        return block, True

    def quick_add(self, trending_id):
        """'+' on a destination card: add that destination for the chosen dates."""
        dest = trending_by_id().get(trending_id)
        if not dest:
            return None, "Unknown destination"
        if trending_id in self.quick_added_ids():
            return None, f"{dest['label']} is already in your itinerary"
        block, _ = self.ensure_city_block(dest["city"], source=f"trending:{trending_id}")
        block["source"] = f"trending:{trending_id}"
        block["notes"] = block["notes"] or f"Added from Trending ({dest['landmark']})."
        if dest["landmark"] not in block["sights"]:
            block["sights"].append(dest["landmark"])
        return block, None

    def add_stay(self, stay_id, prebook=False):
        stay = all_stays().get(stay_id)
        if not stay:
            return None, "Unknown stay"
        block, _ = self.ensure_city_block(stay["city"])
        nights = max(1, (parse_date(block["end"]) - parse_date(block["start"])).days)
        block["kind"] = "stay"
        block["stay"] = {"id": stay_id, "name": stay["name"], "nights": nights,
                         "status": "Pre-booked" if prebook else "Saved"}
        block["events"] = [e for e in block["events"] if e["kind"] not in ("checkin", "checkout")]
        block["events"].append({"id": new_id("e"), "date": block["start"], "time": "14:00",
                                "kind": "checkin", "text": f"Check-in at {stay['name']}"})
        block["events"].append({"id": new_id("e"), "date": block["end"], "time": "12:00",
                                "kind": "checkout", "text": f"Check-out from {stay['name']}"})
        return block, None

    def add_dining(self, dining_id):
        place = all_dining().get(dining_id)
        if not place:
            return None, "Unknown restaurant"
        block, _ = self.ensure_city_block(place["city"])
        if place["name"] in block["dining"]:
            return None, f"{place['name']} is already planned"
        block["dining"].append(place["name"])
        return block, None

    def add_sight(self, sight_id):
        sight = all_sights().get(sight_id)
        if not sight:
            return None, "Unknown sightseeing spot"
        block, _ = self.ensure_city_block(sight["city"])
        if sight["name"] in block["sights"]:
            return None, f"{sight['name']} is already planned"
        block["sights"].append(sight["name"])
        return block, None

    def add_fare(self, option):
        """Adds outbound + return transit blocks for a chosen fare option."""
        f_city, t_city = CITIES[self.from_city], CITIES[self.to_city]
        created = []
        for when, a, b in ((self.start_date, f_city, t_city), (self.end_date, t_city, f_city)):
            block = {
                "id": new_id("b"), "kind": "transit", "city": self.to_city,
                "leg": f"{a['short']} - {b['short']}", "start": when, "end": when,
                "title": f"{option['mode_label']} · {a['name']} → {b['name']}", "stay": None,
                "events": [{"id": new_id("e"), "date": when, "time": option.get("depart", "09:00"),
                            "kind": "transit", "text": f"{option['carrier']} ({option['mode_label']}) {a['code']} → {b['code']}"}],
                "sights": [], "dining": [], "offline": False, "source": "fare",
                "notes": f"Estimated two-way total PKR {option['total']:,} for the group.",
            }
            self.blocks.append(block)
            created.append(block)
        self._sort_blocks()
        return created

    def add_day_item(self, date_str, text, kind="activity", time="", city_id=""):
        block = self.block_for_date(date_str)
        if block is None:
            city_id = city_id or self.to_city or "islamabad"
            block, _ = self.ensure_city_block(city_id, date_str, date_str, source="day")
        block["events"].append({"id": new_id("e"), "date": date_str, "time": time,
                                "kind": kind, "text": text})
        block["events"].sort(key=lambda e: (e["date"], e["time"] or "99"))
        return block

    def remove_event(self, block_id, event_id):
        b = self.find_block(block_id)
        if b:
            b["events"] = [e for e in b["events"] if e["id"] != event_id]

    def add_sight_name(self, block_id, name):
        b = self.find_block(block_id)
        if b and name and name not in b["sights"]:
            b["sights"].append(name)

    def remove_sight_name(self, block_id, name):
        b = self.find_block(block_id)
        if b and name in b["sights"]:
            b["sights"].remove(name)

    def remove_dining_name(self, block_id, name):
        b = self.find_block(block_id)
        if b and name in b["dining"]:
            b["dining"].remove(name)

    def set_notes(self, block_id, notes):
        b = self.find_block(block_id)
        if b:
            b["notes"] = notes[:500]

    def remove_block(self, block_id):
        self.saved_itinerary["blocks"] = [b for b in self.blocks if b["id"] != block_id]
        if self.active_leg and self.active_leg not in [l["label"] for l in self.legs()]:
            self.active_leg = ""

    def toggle_offline_cache(self, block_id):
        b = self.find_block(block_id)
        if b:
            b["offline"] = not b["offline"]
            return b["offline"]
        return False


    # ======================================================================
    # Restaurant Owner (Vendor) operations
    # ======================================================================
    def find_menu_item(self, item_id):
        for section in self.menu_items:
            for item in section["items"]:
                if item["id"] == item_id:
                    return item
        return None

    def find_booking(self, booking_id):
        return next((b for b in self.current_bookings if b["id"] == booking_id), None)

    def notification_booking(self):
        return self.find_booking(self.booking_notification_id)

    def update_hours(self, hours):
        error = rs.validate_hours(hours)
        if error:
            return error
        self.operating_hours = [
            {"day": d["day"], "open": d.get("open", "09:00"), "close": d.get("close", "17:00"), "closed": bool(d.get("closed"))}
            for d in hours]
        return None

    def confirm_all_bookings(self):
        changed = 0
        for b in self.current_bookings:
            if b["status"] == "Pending":
                b["status"] = "Confirmed"
                changed += 1
        return changed

    def set_booking_status(self, booking_id, status):
        booking = self.find_booking(booking_id)
        if booking:
            booking["status"] = status
        return booking

    def add_booking(self, name, party, phone, date, time, source="App"):
        """A traveller booked a table: add it and raise the live alert on the owner side."""
        booking = {"id": new_id("bk"), "name": name, "party": party, "phone": phone,
                   "date": date, "time": time, "status": "Pending", "source": source}
        self.current_bookings.append(booking)
        self.current_bookings.sort(key=lambda b: (b["date"], b["time"]))
        self.booking_notification_id = booking["id"]
        self.booking_notification_visible = True
        return booking

    def promote(self, item_ids, days, audience):
        promotion = {"id": new_id("pr"), "item_ids": list(item_ids), "days": days, "audience": audience,
                     "until": (dt.date.today() + dt.timedelta(days=days - 1)).isoformat(), "status": "Active"}
        self.active_promotions.append(promotion)
        return promotion

    def end_promotion(self, promotion_id):
        for p in self.active_promotions:
            if p["id"] == promotion_id:
                p["status"] = "Ended"

    def set_price(self, item_id, tier_index, price):
        item = self.find_menu_item(item_id)
        if not item or not (0 <= tier_index < len(item["tiers"])):
            return None
        old = item["tiers"][tier_index]["price"]
        item["tiers"][tier_index]["price"] = price
        return old

    def bulk_change_price(self, item_ids, mode, value):
        changed = []
        for item_id in item_ids:
            item = self.find_menu_item(item_id)
            if not item:
                continue
            for tier in item["tiers"]:
                tier["price"] = rs.adjust_price(tier["price"], mode, value)
            changed.append(item["name"])
        return changed

    def set_availability(self, item_id, available):
        item = self.find_menu_item(item_id)
        if item:
            item["available"] = bool(available)
        return item

    def release_offer(self, title, percent, item_ids, days):
        offer = {"id": new_id("of"), "title": title, "percent": percent, "item_ids": list(item_ids),
                 "until": (dt.date.today() + dt.timedelta(days=days - 1)).isoformat(), "status": "Active"}
        self.active_offers.append(offer)
        return offer

    def end_offer(self, offer_id):
        for o in self.active_offers:
            if o["id"] == offer_id:
                o["status"] = "Ended"

    # ======================================================================
    # Hotel Owner operations
    # ======================================================================
    def find_room(self, number):
        return next((r for r in self.hotel_rooms if r["number"] == number), None)

    def find_hotel_booking(self, booking_id):
        return next((b for b in self.hotel_bookings if b["id"] == booking_id), None)

    def apply_rates(self, date_iso, rates):
        """Daily Rates Controls -> Apply Rates for one date (or a base rate change)."""
        day = self.daily_rates.setdefault(date_iso, {})
        for type_id, rate in rates.items():
            if rate == self.room_rates[type_id]:
                day.pop(type_id, None)          # same as base rate: no override needed
            else:
                day[type_id] = rate
        if not day:
            self.daily_rates.pop(date_iso, None)

    def reset_rates(self, date_iso):
        self.daily_rates.pop(date_iso, None)

    def set_room_status(self, number, status):
        room = self.find_room(number)
        if room:
            room["status"] = status
        return room

    def decide_hotel_booking(self, booking_id, accept):
        booking = self.find_hotel_booking(booking_id)
        if not booking or booking["status"] != "Pending":
            return booking
        booking["status"] = "Confirmed" if accept else "Declined"
        room = self.find_room(booking["room"])
        if room and hs.covers_today(booking):
            if accept:
                room["status"] = "booked_online" if booking["source"] == "Online" else "booked"
            elif room["status"] == "held":
                room["status"] = "available"
        return booking

    def add_hotel_booking(self, guest, phone, type_id, start_iso, nights, source="Online"):
        """Traveller pre-booked Margalla View Hotel from Customer -> Stays."""
        start = dt.date.fromisoformat(start_iso)
        rooms = hs.free_rooms(self, type_id, start, start + dt.timedelta(days=nights))
        if not rooms:
            return None
        room = rooms[0]
        booking = {"id": new_id("hb"), "guest": guest, "room": room["number"], "type": type_id,
                   "start": start_iso, "nights": nights, "phone": phone, "status": "Pending", "source": source}
        self.hotel_bookings.insert(0, booking)
        if hs.covers_today(booking):
            room["status"] = "held"
        return booking


# ---------------------------------------------------------------------------
# In-memory store
# ---------------------------------------------------------------------------
_STORE = {}
_SHARE_TOKENS = {}


def get_state(sid):
    if sid not in _STORE:
        _STORE[sid] = TripState()
    return _STORE[sid]


def reset_state(sid, empty=False):
    state = TripState()
    if empty:
        state.saved_itinerary = empty_itinerary()
        state.selected_date = state.start_date
    _STORE[sid] = state
    return state


def create_share_token(sid):
    state = get_state(sid)
    if not state.share_token:
        state.share_token = secrets.token_urlsafe(6)
        _SHARE_TOKENS[state.share_token] = sid
    return state.share_token


def state_for_token(token):
    sid = _SHARE_TOKENS.get(token)
    return copy.deepcopy(_STORE[sid]) if sid in _STORE else None
