"""
check_app.py
Automated check for the Our Travel Companion prototype.

It uses Flask's built-in test client, so the server does NOT need to be
running and no port is used. Each check prints PASS or FAIL.

Run from the project folder (the one that contains app.py):
    python check_app.py
"""

import datetime as dt
import sys

from app import app

client = app.test_client()
results = []


def check(name, condition, detail=""):
    results.append(condition)
    print(f"{'PASS' if condition else 'FAIL'}  {name}" + (f"  ({detail})" if detail and not condition else ""))


def get(url):
    return client.get(url)


def post(url, data=None):
    response = client.post(url, json=data or {})
    return response.status_code, response.get_json() or {}


today = dt.date.today().isoformat()

# ---------------------------------------------------------------------------
print("\n== Pages load ==")
for url in ["/", "/mega", "/minimal", "/results", "/itinerary", "/flows",
            "/restaurant", "/restaurant/menu", "/hotel", "/hotel?tab=rooms", "/hotel?tab=calendar"]:
    code = get(url).status_code
    check(f"GET {url}", code in (200, 302), f"status {code}")

# ---------------------------------------------------------------------------
print("\n== Traveller: trip inputs ==")
code, body = post("/api/reset", {})
check("Reset sample trip", body.get("ok"))
code, body = post("/api/trip", {"end_date": "2000-01-01"})
check("Return date before start date is rejected", code == 400)
code, body = post("/api/trip", {"from_city": "lahore", "to_city": "lahore"})
check("From = To is rejected", code == 400)
code, body = post("/api/trip", {"from_city": "karachi", "to_city": "lahore", "adults": 2, "children_under_10": 1})
check("Valid trip is saved", body.get("ok"), body.get("error", ""))
code, body = post("/api/destination/select", {"id": "islamabad"})
check("Landmark card fills To", body.get("to_city") == "islamabad")

print("\n== Traveller: itinerary ==")
code, body = post("/api/itinerary/quick-add", {"id": "swat"})
check("Quick-add (+) adds Swat", body.get("ok"))
code, body = post("/api/itinerary/quick-add", {"id": "swat"})
check("Quick-add twice is refused", code == 400)
code, body = post("/api/itinerary/add", {"type": "sight", "id": "isb-faisal"})
check("Add sightseeing from results", body.get("ok") or "already" in body.get("error", ""))
code, body = post("/api/itinerary/day-item", {"date": "2026-08-28", "text": "Lunch", "kind": "meal"})
check("Add item from calendar day", body.get("ok"))
code, body = post("/api/ui", {"key": "edit_mode"})
check("Edit mode toggles", body.get("ok"))
post("/api/ui", {"key": "edit_mode"})
code, body = post("/api/ui", {"key": "accessibility_mode"})
check("Accessibility mode toggles", body.get("ok"))
post("/api/ui", {"key": "accessibility_mode"})

print("\n== Traveller: utility panel ==")
code, body = post("/api/password", {"current": "wrong", "new": "abc", "confirm": "abc"})
check("Wrong current password is rejected", code == 400)
code, body = post("/api/invite", {"contact": "family@example.com", "role": "view"})
check("Invite by email", body.get("ok"))
code, body = post("/api/calendar/sync", {"consent": True})
check("Google Calendar sync", body.get("ok"))
check("Calendar .ics download", get("/api/calendar.ics").data.startswith(b"BEGIN:VCALENDAR"))
code, body = post("/api/share")
check("Share link works", body.get("ok") and get("/share/" + body.get("token", "x")).status_code == 200)

# ---------------------------------------------------------------------------
print("\n== Restaurant owner ==")
hours = [{"day": d, "open": "10:00", "close": "18:00", "closed": False}
         for d in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]]
code, body = post("/api/restaurant/hours", {"hours": hours})
check("Edit operating hours", body.get("ok"), body.get("error", ""))
bad = [dict(h) for h in hours]
bad[0]["open"] = "99:00"
code, body = post("/api/restaurant/hours", {"hours": bad})
check("Invalid hours are rejected", code == 400)
code, body = post("/api/restaurant/bookings/confirm-all")
check("Confirm all bookings", body.get("ok"))
code, body = post("/api/restaurant/promote", {"item_ids": ["rice-biryani"], "days": 3, "audience": "All travellers"})
check("Promote a dish", body.get("ok"), body.get("error", ""))
code, body = post("/api/restaurant/menu/price", {"item_id": "rice-biryani", "tier": 0, "price": 320})
check("Inline price edit", body.get("ok"))
code, body = post("/api/restaurant/menu/price", {"item_id": "rice-biryani", "tier": 0, "price": 1})
check("Too-low price is rejected", code == 400)
code, body = post("/api/restaurant/menu/item-prices", {"item_id": "st-soup", "prices": [260, 600]})
check("Per-item change price", body.get("ok"))
code, body = post("/api/restaurant/menu/bulk-price", {"scope": "selected", "item_ids": ["gravy-manchurian"], "mode": "percent", "value": 10})
check("Menu-level Change Price", body.get("ok"))
code, body = post("/api/restaurant/menu/availability", {"item_id": "drink-shake", "available": False})
check("Mark dish sold out", body.get("ok"))
code, body = post("/api/restaurant/offers", {"title": "Weekend Deal", "percent": 20, "days": 7, "item_ids": ["rice-egg"]})
check("Release Offer", body.get("ok"), body.get("error", ""))
code, body = post("/api/restaurant/notification", {"visible": False})
check("Hide booking notification", body.get("ok") and body.get("visible") is False)

# ---------------------------------------------------------------------------
print("\n== Hotel owner ==")
code, body = post("/api/hotel/rates", {"date": today, "rates": {"standard": 13000, "deluxe": 18500, "suite": 26000}})
check("Apply Rates", body.get("ok"), body.get("error", ""))
code, body = post("/api/hotel/rates", {"date": today, "rates": {"standard": 30000, "deluxe": 18000, "suite": 26000}})
check("Standard above Deluxe is rejected", code == 400)
code, body = post("/api/hotel/rates/reset", {"date": today})
check("Reset rates", body.get("ok"))
code, body = post("/api/hotel/bookings/decide", {"id": "hb-1", "accept": True})
check("Accept a booking alert", body.get("ok"), body.get("error", ""))
code, body = post("/api/hotel/bookings/decide", {"id": "hb-1", "accept": True})
check("Same alert can't be accepted twice", code == 400)
code, body = post("/api/hotel/rooms/status", {"number": 101, "status": "closed"})
check("Switch a free room OFF", body.get("ok"), body.get("error", ""))
code, body = post("/api/hotel/rooms/status", {"number": 103, "status": "closed"})
check("Occupied room can't be closed", code == 400)

# ---------------------------------------------------------------------------
print("\n== Traveller <-> owner links ==")
post("/api/restaurant/view-as-traveller")
page = get("/results?tab=dining").data.decode()
check("Ali's Kitchen shows Book table + offer", "Book table" in page and "Weekend Deal" in page)
code, body = post("/api/restaurant/book", {"name": "Test Guest", "phone": "0300-1234567", "party": 2, "date": today, "time": "03:00"})
check("Booking outside opening hours is rejected", code == 400)
code, body = post("/api/restaurant/book", {"name": "Test Guest", "phone": "0300-1234567", "party": 2, "date": today, "time": "14:00"})
check("Book table from traveller side", body.get("ok"), body.get("error", ""))
check("New booking appears for the restaurant owner", "Test Guest" in get("/restaurant").data.decode())

post("/api/hotel/view-as-traveller")
page = get("/results?tab=stays").data.decode()
check("Margalla View Hotel shows live rate", "Live rate" in page)
code, body = post("/api/itinerary/add", {"type": "stay", "id": "isb-margalla", "prebook": True})
check("Pre-book partner hotel", body.get("ok"), body.get("error", ""))
check("Pre-booking appears as a hotel alert", "Pending" in get("/hotel").data.decode())

# ---------------------------------------------------------------------------
print("\n== Trending Destinations recommender ==")
post("/api/reset", {"empty": True})
post("/api/trip", {"from_city": "karachi", "start_date": "2026-12-10", "end_date": "2026-12-13", "adults": 2, "children_under_10": 1})
rec = client.get("/api/recommendations").get_json()
check("Every card is ranked (5 international, 6 local)", len(rec["international"]) == 5 and len(rec["local"]) == 6)
check("No history -> cold start weights (0.5 / 0.5 / 0)", rec["cold_start"] and rec["weights"]["user"] == 0)
check("Every card has a reason pill", all(r["reason"] for r in rec["international"] + rec["local"]))
check("From city (Karachi) is ranked last locally", rec["local"][-1]["id"] == "karachi")
post("/api/trip", {"start_date": "2027-07-10", "end_date": "2027-07-13", "children_under_10": 0})
summer = [r["id"] for r in client.get("/api/recommendations").get_json()["local"][:3]]
check("July: a northern valley is in the local top 3", any(d in summer for d in ("swat", "gilgit", "naran")), str(summer))
code, body = post("/api/trip", {"max_budget_pkr": "1000"})
check("Budget below PKR 5,000 is rejected", code == 400)
post("/api/trip", {"max_budget_pkr": "60000"})
intl = client.get("/api/recommendations").get_json()["international"]
check("Budget flags expensive trips", all(r["over_budget"] for r in intl))
post("/api/trip", {"max_budget_pkr": ""})
post("/api/itinerary/quick-add", {"id": "gilgit"})
rec = client.get("/api/recommendations").get_json()
check("After + the ranking is personalised", not rec["cold_start"] and rec["weights"]["user"] > 0)
check("Mega and Minimalist show the reason pills", "dest-reason" in get("/mega").data.decode() and "dest-reason" in get("/minimal").data.decode())

# ---------------------------------------------------------------------------
print("\n== Offline mode ==")
post("/api/ui", {"key": "offline_mode", "value": True})
code, body = post("/api/share")
check("Share is blocked offline", code == 503)
check("Itinerary still opens offline", get("/itinerary").status_code == 200)
post("/api/ui", {"key": "offline_mode", "value": False})

# ---------------------------------------------------------------------------
passed = sum(results)
print(f"\n{passed} of {len(results)} checks passed.")
sys.exit(0 if passed == len(results) else 1)
