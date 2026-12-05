"""
state.py
Server-side session state for the Customer prototype.

Two kinds of state:

  TripState  one per traveller: trip inputs, itinerary, payments, updates, UI.
             A guest's lives in server memory (keyed by the session id); a
             signed-in traveller's is saved to SQLite with their account (db.py).
  World      ONE shared restaurant + hotel + reviews for everybody, also saved
             to SQLite. TripState exposes its fields under the same names
             (state.hotel_bookings, state.menu_items, ...), so owner screens and
             traveller screens see the same data, even in different browsers.

Bookings remember which traveller made them ("traveller" key), so an owner's
answer is delivered to that traveller's itinerary, wherever they are signed in.

This module also owns every itinerary mutation (quick-add, add stay, add day
item, edit notes ...) so that app.py stays a thin routing layer.
"""

import copy
import dataclasses
import datetime as dt
import secrets
import uuid
from dataclasses import dataclass, field

import db
import notifier

import restaurant_service as rs
import hotel_service as hs
from mock_data import (CITIES, CURRENT_BOOKINGS, HOTEL_BOOKINGS, HOTEL_PROFILE, HOTEL_ROOMS, MENU,
                       OPERATING_HOURS, POPULAR_DISHES, RECENT_ORDERS, RESTAURANT_PROFILE, ROOM_TYPES,
                       SEED_OWNER_REPLIES, all_dining, all_sights, all_stays, trending_by_id)

ISO = "%Y-%m-%d"
MAX_DESTINATIONS = 4          # To + up to 3 more stops (the brief asks for 2-3 destinations)
STOP_NIGHTS = (1, 14)
CANCEL_REQUESTED = "Cancel requested"   # owner booking status while the traveller waits for the owner's OK
LIVE_BOOKING = ("Pending", "Confirmed", CANCEL_REQUESTED)   # owner bookings that need the owner to cancel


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
GUEST_PROFILE = {"name": "Guest", "email": "", "phone": "", "member_since": ""}


@dataclass
class World:
    """The one shared restaurant (Ali's Kitchen) and hotel (Margalla View), plus every
    traveller's reviews and the owners' replies. Saved to SQLite (db.py)."""
    # ----- Restaurant Owner (Vendor) side ----------------------------------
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
    user_reviews: dict = field(default_factory=dict)       # {listing_id: [review, ...]}, each with its "author"
    review_replies: dict = field(default_factory=seed_replies)  # {review_id: {"text", "date"}} from owners
    # ----- WhatsApp + email messages (notifier.py), newest first ----------
    outbox: list = field(default_factory=list)
    # ----- In-app notifications for the owners (the bell), newest first ----
    owner_inbox: dict = field(default_factory=lambda: {"restaurant": [], "hotel": []})

    def to_dict(self):
        return dataclasses.asdict(self)

    @classmethod
    def from_dict(cls, data):
        names = {f.name for f in dataclasses.fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in names})


WORLD_FIELDS = tuple(f.name for f in dataclasses.fields(World))
WORLD = World()


def _shared(name):
    """A TripState attribute that reads and writes the shared World (state.hotel_bookings, ...)."""
    return property(lambda self: getattr(WORLD, name), lambda self, value: setattr(WORLD, name, value),
                    doc=f"Shared: WORLD.{name}")


@dataclass
class TripState:
    start_date: str = field(default_factory=lambda: default_dates()[0])
    end_date: str = field(default_factory=lambda: default_dates()[1])
    from_city: str = "karachi"
    to_city: str = ""
    adults: int = 2
    children_under_10: int = 1
    # Multi-destination trip plan: From -> To -> stops... -> back to From.
    # To is the first destination; "stops" are the extra ones in order.
    stops: list = field(default_factory=list)          # [{"city": "gilgit", "nights": 2}, ...]
    to_nights: int = 2                                  # nights at To when the trip has extra stops
    active_stop: int = 0                                # stop shown in Search results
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
    guest: bool = False                                # True while not signed in (set by the session store)
    profile: dict = field(default_factory=lambda: dict(GUEST_PROFILE))   # name / email / phone of the account
    calendar_synced: bool = False
    calendar_synced_at: str = ""
    share_token: str = ""
    invites: list = field(default_factory=list)
    last_home: str = "minimal"

    active_role: str = "customer"                      # side last looked at: customer / restaurant / hotel

    # ----- Owner -> traveller updates --------------------------------------
    payments: list = field(default_factory=list)            # traveller's charges, newest first (mock, no real money)
    traveller_updates: list = field(default_factory=list)   # newest first: {id, text, tone, link, read}
    helpful_votes: set = field(default_factory=set)         # review ids this traveller marked helpful

    # Who this state belongs to: "u:<user id>", "s:<session id>" (guest), or a one-off id.
    # Bookings and reviews store it so owner answers reach the right traveller.
    owner_key: str = field(default_factory=lambda: "t:" + uuid.uuid4().hex[:10], compare=False)

    # ----- The shared restaurant + hotel + reviews (World), under the same names as before -----
    restaurant_profile = _shared("restaurant_profile")
    operating_hours = _shared("operating_hours")
    recent_orders = _shared("recent_orders")
    current_bookings = _shared("current_bookings")
    menu_items = _shared("menu_items")
    popular_dishes = _shared("popular_dishes")
    active_offers = _shared("active_offers")
    active_promotions = _shared("active_promotions")
    booking_notification_visible = _shared("booking_notification_visible")
    booking_notification_id = _shared("booking_notification_id")
    hotel_profile = _shared("hotel_profile")
    hotel_rooms = _shared("hotel_rooms")
    room_rates = _shared("room_rates")
    daily_rates = _shared("daily_rates")
    hotel_bookings = _shared("hotel_bookings")
    hotel_rate_date = _shared("hotel_rate_date")
    user_reviews = _shared("user_reviews")
    review_replies = _shared("review_replies")
    outbox = _shared("outbox")
    owner_inbox = _shared("owner_inbox")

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

    # ----- multi-destination trip plan --------------------------------------
    def is_multi(self):
        return bool(self.to_city and self.stops)

    def plan(self):
        """Every destination with its dates: [{index, city, from, start, end, nights}]."""
        if not self.to_city:
            return []
        if not self.stops:
            return [{"index": 0, "city": self.to_city, "from": self.from_city, "start": self.start_date,
                     "end": self.end_date, "nights": self.nights()}]
        out, day, prev = [], parse_date(self.start_date), self.from_city
        for i, s in enumerate([{"city": self.to_city, "nights": self.to_nights}] + self.stops):
            end = day + dt.timedelta(days=s["nights"])
            out.append({"index": i, "city": s["city"], "from": prev, "start": day.isoformat(),
                        "end": end.isoformat(), "nights": s["nights"]})
            prev, day = s["city"], end
        return out

    def plan_cities(self):
        return [p["city"] for p in self.plan()]

    def stop_for_city(self, city_id):
        return next((p for p in self.plan() if p["city"] == city_id), None)

    def dates_for_city(self, city_id):
        """A stop's own dates when the city is on the plan, otherwise the trip dates."""
        stop = self.stop_for_city(city_id) if self.is_multi() else None
        return (stop["start"], stop["end"]) if stop else (self.start_date, self.end_date)

    def current_stop(self):
        plan = self.plan()
        if not plan:
            return None
        self.active_stop = min(max(0, self.active_stop), len(plan) - 1)
        return plan[self.active_stop]

    def _set_plan(self, items):
        """items = full ordered list [{"city", "nights"}]; first becomes To."""
        self.to_city, self.to_nights = items[0]["city"], items[0]["nights"]
        self.stops = [dict(s) for s in items[1:]]
        if self.stops:
            self.end_date = self.plan()[-1]["end"]
        else:
            self.end_date = (parse_date(self.start_date) + dt.timedelta(days=self.to_nights)).isoformat()
        self.active_stop = min(self.active_stop, len(items) - 1)
        self.sync_plan_blocks()

    def _plan_items(self):
        first_nights = self.to_nights if self.stops else max(STOP_NIGHTS[0], min(STOP_NIGHTS[1], self.nights() or 1))
        return [{"city": self.to_city, "nights": first_nights}] + [dict(s) for s in self.stops]

    def plan_add_stop(self, city_id, nights=2):
        if not self.to_city:
            return "Choose your first destination (To) before adding stops."
        if city_id not in CITIES:
            return "Pick a city from the list."
        if city_id == self.from_city:
            return f"{CITIES[city_id]['name']} is where you start. The trip returns there at the end."
        items = self._plan_items()
        if city_id in [s["city"] for s in items]:
            return f"{CITIES[city_id]['name']} is already on your trip plan."
        if len(items) >= MAX_DESTINATIONS:
            return f"A trip plan can have up to {MAX_DESTINATIONS} destinations."
        items.append({"city": city_id, "nights": max(STOP_NIGHTS[0], min(STOP_NIGHTS[1], int(nights)))})
        self._set_plan(items)
        return None

    def plan_set_from(self, city_id):
        """Change where the trip starts (and returns to). Legs and fares follow."""
        if city_id not in CITIES:
            return "Pick a city from the list."
        if city_id == self.from_city:
            return None
        if city_id in self.plan_cities():
            return f"{CITIES[city_id]['name']} is a destination on your trip plan. Remove it first, or pick another start."
        self.from_city = city_id
        self.sync_plan_blocks()
        return None

    def plan_remove_stop(self, index):
        items = self._plan_items()
        if not 0 <= index < len(items):
            return "Unknown stop."
        if len(items) == 1:
            return "Your trip needs at least one destination. Change To instead."
        items.pop(index)
        self._set_plan(items)
        return None

    def plan_move_stop(self, index, delta):
        items = self._plan_items()
        j = index + delta
        if not (0 <= index < len(items) and 0 <= j < len(items)):
            return "That stop can't move further."
        items[index], items[j] = items[j], items[index]
        if self.active_stop in (index, j):
            self.active_stop = j if self.active_stop == index else index
        self._set_plan(items)
        return None

    def plan_set_nights(self, index, nights):
        items = self._plan_items()
        if not 0 <= index < len(items):
            return "Unknown stop."
        if not STOP_NIGHTS[0] <= nights <= STOP_NIGHTS[1]:
            return f"Nights per stop must be between {STOP_NIGHTS[0]} and {STOP_NIGHTS[1]}."
        if len(items) == 1:
            return "Use the trip dates to change the length of a single-destination trip."
        items[index]["nights"] = nights
        self._set_plan(items)
        return None

    def after_trip_change(self, old_start, old_end):
        """Keep the plan consistent when the trip form changes dates / cities."""
        if not self.is_multi():
            self.sync_plan_blocks()
            return None
        if self.from_city in [s["city"] for s in self.stops]:
            return "From can't also be a stop on your trip plan."
        if self.to_city in [s["city"] for s in self.stops]:
            return "That city is already a later stop on your trip plan."
        if self.end_date != old_end and self.start_date == old_start:
            # Return date moved: the last stop absorbs the change
            last = self.plan()[-1]
            nights = (parse_date(self.end_date) - parse_date(last["start"])).days
            if nights < STOP_NIGHTS[0]:
                return f"The return date must leave at least one night in {CITIES[last['city']]['name']}."
            self.stops[-1]["nights"] = min(STOP_NIGHTS[1], nights)
        self.end_date = self.plan()[-1]["end"]
        self.sync_plan_blocks()
        return None

    def sync_plan_blocks(self):
        """
        Itinerary <- trip plan. One city block per stop (source "plan") and one
        travel block per leg (source "plan-leg"), including the leg home.
        Blocks you already filled keep their stay, sights, dining and notes; a
        stop that is removed only loses its block when nothing was added to it.
        """
        plan = self.plan() if self.is_multi() else []
        keep = set()
        for p in plan:
            city = CITIES[p["city"]]
            block = next((b for b in self.blocks if b.get("source") == "plan" and b["city"] == p["city"]), None)
            if block is None:
                block = {"id": new_id("b"), "kind": "plan", "city": p["city"], "leg": city["short"],
                         "title": city["name"], "stay": None, "events": [], "sights": [], "dining": [],
                         "notes": "", "offline": False, "source": "plan"}
                self.blocks.append(block)
            block["start"], block["end"] = p["start"], p["end"]
            if block["stay"]:
                block["stay"]["nights"] = p["nights"]
            for e in block["events"]:
                if e["kind"] == "checkin":
                    e["date"] = p["start"]
                elif e["kind"] == "checkout":
                    e["date"] = p["end"]
            keep.add(block["id"])
        legs = [(p["from"], p["city"], p["start"]) for p in plan]
        if plan and self.from_city:
            legs.append((plan[-1]["city"], self.from_city, plan[-1]["end"]))
        for a_id, b_id, when in legs:
            if not a_id:
                continue
            a, b = CITIES[a_id], CITIES[b_id]
            block = next((x for x in self.blocks if x.get("source") == "plan-leg"
                          and x.get("leg_key") == f"{a_id}>{b_id}"), None)
            if block is None:
                block = {"id": new_id("b"), "kind": "transit", "city": b_id, "leg": f"{a['short']} - {b['short']}",
                         "title": f"Travel · {a['name']} → {b['name']}", "stay": None, "sights": [], "dining": [],
                         "offline": False, "source": "plan-leg", "leg_key": f"{a_id}>{b_id}",
                         "notes": "Pick transport in Search → Fares for this stop.",
                         "events": [{"id": new_id("e"), "date": when, "time": "", "kind": "transit",
                                     "text": f"Travel {a['name']} → {b['name']} (transport not chosen yet)"}]}
                self.blocks.append(block)
            block["start"] = block["end"] = when
            for e in block["events"]:
                e["date"] = when
            keep.add(block["id"])
        cleaned = []
        for b in self.blocks:
            if b["id"] in keep or b.get("source") not in ("plan", "plan-leg"):
                cleaned.append(b)
            elif b.get("source") == "plan" and (b["stay"] or b.get("replaced_stays") or b["events"] or b["sights"]
                                                or b["dining"] or b["notes"]):
                b["source"] = "search"          # stop removed, but keep what the traveller added
                cleaned.append(b)
        self.saved_itinerary["blocks"] = cleaned
        self._sort_blocks()

    def set_leg_fare(self, a_id, b_id, option, one_way_total):
        """Fare 'Add' on a multi-stop trip: fills in the travel block for that leg."""
        block = next((x for x in self.blocks if x.get("source") == "plan-leg" and x.get("leg_key") == f"{a_id}>{b_id}"), None)
        if block is None:
            return None
        a, b = CITIES[a_id], CITIES[b_id]
        block["title"] = f"{option['mode_label']} · {a['name']} → {b['name']}"
        block["events"] = [{"id": new_id("e"), "date": block["start"], "time": option.get("depart", "09:00"),
                            "kind": "transit", "text": f"{option['carrier']} ({option['mode_label']}) {a['code']} → {b['code']}"}]
        block["notes"] = f"Estimated one-way total PKR {one_way_total:,} for the group."
        block["fare_cost"] = one_way_total          # what this leg costs, for the trip budget (budget.py)
        return block

    def block_for_date(self, date_str):
        """Prefer a stay/plan block over a transit block when both cover the date."""
        hits = [b for b in self.blocks if b["start"] <= date_str <= b["end"]]
        hits.sort(key=lambda b: b["kind"] == "transit")
        return hits[0] if hits else None

    def quick_added_ids(self):
        """Trending cards whose + put them in the itinerary (shown as ✓)."""
        return {t for b in self.blocks for t in b.get("trending", [])}

    def trending_block(self, trending_id):
        return next((b for b in self.blocks if trending_id in b.get("trending", [])), None)

    def item_count(self):
        return len(self.blocks)

    def find_block(self, block_id):
        return next((b for b in self.blocks if b["id"] == block_id), None)

    # ----- itinerary mutations ---------------------------------------------
    def _sort_blocks(self):
        self.blocks.sort(key=lambda b: (b["start"], b["kind"] != "transit", b["end"]))

    def ensure_city_block(self, city_id, start=None, end=None, source="search"):
        """Return the block for city_id that overlaps the trip dates, creating it if needed."""
        stop_start, stop_end = self.dates_for_city(city_id)
        start = start or stop_start
        end = end or stop_end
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
        """'+' on a destination card: add that destination for the chosen dates.
        The card is linked to the block by block["trending"] (the block's own
        "source" is left alone, so trip-plan stops stay plan stops)."""
        dest = trending_by_id().get(trending_id)
        if not dest:
            return None, "Unknown destination"
        if trending_id in self.quick_added_ids():
            return None, f"{dest['label']} is already in your itinerary"
        block, created = self.ensure_city_block(dest["city"])
        if block.pop("pending_removal", None):
            block["notes"] = ""                # ticked again while a cancellation is still waiting
        auto_note = f"Added from Trending ({dest['landmark']})."
        # Remember what the + itself added, so un-ticking can tell it apart from later additions.
        block.setdefault("quick_add", {})[trending_id] = {
            "created": created, "added_sight": dest["landmark"] not in block["sights"],
            "note": auto_note if not block["notes"] else None}
        block.setdefault("trending", []).append(trending_id)
        block["notes"] = block["notes"] or auto_note
        if dest["landmark"] not in block["sights"]:
            block["sights"].append(dest["landmark"])
        return block, None

    # ----- un-ticking a card (remove destination) ---------------------------
    def owner_booking_for(self, item):
        """The hotel / restaurant booking behind an itinerary stay or event, if any."""
        booking_id = item.get("booking_id") if item else None
        if not booking_id:
            return None, None
        if booking_id.startswith("hb"):
            return "hotel", self.find_hotel_booking(booking_id)
        return "restaurant", self.find_booking(booking_id)

    def _cancel_line(self, kind, booking):
        """'Margalla View Hotel: stay in Rm 104, 05 Dec–07 Dec (confirmed)'"""
        state_text = {"Pending": "waiting for their answer", "Confirmed": "confirmed",
                      CANCEL_REQUESTED: "cancellation already requested"}[booking["status"]]
        if kind == "hotel":
            start, end = hs.booking_dates(booking)
            return (f"{self.hotel_profile['name']}: stay in Rm {booking['room']}, "
                    f"{start.strftime('%d %b')}–{end.strftime('%d %b')} ({state_text})")
        when = f"{parse_date(booking['date']).strftime('%a %d %b')}, {rs.ampm(booking['time'])}"
        return f"{self.restaurant_profile['name']}: table for {booking['party']} on {when} ({state_text})"

    def removal_preview(self, block, trending_id=None):
        """
        What un-ticking a card (trending_id) or the trash icon (no trending_id) would do. Split into:
          cancel  - owner bookings (Pending / Confirmed) that need the owner to approve a cancellation
          remove  - everything else planned there that goes straight away
        Only the landmark and note the + added itself are left out (removing them needs no confirmation).
        """
        dest = trending_by_id()[trending_id] if trending_id else None
        info = (block.get("quick_add", {}).get(trending_id, {"added_sight": True, "note": None})
                if trending_id else {"added_sight": False, "note": None})
        cancel, remove = [], []
        stay = block["stay"]
        for item in self.stays_of(block):
            kind, booking = self.owner_booking_for(item)
            if booking and booking["status"] in LIVE_BOOKING:
                cancel.append(self._cancel_line(kind, booking))
            else:
                remove.append(f"Stay: {item['name']} ({item['status']})")
        for e in block["events"]:
            kind, booking = self.owner_booking_for(e)
            if booking and booking["status"] in LIVE_BOOKING:
                cancel.append(self._cancel_line(kind, booking))
            elif stay and e["kind"] in ("checkin", "checkout"):
                continue                                  # part of the stay above
            else:
                remove.append(f"{parse_date(e['date']).strftime('%d %b')}{' ' + e['time'] if e['time'] else ''}: {e['text']}")
        landmark = dest["landmark"] if dest and info.get("added_sight") else None
        sights = [x for x in block["sights"] if x != landmark]
        if sights:
            remove.append("Sightseeing: " + ", ".join(sights))
        # A booked table already appears under cancel; don't list its restaurant twice.
        booked_here = self.restaurant_profile["name"] if any(
            c.startswith(self.restaurant_profile["name"] + ":") for c in cancel) else None
        dining = [d for d in block["dining"] if d != booked_here]
        if dining:
            remove.append("Dining: " + ", ".join(dining))
        if block["notes"] and block["notes"] != info.get("note") and not block.get("pending_removal"):
            remove.append("Your notes")
        return {"title": block["title"], "block_id": block["id"],
                "dates": f"{parse_date(block['start']).strftime('%d %b')}–{parse_date(block['end']).strftime('%d %b')}",
                "cancel": cancel, "remove": remove, "plan_stop": block.get("source") == "plan",
                "needs_confirm": bool(cancel or remove)}

    def quick_remove(self, trending_id, confirm=False):
        """
        Un-ticking a card's ✓ removes that destination from the itinerary.
        - confirm=False always returns a preview first, so the traveller can
          Remove, Edit booking instead or Keep <city> (even when only what the
          + added is there; the sheet then says nothing else is planned).
        - confirm=True:
          everything goes, except live owner bookings, which are sent to the
          hotel / restaurant as cancellation requests and stay in the itinerary
          as "Cancellation requested" until the owner answers.
        Returns (result, error); result has "preview" and, once done, "requests".
        """
        dest = trending_by_id().get(trending_id)
        if not dest:
            return None, "Unknown destination"
        block = self.trending_block(trending_id)
        if block is None:
            return None, f"{dest['label']} is not in your itinerary"
        preview = self.removal_preview(block, trending_id)
        others = [t for t in block["trending"] if t != trending_id]
        if not confirm and not others:                 # always ask before removing a destination
            return {"preview": preview, "done": False}, None

        info = block.get("quick_add", {}).pop(trending_id, {"added_sight": True, "note": None})
        block["trending"] = others
        if not block["trending"]:
            block.pop("trending", None)
            block.pop("quick_add", None)
        if info.get("added_sight") and dest["landmark"] in block["sights"]:
            block["sights"].remove(dest["landmark"])
        if info.get("note") and block["notes"] == info["note"]:
            block["notes"] = ""
        requests = []
        if not others:
            requests = self._clear_block_for_removal(block)
        return {"preview": preview, "done": True, "requests": requests,
                "kept": self.find_block(block["id"]) is not None}, None

    def delete_block(self, block_id, confirm=False):
        """
        Trash icon in the itinerary's Edit mode. Always previews first (the same
        Remove / Keep sheet as un-ticking a card). Confirmed: like un-ticking, live
        owner bookings become cancellation requests and stay until the owner answers;
        everything else goes, and so does the block once nothing is waiting.
        """
        block = self.find_block(block_id)
        if block is None:
            return None, "That block is no longer in your itinerary. Refresh the page."
        preview = self.removal_preview(block)
        if not confirm:
            return {"preview": preview, "done": False}, None
        block.pop("trending", None)                       # its Trending card (if any) is un-ticked
        block.pop("quick_add", None)
        requests = self._clear_block_for_removal(block, keep_plan_stop=False)
        return {"preview": preview, "done": True, "requests": requests,
                "kept": self.find_block(block_id) is not None}, None

    def _clear_block_for_removal(self, block, keep_plan_stop=True):
        """Empties a block the traveller removed. Live owner bookings become cancellation
        requests and are kept (with their check-in/out) until the owner answers."""
        requests = []
        keep_ids = set()
        for item in self.stays_of(block) + block["events"]:
            kind, booking = self.owner_booking_for(item)
            if not booking:
                continue
            if booking["status"] in ("Pending", "Confirmed"):
                self.request_owner_cancellation(kind, booking)
                requests.append(kind)
            if booking["status"] == CANCEL_REQUESTED:
                keep_ids.add(booking["id"])
                item["status"] = "Cancellation requested"
        stay_kept = bool(block["stay"]) and block["stay"].get("booking_id") in keep_ids
        if not stay_kept:
            block["stay"] = None
            if block["kind"] == "stay":
                block["kind"] = "plan"
        block["events"] = [e for e in block["events"] if e.get("booking_id") in keep_ids
                           or (stay_kept and e["kind"] in ("checkin", "checkout"))]
        replaced = [s for s in block.get("replaced_stays", []) if s.get("booking_id") in keep_ids]
        if replaced:
            block["replaced_stays"] = replaced
        else:
            block.pop("replaced_stays", None)
        block["sights"], block["dining"] = [], []
        if keep_ids:
            block["pending_removal"] = True
            block["notes"] = ("Removed from your trip. The booking below stays here until the owner "
                              "approves the cancellation.")
        else:
            block["notes"] = ""
            if block.get("source") != "plan" or not keep_plan_stop:
                self.remove_block(block["id"])            # un-ticking keeps a trip-plan stop's (empty) block
        return requests

    # ----- replacing a stay that has a live hotel booking (Save / Pre-book another) ----
    @staticmethod
    def stays_of(block):
        """The stop's stay plus any replaced stays still waiting for the hotel to cancel."""
        return ([block["stay"]] if block["stay"] else []) + block.get("replaced_stays", [])

    def find_city_block(self, city_id):
        """The block a stay for city_id would go into (like ensure_city_block, without creating one)."""
        start, end = self.dates_for_city(city_id)
        return next((b for b in self.blocks if b["city"] == city_id and b["kind"] != "transit"
                     and not (b["end"] < start or b["start"] > end)), None)

    def stay_conflict(self, stay_id):
        """
        Saving or pre-booking stay_id would replace the stop's current stay. When that stay is
        linked to a live hotel booking, returns what the traveller must decide about, else None:
          same      - it's the same hotel (already requested / booked: don't book twice)
          line      - 'Margalla View Hotel: stay in Rm 101, 04 Dec–07 Dec (confirmed)'
          requested - True when the owner must be asked (Pending / Confirmed)
        """
        stay = all_stays().get(stay_id)
        block = self.find_city_block(stay["city"]) if stay else None
        if not block or not block["stay"]:
            return None
        kind, booking = self.owner_booking_for(block["stay"])
        if not booking or booking["status"] not in LIVE_BOOKING:
            return None
        return {"block": block, "same": block["stay"]["id"] == stay_id, "current": block["stay"]["name"],
                "status": block["stay"]["status"], "line": self._cancel_line(kind, booking),
                "requested": booking["status"] in ("Pending", "Confirmed"), "title": block["title"]}

    def replace_live_stay(self, block):
        """Traveller confirmed 'Replace & request cancellation': the old stay moves aside as
        'Cancellation requested' (the hotel is asked) and the stop is free for the new stay."""
        stay = block["stay"]
        kind, booking = self.owner_booking_for(stay)
        requested = False
        if booking and booking["status"] in ("Pending", "Confirmed"):
            self.request_owner_cancellation(kind, booking)
            requested = True
        stay["status"] = "Cancellation requested"
        block.setdefault("replaced_stays", []).append(stay)
        block["stay"] = None
        block["events"] = [e for e in block["events"] if e["kind"] not in ("checkin", "checkout")]
        return requested

    # ----- cancellation requests (traveller -> owner -> traveller) ----------
    def request_owner_cancellation(self, kind, booking):
        booking["cancel_prev"] = booking["status"]
        booking["status"] = CANCEL_REQUESTED
        self.message_about(kind, booking, "cancel_requested")
        if kind == "restaurant":
            self.booking_notification_id = booking["id"]     # raise the owner's live alert again
            self.booking_notification_visible = True

    def _drop_cancelled_item(self, booking_id):
        """Owner approved: take the stay / table out of the traveller's itinerary."""
        for block in self.blocks:
            replaced = block.get("replaced_stays", [])
            if block["stay"] and block["stay"].get("booking_id") == booking_id:
                block["stay"] = None
                block["events"] = [e for e in block["events"] if e["kind"] not in ("checkin", "checkout")]
                if block["kind"] == "stay":
                    block["kind"] = "plan"
            elif any(s.get("booking_id") == booking_id for s in replaced):
                block["replaced_stays"] = [s for s in replaced if s.get("booking_id") != booking_id]
                if not block["replaced_stays"]:
                    block.pop("replaced_stays")
            else:
                before = len(block["events"])
                block["events"] = [e for e in block["events"] if e.get("booking_id") != booking_id]
                if len(block["events"]) == before:
                    continue
            if block.get("pending_removal") and not (block["stay"] or block["events"] or block.get("replaced_stays")):
                block.pop("pending_removal")
                block["notes"] = ""
                if block.get("source") != "plan" and not block.get("trending"):
                    self.remove_block(block["id"])
            return block
        return None

    def _restore_after_kept(self, booking_id, status_text):
        """Owner kept the booking: show its real status again."""
        block = self.set_itinerary_status(booking_id, status_text)
        for stay in (block or {}).get("replaced_stays", []):
            if stay.get("booking_id") == booking_id:
                stay["kept"] = True       # shown as: the hotel kept it, so this stop has two stays
        if block and block.get("pending_removal"):
            block["notes"] = ("You removed this destination, but the owner kept this booking. "
                              "Contact them, or add the destination again.")
        return block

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
        for i, (when, a, b) in enumerate(((self.start_date, f_city, t_city), (self.end_date, t_city, f_city))):
            block = {
                "id": new_id("b"), "kind": "transit", "city": self.to_city,
                "leg": f"{a['short']} - {b['short']}", "start": when, "end": when,
                "title": f"{option['mode_label']} · {a['name']} → {b['name']}", "stay": None,
                "events": [{"id": new_id("e"), "date": when, "time": option.get("depart", "09:00"),
                            "kind": "transit", "text": f"{option['carrier']} ({option['mode_label']}) {a['code']} → {b['code']}"}],
                "sights": [], "dining": [], "offline": False, "source": "fare",
                "notes": f"Estimated two-way total PKR {option['total']:,} for the group.",
            }
            if i == 0:   # the two-way price is counted once, on the outbound block (budget.py)
                block.update(fare_cost=option["total"], fare_leg=f"{self.from_city}>{self.to_city}")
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
        """Returns "removed", "requested" (a booked table: the owner must approve) or "waiting"."""
        b = self.find_block(block_id)
        if not b:
            return "removed"
        event = next((e for e in b["events"] if e["id"] == event_id), None)
        if event is None:
            return "removed"
        kind, booking = self.owner_booking_for(event)
        if booking and booking["status"] in ("Pending", "Confirmed"):
            self.request_owner_cancellation(kind, booking)
            event["status"] = "Cancellation requested"
            return "requested"
        if booking and booking["status"] == CANCEL_REQUESTED:
            return "waiting"
        b["events"] = [e for e in b["events"] if e["id"] != event_id]
        return "removed"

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
                self.message_about("restaurant", b, "confirmed")
                self.tell_traveller_about_table(b)
                changed += 1
        return changed

    def set_booking_status(self, booking_id, status):
        booking = self.find_booking(booking_id)
        if booking:
            previous = booking["status"]
            booking["status"] = status
            if status != previous and status in ("Confirmed", "Declined"):
                self.message_about("restaurant", booking, status.lower())
            if status == "Pending" and previous != "Pending":
                self.tell_traveller_table_reopened(booking)
            else:
                self.tell_traveller_about_table(booking)
        return booking

    def tell_traveller_table_reopened(self, booking):
        """Owner moved a traveller's table back to Pending: the itinerary waits again."""
        traveller = self.traveller_for(booking)
        if not traveller or traveller.set_itinerary_status(booking["id"], "Awaiting restaurant") is None:
            return
        when = f"{parse_date(booking['date']).strftime('%a %d %b')}, {rs.ampm(booking['time'])}"
        traveller.notify_traveller(f"{self.restaurant_profile['name']} has not confirmed your table for {booking['party']} "
                              f"on {when} yet. You'll be told when they answer.", "bad")

    def add_booking(self, name, party, phone, date, time, source="App", from_traveller=False):
        """A table booking: added to Current Bookings and raises the live alert on the owner side.
        When the traveller made it in the app, it also goes into their itinerary as
        'Awaiting restaurant' so the owner's answer can be shown there later."""
        booking = {"id": new_id("bk"), "name": name, "party": party, "phone": phone,
                   "date": date, "time": time, "status": "Pending", "source": source,
                   "from_traveller": from_traveller}
        if from_traveller:
            booking["traveller"] = self.owner_key       # the owner's answer is delivered to this traveller
        self.current_bookings.append(booking)
        self.current_bookings.sort(key=lambda b: (b["date"], b["time"]))
        self.message_about("restaurant", booking, "booked")
        self.booking_notification_id = booking["id"]
        self.booking_notification_visible = True
        if from_traveller:
            # Goes into the Karachi block that covers the date (a one-day block is made if there is none)
            block, _ = self.ensure_city_block(self.restaurant_profile["city"], date, date, source="day")
            block["events"].append({"id": new_id("e"), "date": date, "time": time, "kind": "meal",
                                    "text": f"Table for {party} at {self.restaurant_profile['name']}",
                                    "booking_id": booking["id"], "status": "Awaiting restaurant"})
            block["events"].sort(key=lambda e: (e["date"], e["time"] or "99"))
            if self.restaurant_profile["name"] not in block["dining"]:
                block["dining"].append(self.restaurant_profile["name"])
        return booking

    def tell_traveller_about_table(self, booking):
        """Restaurant owner answered: update the traveller's itinerary item and notify them."""
        if not booking.get("from_traveller") or booking["status"] not in ("Confirmed", "Declined"):
            return
        traveller = self.traveller_for(booking)
        status = "Confirmed by restaurant" if booking["status"] == "Confirmed" else "Declined by restaurant"
        if not traveller or traveller.set_itinerary_status(booking["id"], status) is None:
            return
        when = f"{parse_date(booking['date']).strftime('%a %d %b')}, {rs.ampm(booking['time'])}"
        name = self.restaurant_profile["name"]
        if booking["status"] == "Confirmed":
            traveller.notify_traveller(f"{name} confirmed your table for {booking['party']} on {when}.", "good")
        else:
            traveller.notify_traveller(f"{name} couldn't take your table for {booking['party']} on {when}. "
                                  "Try another time or restaurant.", "bad")

    def decide_table_cancellation(self, booking_id, approve):
        """Restaurant owner answers a traveller's request to cancel a table."""
        booking = self.find_booking(booking_id)
        if not booking or booking["status"] != CANCEL_REQUESTED:
            return booking
        prev = booking.pop("cancel_prev", "Confirmed")
        when = f"{parse_date(booking['date']).strftime('%a %d %b')}, {rs.ampm(booking['time'])}"
        name = self.restaurant_profile["name"]
        traveller = self.traveller_for(booking)
        self.message_about("restaurant", booking, "cancelled" if approve else "cancel_refused")
        if approve:
            booking["status"] = "Cancelled"
            if traveller and traveller._drop_cancelled_item(booking_id) is not None:
                traveller.notify_traveller(f"{name} cancelled your table for {booking['party']} on {when}. "
                                      "It has been removed from your itinerary.", "good")
        else:
            booking["status"] = prev
            text = "Confirmed by restaurant" if prev == "Confirmed" else "Awaiting restaurant"
            if traveller and traveller._restore_after_kept(booking_id, text) is not None:
                traveller.notify_traveller(f"{name} could not cancel your table for {booking['party']} on {when}. "
                                      "It is still booked and back in your itinerary.", "bad")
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
            if status != "booked":
                room.pop("paid_at_desk", None)            # check-out / closing ends the walk-in's stay
            if status == "available" and room.pop("stop_sale", False) and room["status"] in hs.OCCUPIED:
                status = "closed"                         # owner stopped selling it: closed once the guest leaves
            room["status"] = status
        return room

    def set_room_sale(self, number, on):
        """Owner's ON/OFF switch on a room that has a guest today: OFF stops selling it for any
        new booking (the current guest stays); it becomes Closed when they check out."""
        room = self.find_room(number)
        if room:
            if on:
                room.pop("stop_sale", None)
            else:
                room["stop_sale"] = True
        return room

    def decide_hotel_booking(self, booking_id, accept):
        booking = self.find_hotel_booking(booking_id)
        if not booking or booking["status"] != "Pending":
            return booking
        booking["status"] = "Confirmed" if accept else "Declined"
        self.message_about("hotel", booking, "confirmed" if accept else "declined")
        room = self.find_room(booking["room"])
        if room and hs.covers_today(booking):
            if accept:
                room["status"] = "booked_online" if booking["source"] == "Online" else "booked"
            elif room["status"] == "held":
                room["status"] = "available"
        self.tell_traveller_about_stay(booking)
        return booking

    def decide_hotel_cancellation(self, booking_id, approve, fee=0):
        """
        Owner answers a traveller's cancellation request: keep the booking, or approve it
        with no charge (fee 0), the full stay (fee = total) or a custom fee. Nothing is
        charged before this (pre-booking is free); a fee becomes a payment the traveller
        pays in the app. Paid fees are not refunded.
        """
        booking = self.find_hotel_booking(booking_id)
        if not booking or booking["status"] != CANCEL_REQUESTED:
            return booking
        prev = booking.pop("cancel_prev", "Confirmed")
        start, end = hs.booking_dates(booking)
        dates = f"{start.strftime('%d %b')}–{end.strftime('%d %b')}"
        name = self.hotel_profile["name"]
        traveller = self.traveller_for(booking)
        if approve:
            booking["status"] = "Cancelled"
            booking["cancel_fee"] = int(fee or 0)
            self.message_about("hotel", booking, "cancelled", fee=booking["cancel_fee"])
            room = self.find_room(booking["room"])
            if room and hs.covers_today(booking) and room["status"] in ("held", "booked_online"):
                room["status"] = "available"
            if booking["cancel_fee"]:
                payment = {"id": new_id("pay"), "booking_id": booking_id, "payee": name,
                           "what": f"Cancellation fee · Rm {booking['room']}, {dates}",
                           "amount": booking["cancel_fee"], "status": "Due",
                           "created": dt.date.today().isoformat(), "paid_on": None, "receipt": None}
                if traveller:
                    traveller.payments.insert(0, payment)   # the guest pays it in their own app
                booking["payment_id"] = payment["id"]
            in_itinerary = traveller is not None and traveller._drop_cancelled_item(booking_id) is not None
            if traveller is not None and in_itinerary and booking["cancel_fee"]:
                traveller.notify_traveller(f"{name} cancelled your stay, Rm {booking['room']}, {dates}, with a "
                                      f"cancellation fee of PKR {booking['cancel_fee']:,}. Pay it under "
                                      "Payments in your itinerary.", "bad")
            elif traveller is not None and in_itinerary:
                traveller.notify_traveller(f"{name} cancelled your stay, Rm {booking['room']}, {dates}, at no charge. "
                                      "It has been removed from your itinerary.", "good")
        else:
            booking["status"] = prev
            self.message_about("hotel", booking, "cancel_refused")
            text = "Confirmed by hotel" if prev == "Confirmed" else "Awaiting hotel"
            if traveller and traveller._restore_after_kept(booking_id, text) is not None:
                traveller.notify_traveller(f"{name} could not cancel your stay, Rm {booking['room']}, {dates}. "
                                      "It is still booked and back in your itinerary.", "bad")
        return booking

    def find_payment(self, payment_id):
        return next((p for p in self.payments if p["id"] == payment_id), None)

    def pay(self, payment_id, method):
        """Mock payment: marks a due charge paid and issues a receipt number. No refunds."""
        payment = self.find_payment(payment_id)
        if not payment or payment["status"] != "Due":
            return payment
        payment.update(status="Paid", method=method, paid_on=dt.date.today().isoformat(),
                       receipt="RC-" + uuid.uuid4().hex[:8].upper())
        booking = self.find_hotel_booking(payment["booking_id"])
        if booking:
            booking["fee_paid"] = True
        return payment

    def payments_due(self):
        return [p for p in self.payments if p["status"] == "Due"]

    def mark_paid_at_desk(self, booking_id):
        """Walk-in / phone bookings pay at the hotel (cash or cheque); the owner records it."""
        booking = self.find_hotel_booking(booking_id)
        if booking:
            booking["paid_at_desk"] = True
        return booking

    def mark_room_paid_at_desk(self, number):
        room = self.find_room(number)
        if room:
            room["paid_at_desk"] = True
        return room

    def tell_traveller_about_stay(self, booking):
        """Hotel owner answered: update the traveller's itinerary stay and notify them."""
        status = "Confirmed by hotel" if booking["status"] == "Confirmed" else "Declined by hotel"
        traveller = self.traveller_for(booking)
        if not traveller or traveller.set_itinerary_status(booking["id"], status) is None:
            return                              # sample bookings have no traveller in the app
        start, end = hs.booking_dates(booking)
        dates = f"{start.strftime('%d %b')}–{end.strftime('%d %b')}"
        name = self.hotel_profile["name"]
        if booking["status"] == "Confirmed":
            traveller.notify_traveller(f"{name} confirmed your stay, Rm {booking['room']}, {dates}.", "good")
        else:
            traveller.notify_traveller(f"{name} couldn't confirm your stay for {dates}. "
                                  "Pick another hotel in Search → Stays.", "bad")

    # ======================================================================
    # Owner -> traveller updates
    # ======================================================================
    def set_itinerary_status(self, booking_id, status):
        """Finds the itinerary stay or event linked to an owner booking and sets its status."""
        for block in self.blocks:
            for stay in self.stays_of(block):
                if stay.get("booking_id") == booking_id:
                    stay["status"] = status
                    return block
            for event in block["events"]:
                if event.get("booking_id") == booking_id:
                    event["status"] = status
                    return block
        return None

    def traveller_for(self, booking):
        """The TripState of the traveller who made an owner booking (None for sample / phone bookings)."""
        key = booking.get("traveller")
        if not key:
            return None
        if key == self.owner_key:
            return self
        traveller = state_for_key(key)
        if traveller is not None:
            _TOUCHED.add(key)                    # saved after the request (db) if it's an account
        return traveller

    def notify_traveller(self, text, tone):
        self.traveller_updates.insert(0, {"id": new_id("n"), "text": text, "tone": tone, "read": False,
                                          "at": dt.datetime.now().strftime("%d %b, %H:%M")})

    def notify_owner(self, kind, text, tone="info"):
        """In-app notification for the restaurant / hotel owner (their bell)."""
        inbox = self.owner_inbox.setdefault(kind, [])
        inbox.insert(0, {"id": new_id("n"), "text": text, "tone": tone, "read": False,
                         "at": dt.datetime.now().strftime("%d %b, %H:%M")})
        del inbox[200:]

    def notifications_for(self, role):
        """The bell's list: the owner's inbox, or this traveller's updates."""
        return self.owner_inbox.get(role, []) if role in ("restaurant", "hotel") else self.traveller_updates

    def mark_notifications_read(self, role):
        for n in self.notifications_for(role):
            n["read"] = True

    def unread_updates(self):
        """Unread owner answers for the banner. The traveller's own "request sent" confirmations
        (tone "info") are only in the bell, so the banner stays about what the owners decided."""
        return [n for n in self.traveller_updates if not n["read"] and n["tone"] != "info"]

    def owner_answers(self):
        return [n for n in self.traveller_updates if n["tone"] != "info"]

    def mark_updates_read(self, update_id=None):
        for n in self.traveller_updates:
            if update_id is None or n["id"] == update_id:
                n["read"] = True

    def add_hotel_booking(self, guest, phone, type_id, start_iso, nights, source="Online"):
        """Traveller pre-booked Margalla View Hotel from Customer -> Stays."""
        start = dt.date.fromisoformat(start_iso)
        rooms = hs.free_rooms(self, type_id, start, start + dt.timedelta(days=nights))
        if not rooms:
            return None
        room = rooms[0]
        booking = {"id": new_id("hb"), "guest": guest, "room": room["number"], "type": type_id,
                   "start": start_iso, "nights": nights, "phone": phone, "status": "Pending", "source": source}
        if source == "Online":
            booking["traveller"] = self.owner_key        # the hotel's answer is delivered to this traveller
        self.hotel_bookings.insert(0, booking)
        if hs.covers_today(booking):
            room["status"] = "held"
        self.message_about("hotel", booking, "booked")
        return booking

    # ======================================================================
    # WhatsApp + email to the customer and the restaurant / hotel (notifier.py)
    # ======================================================================
    def business_contact(self, kind):
        """The restaurant's / hotel's name, WhatsApp mobile and email (sample values fill gaps
        in a world saved before these fields existed)."""
        base, live = (RESTAURANT_PROFILE, self.restaurant_profile) if kind == "restaurant" else (HOTEL_PROFILE, self.hotel_profile)
        profile = {**base, **live}
        return {"name": profile["name"], "phone": profile.get("whatsapp") or profile.get("phone", ""),
                "email": profile.get("email", "")}

    def customer_contact(self, booking):
        """The guest's mobile (from the booking) and, for an app booking, their account email."""
        traveller = self.traveller_for(booking)
        email = traveller.profile.get("email", "") if traveller is not None else ""
        return {"name": booking.get("name") or booking.get("guest") or "Guest",
                "phone": booking.get("phone", ""), "email": email}

    def message_about(self, kind, booking, event, fee=0):
        """Booking / cancellation news by WhatsApp and email (see notifier.EVENTS)."""
        if kind == "restaurant":
            when = f"{parse_date(booking['date']).strftime('%a %d %b')}, {rs.ampm(booking['time'])}"
            what = f"table for {booking['party']} on {when}"
        else:
            start, end = hs.booking_dates(booking)
            what = f"Rm {booking['room']}, {start.strftime('%d %b')}–{end.strftime('%d %b')}"
        business, customer = self.business_contact(kind), self.customer_contact(booking)
        # In the app (the bell): the owner hears about every booking / cancellation event; the
        # traveller about the ones the owners' answers don't already cover (tell_traveller_* / decide_*).
        if event in notifier.TO_BUSINESS:
            tone = "bad" if event in ("cancel_requested", "cancelled") else "info"
            self.notify_owner(kind, notifier.booking_text(event, "business", business, customer, what, fee)[1]
                              .split("\n\n")[0], tone)
        traveller = self.traveller_for(booking) if event in ("booked", "cancel_requested") else None
        if traveller is not None:
            traveller.notify_traveller({
                "booked": f"Booking request sent to {business['name']}: {what}. You'll be told when they answer.",
                "cancel_requested": f"Cancellation request sent to {business['name']}: {what}. "
                                    "You'll be told when they answer."}[event], "info")
        # And by WhatsApp + email, on every channel available
        return notifier.booking_event(self.outbox, event, kind, business, customer, what, fee,
                                      booking.get("traveller", ""))


assert all(isinstance(getattr(TripState, n, None), property) for n in WORLD_FIELDS), "every World field needs _shared()"

TRIP_FIELDS = tuple(f.name for f in dataclasses.fields(TripState) if f.name != "owner_key")


def trip_to_dict(state):
    data = {name: copy.deepcopy(getattr(state, name)) for name in TRIP_FIELDS}
    data["helpful_votes"] = sorted(state.helpful_votes)
    return data


def trip_from_dict(data):
    state = TripState(**{k: v for k, v in data.items() if k in TRIP_FIELDS})
    state.helpful_votes = set(state.helpful_votes)
    state.rec_history = [tuple(x) for x in state.rec_history]
    return state


# ---------------------------------------------------------------------------
# Shared world
# ---------------------------------------------------------------------------
def load_world():
    """Start-up: the shared restaurant / hotel from SQLite (first start: the sample data)."""
    global WORLD
    data = db.load_world()
    WORLD = World.from_dict(data) if data else World()
    if not data:
        db.save_world(WORLD.to_dict())


def save_world():
    db.save_world(WORLD.to_dict())


def reset_world():
    """Demo reset: the restaurant and hotel go back to the sample data."""
    global WORLD
    WORLD = World()
    save_world()


# ---------------------------------------------------------------------------
# Traveller states: guests in memory (by session id), accounts saved in SQLite
# ---------------------------------------------------------------------------
_GUESTS = {}        # session id -> TripState
_USERS = {}         # user id -> TripState (loaded from / saved to db.trips)
_SHARE_TOKENS = {}  # share token -> state key
_INVITE_TOKENS = {} # invite token -> state key of the trip owner
_TOUCHED = set()    # keys of states changed by someone else's request (an owner's answer)


def _new_guest_state(sid, empty=False):
    state = TripState(guest=True, owner_key=f"s:{sid}")
    if empty:
        state.saved_itinerary = empty_itinerary()
        state.selected_date = state.start_date
    return state


def get_state(sid):
    """A guest's state (not signed in), kept in memory for this browser session."""
    if sid not in _GUESTS:
        _GUESTS[sid] = _new_guest_state(sid)
    return _GUESTS[sid]


def reset_state(sid, empty=False):
    _GUESTS[sid] = _new_guest_state(sid, empty)
    return _GUESTS[sid]


def _apply_user(state, user):
    """The account's details are the source of truth for the profile."""
    state.guest = False
    state.owner_key = f"u:{user['id']}"
    state.profile = {"name": user["name"], "email": user["email"], "phone": user["phone"],
                     "member_since": (user["created_at"] or "")[:4], "role": user["role"],
                     "google": bool(user.get("google_sub")), "has_password": bool(user.get("password_hash"))}
    return state


def state_for_user(user_id):
    """A signed-in user's state: from memory, else from their saved trip, else None if no trip yet."""
    if user_id in _USERS:
        return _USERS[user_id]
    user = db.find_user(user_id)
    if not user:
        return None
    data = db.load_trip(user_id)
    if data is None:
        return None
    _USERS[user_id] = _apply_user(trip_from_dict(data), user)
    return _USERS[user_id]


def attach_trip(user_id, guest_state=None):
    """
    Sign-in: returns (state, moved). The account's saved trip is used when it has one;
    otherwise the guest's trip (if any) moves into the account, else a fresh trip starts.
    """
    user = db.find_user(user_id)
    existing = state_for_user(user_id)
    if existing is not None and (existing.blocks or guest_state is None):
        return _apply_user(existing, user), False
    if guest_state is not None:
        moved = trip_from_dict(trip_to_dict(guest_state))
        old_key = guest_state.owner_key
    else:
        moved, old_key = TripState(), None
    state = _apply_user(moved, user)
    if old_key:
        _rekey_bookings(old_key, state.owner_key)
    _USERS[user_id] = state
    save_user_state(state)
    return state, guest_state is not None


def _rekey_bookings(old_key, new_key):
    """The guest's bookings and reviews now belong to the account, so owner answers still arrive."""
    for booking in WORLD.hotel_bookings + WORLD.current_bookings:
        if booking.get("traveller") == old_key:
            booking["traveller"] = new_key
    for reviews in WORLD.user_reviews.values():
        for review in reviews:
            if review.get("author") == old_key:
                review["author"] = new_key


def save_user_state(state):
    if state.owner_key.startswith("u:"):
        db.save_trip(int(state.owner_key[2:]), trip_to_dict(state))


def reset_user_state(user_id, empty=False):
    state = _apply_user(TripState(), db.find_user(user_id))
    if empty:
        state.saved_itinerary = empty_itinerary()
        state.selected_date = state.start_date
    _USERS[user_id] = state
    save_user_state(state)
    return state


def state_for_key(key):
    if key.startswith("s:"):
        return _GUESTS.get(key[2:])
    if key.startswith("u:"):
        return state_for_user(int(key[2:]))
    return None


def save_touched():
    """After a request: save every account whose trip someone else's request changed."""
    for key in list(_TOUCHED):
        state = state_for_key(key)
        if state is not None:
            save_user_state(state)
    _TOUCHED.clear()


def forget_all():
    """Tests / demo reset: drop every in-memory state (accounts reload from SQLite)."""
    _GUESTS.clear()
    _USERS.clear()
    _SHARE_TOKENS.clear()
    _INVITE_TOKENS.clear()
    _TOUCHED.clear()


def create_share_token(state):
    if not state.share_token:
        state.share_token = secrets.token_urlsafe(6)
    _SHARE_TOKENS[state.share_token] = state.owner_key
    save_user_state(state)
    return state.share_token


def state_for_token(token):
    key = _SHARE_TOKENS.get(token)
    if key is None:                                  # after a restart: look through saved trips
        for user_id in db.users_with_share_token(token):
            key = f"u:{user_id}"
            _SHARE_TOKENS[token] = key
    state = state_for_key(key) if key else None
    return copy.deepcopy(state) if state is not None and state.share_token == token else None


def state_for_session(sid, uid=None):
    """The trip a browser session sees: the signed-in account's, else the guest's."""
    if uid:
        return state_for_user(uid) or attach_trip(uid)[0]
    return get_state(sid)


# ---------------------------------------------------------------------------
# Family members: an invite with "Can edit" lets another traveller account edit this trip
# ---------------------------------------------------------------------------
def create_invite(state, contact, via, can_edit):
    invite = {"id": uuid.uuid4().hex[:6], "contact": contact, "via": via,
              "role": "Can edit" if can_edit else "Can view", "status": "Pending",
              "token": secrets.token_urlsafe(9)}
    state.invites.append(invite)
    _INVITE_TOKENS[invite["token"]] = state.owner_key
    return invite


def trip_for_invite(token):
    """(owner's TripState, invite) for an invite link, or (None, None)."""
    key = _INVITE_TOKENS.get(token)
    if key is None:                                  # after a restart: look through saved trips
        for user_id in db.users_with_invite_token(token):
            key = _INVITE_TOKENS[token] = f"u:{user_id}"
    state = state_for_key(key) if key else None
    invite = next((i for i in (state.invites if state else []) if i.get("token") == token), None)
    return (state, invite) if invite else (None, None)


def invite_matches(invite, user):
    """The invite is for this account: same email, or same mobile number."""
    if invite["via"] == "email":
        return invite["contact"].strip().lower() == (user["email"] or "").lower()
    digits = lambda p: notifier.whatsapp_number(p) or ""
    return bool(user.get("phone")) and digits(invite["contact"]) == digits(user["phone"])


def accept_invite(state, invite, user):
    first_time = invite.get("member_id") != user["id"]
    invite.update(status="Accepted", member_id=user["id"], member_name=user["name"])
    if first_time:
        state.notify_traveller(f"{user['name']} joined this trip as family ({invite['role'].lower()}).", "good")
        _TOUCHED.add(state.owner_key)


def member_can_edit(state, user_id):
    return any(i.get("member_id") == user_id and i["role"] == "Can edit" for i in state.invites)


def family_trips(user_id):
    """Trips this account can edit as a family member: [(owner user id, owner name)]."""
    trips = []
    for owner_id in db.users_with_member(user_id):
        state = state_for_user(owner_id)
        if state is not None and member_can_edit(state, user_id):
            trips.append((owner_id, state.profile.get("name", "")))
    return trips
