# Our Travel Companion v1.0.0 — Customer Web Prototype

A working Python (Flask) prototype of the **Customer (Traveler)** flow from the PRD, built from the three hand-sketched wireframes:

| Screen | URL | Sketch |
|--------|-----|--------|
| View 1 · Customer Mega View | `/mega` | "View 1: (Customer Mega View)" |
| View 2 · Customer Minimalist View (default home) | `/minimal` | "View 2: Customer Minimalist" |
| Interactive Search Results | `/results` | PRD FR2, FR3, FR4, FR8, FR10 |
| Customer Itinerary View | `/itinerary` | "Itinerary View – Customer" |
| Read-only shared itinerary | `/share/<token>` | FR5 share |
| Customer flow diagrams (Mermaid) | `/flows` | — |

The app renders inside an Android 14–17 style phone frame on desktop and goes full-screen on a real phone. A prototype bar above the phone switches views, simulates offline mode and resets the data. A side panel lists what to try on each screen.

## Run it

```bash
cd travel_companion
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000** (it redirects to the Minimalist view).
To use a different port: `PORT=8000 python app.py` (macOS/Linux) or `set PORT=8000 && python app.py` (Windows).

Only Flask is required. Mermaid is bundled in `static/vendor/` so the flow diagrams work without internet. The Google Maps preview and calendar links need internet, because they open the real Google services.

Prototype password for **Change Password**: `travel123`.

## Project structure

```
travel_companion/
├── app.py              Routes: pages + JSON endpoints (/api/...) for every interaction
├── state.py            TripState dataclass (server-side session state) + all itinerary mutations
├── services.py         Fare estimator, stay/dining/sight filters, validation, Google Calendar + .ics
├── mock_data.py        Cities, trending landmarks, carriers, stays, dining, sights + reviews (PKR)
├── INTERACTIONS.md     Interaction spec for every control + Mermaid diagrams (also shown at /flows)
├── requirements.txt
├── templates/
│   ├── base.html             Phone frame, prototype bar, screen-reader bar, bottom nav, toast
│   ├── _macros.html          Icons, landmark illustrations, destination card, trip form
│   ├── _modals.html          Profile, Change Password, Share, Calendar [12], Invite, City picker, Map
│   ├── mega.html             View 1
│   ├── minimal.html          View 2
│   ├── results.html          Search results (Fares / Stays / Dining / Sights)
│   ├── itinerary.html        Itinerary View + Day sheet
│   ├── _itinerary_body.html  Blocks, leg pills and calendar grid (shared with the read-only view)
│   ├── shared.html           Read-only shared itinerary
│   └── flows.html            Mermaid diagrams page
└── static/
    ├── css/app.css
    ├── js/app.js
    └── vendor/mermaid.min.js  (MIT licence)
```

## How state works

`state.py` keeps one `TripState` per browser session in server memory. The fields from the brief are all there: `start_date`, `end_date`, `from_city`, `to_city`, `adults`, `children_under_10`, `saved_itinerary`, `accessibility_mode`, `sidebar_open`, `selected_date`. Extra fields make the remaining controls work: `edit_mode`, `active_leg`, `offline_mode`, `guest`, `calendar_synced`, `invites`, `share_token`.

Every button calls a JSON endpoint in `app.py`. The endpoint changes the `TripState` and returns the new values, and `app.js` updates the page. Layout-heavy changes (edit mode, deleting a block) reload the page and keep the scroll position. Restarting the server clears all sessions. This is fine for a prototype; a database would replace `_STORE` in production.

## Requirement coverage

| PRD item | Where |
|----------|-------|
| FR1 Location & destination selection | Trip form (preset list, Q picker, pin + Google Maps, landmark cards) |
| FR2 Two-way fares in PKR | Results → Fares (flight / bus / train / private car, child discount) |
| FR3 Stay recommendations | Results → Stays (hotel, lodge, guesthouse, camping) |
| FR4 Filter by price, nearest tourist spot, rating | Results → Stays filters |
| FR5 Calendar + invite + collaboration | [12] sync with Google Calendar links and .ics, Share link, Invite |
| FR6 Party size | Adults + Children (under 10) steppers |
| FR7 Date filtering | Start / return dates, itinerary calendar grid |
| FR8 Sightseeing with reviews | Results → Sights, itinerary Sightseeing tags |
| FR9 Authentication / guest | Profile, sign out to guest, Change Password |
| FR10 Dining discovery | Results → Dining |
| NFR4 Offline | Offline view badges (localStorage cache) + *Simulate offline* |
| NFR6 Landmark visuals | Hand-drawn SVG landmark cards |
| NFR8 Extensibility | Add a city to `mock_data.py` and it appears everywhere |

Out of scope by design: Hotel Owner, Restaurant Owner and Admin screens, real payments, real accounts.
