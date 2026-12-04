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
print("\n== Booking window (6 months ahead) ==")
d = dt.date.today()
inside = (d + dt.timedelta(days=150)).isoformat()
outside = (d + dt.timedelta(days=200)).isoformat()
code, body = post("/api/hotel/rates", {"date": inside, "rates": {"standard": 14000, "deluxe": 19000, "suite": 27000}})
check("Hotel rates can be set 5 months ahead", body.get("ok"), body.get("error", ""))
code, body = post("/api/hotel/rates", {"date": outside, "rates": {"standard": 14000, "deluxe": 19000, "suite": 27000}})
check("Hotel rates beyond 6 months are rejected", code == 400)
page = get(f"/hotel?tab=calendar&month={inside[:7]}").data.decode()
check("Hotel calendar pages to later months", dt.date.fromisoformat(inside).strftime("%B %Y") in page and "Previous month" in page)
check("Hotel rate picker allows the whole window", f'max="{inside[:4]}' in get("/hotel").data.decode() or 'max="20' in get("/hotel").data.decode())
code, body = post("/api/restaurant/book", {"name": "Future Guest", "phone": "0300-1234567", "party": 2, "date": inside, "time": "14:00"})
check("Table can be booked 5 months ahead", body.get("ok"), body.get("error", ""))
code, body = post("/api/restaurant/book", {"name": "Future Guest", "phone": "0300-1234567", "party": 2, "date": outside, "time": "14:00"})
check("Table booking beyond 6 months is rejected", code == 400 and "6 months" in body.get("error", ""))
post("/api/trip", {"to_city": "islamabad", "start_date": inside, "end_date": (d + dt.timedelta(days=153)).isoformat()})
code, body = post("/api/itinerary/add", {"type": "stay", "id": "isb-margalla", "prebook": True})
check("Hotel can be pre-booked 5 months ahead", body.get("ok"), body.get("error", ""))
post("/api/trip", {"start_date": outside, "end_date": (d + dt.timedelta(days=203)).isoformat()})
code, body = post("/api/itinerary/add", {"type": "stay", "id": "isb-serena", "prebook": True})
check("Pre-book beyond 6 months is rejected", code == 400)
check("Stays tab explains the window", "Hotel bookings open up to 6 months ahead" in get("/results?tab=stays").data.decode())
post("/api/trip", {"start_date": today, "end_date": (d + dt.timedelta(days=3)).isoformat()})

# ---------------------------------------------------------------------------
print("\n== FR3 / FR4: stay recommendations + filters ==")
post("/api/reset", {})
post("/api/trip", {"from_city": "karachi", "to_city": "islamabad", "adults": 2, "children_under_10": 1})
page = get("/results?tab=stays").data.decode()
check("Stays tab shows Recommended for you", "Recommended for you" in page and "Best match" in page)
check("Every stay card shows a Match % and why", page.count("match · why?") == 5)
page = get("/results?tab=stays&spot=isb-faisal&max_km=3&sort=nearest").data.decode()
import re as _re
dists = [float(x) for x in _re.findall(r"([\d.]+) km to <b>Faisal Mosque</b>", page)]
check("Near tourist spot: distances are to the chosen spot", dists and "distances to <b>Faisal Mosque</b>" in page, str(dists))
check("Within 3 km filter + nearest sort", dists == sorted(dists) and all(d <= 3 for d in dists), str(dists))
page = get("/results?tab=stays&min_rating=4.5&max_price=45000").data.decode()
check("Min rating + max price filters", "Serena Hotel Islamabad" not in page and "Islamabad Marriott" in page
      and "Hotel One Blue Area" not in page)
check("Bad filter values don't crash", get("/results?tab=stays&max_km=x&min_rating=y&max_price=z").status_code == 200)
post("/api/trip", {"children_under_10": 0, "adults": 1})
solo = get("/results?tab=stays&sort=match").data.decode()
check("Match ranking changes with the party (solo -> camping first)",
      solo.index("Margalla Hills Camping Site") < solo.index("Serena Hotel Islamabad"))
post("/api/trip", {"adults": 2, "children_under_10": 1})

# ---------------------------------------------------------------------------
print("\n== Reviews: stays and restaurants ==")
check("Stay reviews sheet loads", "Cleanliness" in get("/reviews/stay/isb-serena").data.decode())
check("Restaurant reviews sheet loads", "Food" in get("/reviews/dining/khi-alis").data.decode())
frag = get("/reviews/dining/khi-alis?trip=Family").data.decode()
check("Filter reviews by trip type", "Mehwish D." in frag and "Daniyal Q." not in frag)
frag = get("/reviews/stay/isb-margalla?stars=3").data.decode()
check("Filter reviews by stars", "Rabia J." in frag and "Hira T." not in frag)
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-margalla", "stars": 0, "text": "Lovely stay here", "trip_type": "Family"})
check("Review without stars is rejected", code == 400)
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-margalla", "stars": 5, "text": "ok", "trip_type": "Family"})
check("Too-short review is rejected", code == 400)
before = client.get("/results?tab=stays").data.decode()
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-margalla", "stars": 1,
                                   "text": "Room was not ready at check-in <script>x</script>", "trip_type": "Family"})
check("Write a stay review", body.get("ok") and body.get("count") == 861, body.get("error", ""))
frag = get("/reviews/stay/isb-margalla").data.decode()
check("New review is listed and escaped", "Room was not ready" in frag and "<script>x" not in frag)
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-margalla", "stars": 4, "text": "Second review attempt", "trip_type": "Solo"})
check("Only one review per place", code == 400)
check("Hotel owner sees the new review", "Room was not ready" in get("/hotel").data.decode())
review_id = _re.search(r'data-rv-remove="([^"]+)"', frag).group(1)
code, body = post("/api/reviews/reply", {"kind": "stay", "id": "isb-margalla", "review_id": review_id, "text": "Sorry! We have retrained the front desk."})
check("Hotel owner replies", body.get("ok"), body.get("error", ""))
check("Traveller sees the owner reply", "retrained the front desk" in get("/reviews/stay/isb-margalla").data.decode())
code, body = post("/api/reviews/reply", {"kind": "stay", "id": "isb-serena", "review_id": "rv-isb-serena-0", "text": "Not my hotel"})
check("Owner can't reply on another hotel", code == 400)
code, body = post("/api/reviews/helpful", {"kind": "dining", "id": "khi-alis", "review_id": "rv-ak-1"})
check("Mark a review helpful", body.get("ok") and body.get("voted"))
code, body = post("/api/reviews/helpful", {"kind": "stay", "id": "isb-margalla", "review_id": review_id})
check("Can't vote on your own review", code == 400)
code, body = post("/api/reviews", {"kind": "dining", "id": "khi-alis", "stars": 5, "text": "Biryani was perfect for the kids", "trip_type": "Family"})
check("Write a restaurant review", body.get("ok"))
check("Live rating includes the new review", body.get("rating", 0) > 4.4, str(body.get("rating")))
check("Restaurant owner sees it in Guest Reviews", "Biryani was perfect" in get("/restaurant").data.decode())
code, body = post("/api/reviews/remove", {"id": "isb-margalla", "review_id": review_id})
check("Delete own review", body.get("ok") and "Room was not ready" not in get("/reviews/stay/isb-margalla").data.decode())
post("/api/auth", {"action": "signout"})
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-serena", "stars": 5, "text": "Guest trying to post", "trip_type": "Solo"})
check("Guests can read but not write reviews", code == 401 and get("/reviews/stay/isb-serena").status_code == 200)
post("/api/auth", {"action": "signin"})

# ---------------------------------------------------------------------------
print("\n== Trip plan: multiple destinations ==")
get("/minimal")
post("/api/reset", {"empty": True})
start = (dt.date.today() + dt.timedelta(days=10))
post("/api/trip", {"from_city": "karachi", "to_city": "islamabad", "start_date": start.isoformat(),
                   "end_date": (start + dt.timedelta(days=3)).isoformat()})
code, body = post("/api/plan", {"action": "add", "city": "gilgit", "nights": 2})
check("Add a stop (Karachi → Islamabad → Gilgit)", body.get("ok") and [p["city"] for p in body.get("plan", [])] == ["islamabad", "gilgit"],
      body.get("error", ""))
check("Stop dates follow each other and extend the trip",
      body["plan"][1]["start"] == body["plan"][0]["end"] and body["end_date"] == (start + dt.timedelta(days=5)).isoformat())
check("Summary shows the whole route", "Karachi → Islamabad → Gilgit → Karachi" in body.get("summary", ""))
code, body = post("/api/plan", {"action": "add", "city": "karachi"})
check("Start city can't be a stop", code == 400)
code, body = post("/api/plan", {"action": "add", "city": "gilgit"})
check("Same city can't be added twice", code == 400)
page = get("/itinerary").data.decode()
check("Itinerary gets a block per stop and a travel block per leg",
      all(f'data-leg="{x}"' in page for x in ("ISB", "Glt", "Khi - ISB", "ISB - Glt", "Glt - Khi")))
page = get("/results?stop=1&tab=fares").data.decode()
check("Search switcher shows the chosen stop", 'class="plan-stop on"' in page and "stop 2 of 2" in page)
check("Last stop shows the leg in and the trip home (one-way)", "Islamabad → Gilgit" in page and "trip home" in page and "total one-way" in page)
code, body = post("/api/itinerary/add", {"type": "fare", "id": "fl-0", "leg": "islamabad>gilgit"})
check("Add a fare for one leg", body.get("ok"), body.get("error", ""))
check("Leg block shows the chosen transport", "PIA (Flight) ISB → GIL" in get("/itinerary").data.decode())
code, body = post("/api/itinerary/add", {"type": "stay", "id": "isb-serena"})
page = get("/itinerary").data.decode()
check("Stay is saved into the right stop", "Serena Hotel Islamabad" in page)
code, body = post("/api/plan", {"action": "nights", "index": 0, "nights": 4})
check("Change nights: later stops move", body.get("ok") and body["plan"][1]["start"] == (start + dt.timedelta(days=4)).isoformat())
code, body = post("/api/plan", {"action": "move", "index": 1, "delta": -1})
check("Reorder stops", body.get("ok") and body["plan"][0]["city"] == "gilgit")
code, body = post("/api/plan", {"action": "from", "city": "lahore"})
check("Change the start city from the trip plan", body.get("ok") and body["plan"][0]["from"] == "lahore"
      and "Lahore → Gilgit → Islamabad → Lahore" in body.get("summary", ""), body.get("error", ""))
page = get("/itinerary").data.decode()
check("Travel legs follow the new start city", 'data-leg="Lhr - Glt"' in page and 'data-leg="Khi - ' not in page)
code, body = post("/api/plan", {"action": "from", "city": "gilgit"})
check("Start city can't be one of the destinations", code == 400)
post("/api/plan", {"action": "from", "city": "karachi"})
code, body = post("/api/trip", {"end_date": (start + dt.timedelta(days=8)).isoformat()})
check("New return date lengthens the last stop", body.get("ok"), body.get("error", ""))
code, body = post("/api/trip", {"to_city": "islamabad"})
check("To can't duplicate a later stop", code == 400 and "later stop" in body.get("error", ""))
code, body = post("/api/plan", {"action": "remove", "index": 0})
check("Remove a stop: back to one destination", body.get("ok") and len(body["plan"]) == 1)
check("Saved stay survives the plan change", "Serena Hotel Islamabad" in get("/itinerary").data.decode())
check("Single-destination fares are two-way again", "total two-way" in get("/results?tab=fares").data.decode())

# ---------------------------------------------------------------------------
print("\n== Owner answers reach the traveller ==")
import re as _re
post("/api/reset", {})
post("/api/hotel/view-as-traveller")
code, body = post("/api/itinerary/add", {"type": "stay", "id": "isb-margalla", "prebook": True})
check("Hotel pre-book shows 'Awaiting hotel' in the itinerary", body.get("ok") and "Awaiting hotel" in get("/itinerary").data.decode(), body.get("error", ""))
new_ids = _re.findall(r'data-hotel-decide="(hb-[0-9a-f]{6})" data-accept="1"', get("/hotel").data.decode())
code, body = post("/api/hotel/bookings/decide", {"id": new_ids[0] if new_ids else "", "accept": True})
check("Hotel accepts the request", body.get("ok"), body.get("error", ""))
check("Itinerary now says 'Confirmed by hotel'", "Confirmed by hotel" in get("/itinerary").data.decode())
check("Traveller sees a confirmation update", "confirmed your stay" in get("/minimal").data.decode())
check("Owner screens don't show traveller updates", "travellerUpdates" not in get("/hotel").data.decode())
post("/api/restaurant/view-as-traveller")
code, body = post("/api/restaurant/book", {"name": "Test Guest", "phone": "0300-1234567", "party": 3, "date": today, "time": "14:00"})
check("Table booking shows 'Awaiting restaurant' in the itinerary", body.get("ok") and "Awaiting restaurant" in get("/itinerary").data.decode(), body.get("error", ""))
table_ids = _re.findall(r'data-booking-status="Declined" data-id="(bk-[0-9a-f]{6})"', get("/restaurant").data.decode())
code, body = post("/api/restaurant/bookings/status", {"id": table_ids[-1] if table_ids else "", "status": "Declined"})
check("Restaurant declines the table", body.get("ok"), body.get("error", ""))
check("Itinerary now says 'Declined by restaurant'", "Declined by restaurant" in get("/itinerary").data.decode())
code, body = post("/api/updates/read", {})
check("Dismiss all clears the updates", body.get("ok") and "travellerUpdates" not in get("/minimal").data.decode())

# ---------------------------------------------------------------------------
print("\n== Offline mode ==")
post("/api/ui", {"key": "offline_mode", "value": True})
code, body = post("/api/share")
check("Share is blocked offline", code == 503)
check("Itinerary still opens offline", get("/itinerary").status_code == 200)
code, body = post("/api/reviews", {"kind": "stay", "id": "isb-serena", "stars": 5, "text": "Offline review attempt", "trip_type": "Solo"})
check("Writing a review is blocked offline", code == 503)
post("/api/ui", {"key": "offline_mode", "value": False})

# ---------------------------------------------------------------------------
passed = sum(results)
print(f"\n{passed} of {len(results)} checks passed.")
sys.exit(0 if passed == len(results) else 1)
