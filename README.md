# Our Travel Companion v1.0.0 — Web Prototype

A working Python (Flask) prototype of the **Customer (Traveler)**, **Restaurant Owner (Vendor)** and **Hotel Owner** flows from the PRD, built from the hand-sketched wireframes.

### Customer (Traveler)

| Screen                                            | URL                | Sketch                         |
| ------------------------------------------------- | ------------------ | ------------------------------ |
| View 1 · Customer Mega View                      | `/mega`          | "View 1: (Customer Mega View)" |
| View 2 · Customer Minimalist View (default home) | `/minimal`       | "View 2: Customer Minimalist"  |
| Interactive Search Results                        | `/results`       | PRD FR2, FR3, FR4, FR8, FR10   |
| Customer Itinerary View                           | `/itinerary`     | "Itinerary View – Customer"   |
| Read-only shared itinerary                        | `/share/<token>` | FR5 share                      |
| Flow diagrams (Mermaid)                           | `/flows`         | —                             |

### Restaurant Owner (Vendor) — Ali's Kitchen, Karachi

| Screen                     | URL                  | Sketch             |
| -------------------------- | -------------------- | ------------------ |
| Clean Restaurant Dashboard | `/restaurant`      | "Clean Restaurant" |
| Menu Management            | `/restaurant/menu` | "Menu Mgmt"        |

### Hotel Owner — Margalla View Hotel, Islamabad

| Screen                                                    | URL        | Sketch                  |
| --------------------------------------------------------- | ---------- | ----------------------- |
| Hotel Owner Dashboard (Dashboard / Rooms / Calendar tabs) | `/hotel` | "Hotel Owner Dashboard" |

The owner sides are linked to the traveller side: promotions, offers, menu prices and opening hours appear on Ali's Kitchen in Search → Dining, where travellers can **Book table**; live rates and rooms left appear on Margalla View Hotel in Search → Stays, where **Pre-book** sends an Incoming Booking Alert to the hotel owner. Switch roles from the prototype bar, or with *Traveller* in the owner bottom navigation.

The app renders inside an Android 14–17 style phone frame on desktop and goes full-screen on a real phone. A prototype bar above the phone switches views, simulates offline mode and resets the data. A side panel lists what to try on each screen.

## Run it

```bash
cd travel_companion
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open **http://127.0.0.1:5000**. It opens the side you used last (Minimalist view the first time).
To use a different port: `PORT=8000 python app.py` (macOS/Linux) or `set PORT=8000 && python app.py` (Windows).

Flask and numpy are required (numpy powers the recommender). Mermaid is bundled in `static/vendor/` so the flow diagrams work without internet. The Google Maps preview and calendar links need internet, because they open the real Google services.

Prototype password for **Change Password**: `travel123`.

## Project structure

```
travel_companion/
├── app.py              Customer routes + JSON endpoints; registers the owner blueprints
├── helpers.py          Session + JSON helpers shared by app.py and the blueprints
├── state.py            TripState (server-side session state): customer, restaurant and hotel operations
├── services.py         Fare estimator, stay/dining/sight filters, validation, Google Calendar + .ics
├── restaurant_service.py  Hours summary, opening checks, price/offer maths, traveller summary
├── hotel_service.py    Daily rates, occupancy, room availability, traveller summary
├── recommender.py      Hybrid recommender for the Trending Destinations cards (numpy)
├── stay_service.py     FR3 Match score + top picks, FR4 filters incl. distance to any tourist spot
├── reviews.py          Reviews for stays + restaurants: summaries, sample reviews, write / reply / helpful
├── mock_data.py        Cities, landmarks, stays, dining, sights + restaurant and hotel data (PKR)
├── views/
│   ├── restaurant_dashboard.py  Clean Restaurant Dashboard + hours, bookings, promote, Book table
│   ├── restaurant_menu.py       Menu Management + inline/bulk prices, availability, offers, alert
│   ├── hotel_dashboard.py       Hotel Owner Dashboard + rates, booking alerts, room status
│   └── owner_context.py         Template data shared by both restaurant screens
├── INTERACTIONS.md     Interaction spec for every control + Mermaid diagrams (also shown at /flows)
├── requirements.txt
├── templates/
│   ├── base.html             Phone frame, prototype bar, screen-reader bar, bottom nav, toast
│   ├── _macros.html          Icons, landmark illustrations, destination card, trip form
│   ├── _modals.html          Profile, Change Password, Share, Calendar [12], Invite, City picker, Map, Reviews
│   ├── _reviews.html         Reviews block (traveller sheet + owner Guest Reviews card)
│   ├── mega.html             View 1
│   ├── minimal.html          View 2
│   ├── results.html          Search results (Fares / Stays / Dining / Sights)
│   ├── itinerary.html        Itinerary View + Day sheet
│   ├── _itinerary_body.html  Blocks, leg pills and calendar grid (shared with the read-only view)
│   ├── shared.html           Read-only shared itinerary
│   ├── flows.html            Mermaid diagrams page
│   ├── restaurant/           dashboard.html, menu.html, _owner_modals.html, _owner_macros.html
│   └── hotel/                dashboard.html
└── static/
    ├── css/app.css
    ├── js/app.js           Customer interactions + shared helpers (window.OTCApp)
    ├── js/restaurant.js    Restaurant owner interactions + traveller Book table
    ├── js/hotel.js         Hotel owner interactions
    ├── js/reviews.js       Reviews sheet, filters, write / reply / helpful; top-pick scrolling
    └── vendor/mermaid.min.js  (MIT licence)
```

## How state works

`state.py` keeps one `TripState` per browser session in server memory, shared by all three roles so the links between them can be demonstrated in one browser.

- Customer: `start_date`, `end_date`, `from_city`, `to_city`, `adults`, `children_under_10`, `saved_itinerary`, `accessibility_mode`, `sidebar_open`, `selected_date`.
- Restaurant: `active_role`, `restaurant_profile`, `operating_hours`, `recent_orders`, `current_bookings`, `menu_items`, `popular_dishes`, `active_offers`, `active_promotions`, `booking_notification_visible`.
- Hotel: `hotel_profile`, `hotel_rooms`, `room_rates`, `daily_rates`, `hotel_bookings`, `hotel_rate_date`. Extra fields make the remaining controls work: `edit_mode`, `active_leg`, `offline_mode`, `guest`, `calendar_synced`, `invites`, `share_token`.

Every button calls a JSON endpoint in `app.py`. The endpoint changes the `TripState` and returns the new values, and `app.js` updates the page. Layout-heavy changes (edit mode, deleting a block) reload the page and keep the scroll position. Restarting the server clears all sessions. This is fine for a prototype; a database would replace `_STORE` in production.

## Requirement coverage

| PRD item                                             | Where                                                                                                                                                                                                                                                                                                                                                                           |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| FR1 Location & destination selection                 | Trip form (preset list, Q picker, pin + Google Maps, landmark cards)                                                                                                                                                                                                                                                                                                            |
| Multiple destinations (brief: 2–3 destinations)     | **Trip plan**: To + up to 3 more stops with nights each (Add stop on the home form or Search); the start city (From) can be changed in the same sheet. Search has a stop switcher; each stop shows its one-way leg fares (plus the trip home on the last stop), stays, food and sights for its own dates. The itinerary syncs a block per stop and a travel block per leg |
| FR2 Two-way fares in PKR                             | Results → Fares (flight / bus / train / private car, child discount)                                                                                                                                                                                                                                                                                                           |
| FR3 Stay recommendations                             | Results → Stays: *Recommended for you* top picks + a Match % on every stay (hotel, lodge, guesthouse, camping) with reasons and a score breakdown (`stay_service.py`)                                                                                                                                                                                                      |
| FR4 Filter by price, nearest tourist spot, rating    | Results → Stays: price slider, min rating (live, incl. new reviews), type, and distance to **any** tourist spot in the city (real coordinates) with *Within 1/3/5/10 km*                                                                                                                                                                                               |
| Reviews of accommodation & restaurants               | *N reviews ›* on every stay and restaurant: rating bars, aspect scores, filter by stars / trip type, sort, Helpful, write / delete your own; owners reply from **Guest Reviews** on both dashboards (`reviews.py`)                                                                                                                                                   |
| FR5 Calendar + invite + collaboration                | [12] sync with Google Calendar links and .ics, Share link, Invite                                                                                                                                                                                                                                                                                                               |
| FR6 Party size                                       | Adults + Children (under 10) steppers                                                                                                                                                                                                                                                                                                                                           |
| FR7 Date filtering                                   | Start / return dates, itinerary calendar grid                                                                                                                                                                                                                                                                                                                                   |
| FR8 Sightseeing with reviews                         | Results → Sights, itinerary Sightseeing tags                                                                                                                                                                                                                                                                                                                                   |
| FR9 Authentication / guest                           | Profile, sign out to guest, Change Password                                                                                                                                                                                                                                                                                                                                     |
| FR10 Dining discovery                                | Results → Dining                                                                                                                                                                                                                                                                                                                                                               |
| NFR4 Offline                                         | Offline view badges (localStorage cache) + *Simulate offline*                                                                                                                                                                                                                                                                                                                 |
| NFR6 Landmark visuals                                | Hand-drawn SVG landmark cards, ranked by the recommender with a reason pill                                                                                                                                                                                                                                                                                                     |
| NFR8 Extensibility                                   | Add a city to `mock_data.py` and it appears everywhere                                                                                                                                                                                                                                                                                                                        |
| Restaurant: show/update timings                      | Op Hours Edit (day by day or ranges)                                                                                                                                                                                                                                                                                                                                            |
| Restaurant: share/update menu                        | Inline prices, per-item and menu-level Change Price, availability, More                                                                                                                                                                                                                                                                                                         |
| Restaurant: see/promote popular dishes               | Popular Dishes + Promote, Release Offer                                                                                                                                                                                                                                                                                                                                         |
| Hotel: update status in real time, avoid overbooking | Room Status switches, Daily Rates, occupancy, room assignment on pre-book                                                                                                                                                                                                                                                                                                       |
| Booking window (6 months ahead)                      | Hotel rates for any date in the window, Calendar tab month by month, traveller Pre-book and Book table up to 6 months ahead; one setting, `BOOKING_WINDOW_MONTHS` in `services.py`                                                                                                                                                                                          |
| Hotel: notifications for new bookings                | Bell + Incoming Booking Alerts (accept / decline / view)                                                                                                                                                                                                                                                                                                                        |

Out of scope by design: Admin screens, real payments, real accounts.

## Trending Destinations recommender

The landmark cards on both home views are ranked by `recommender.py`:
S = w1·Trend + w2·ContextMatch + w3·UserSim.

- **Trend:** platform-wide views, searches, adds and bookings with exponential time decay. Seeded with 45 days of synthetic activity so it works on the first visit (cold start).
- **ContextMatch:** season of the start date, party (children under 10), two-way fare from the From city, and the new optional **Budget** field.
- **UserSim:** cosine similarity between destination feature vectors and your itinerary + clicks, blended with item-to-item collaborative filtering.
- Weights are 0.5 / 0.5 / 0 with no history and 0.35 / 0.35 / 0.30 once you have some. Each card shows a short reason, and the panel beside the phone shows the full score breakdown. See section 11 of `INTERACTIONS.md`.

## Stay recommendations (FR3) and reviews

Match score = 30% guest rating + 25% distance to the spots you care about (the spot you filter by, else the sights on your itinerary for that city, else the stay's nearest spot) + 20% value for money vs the city's typical price + 15% fit for your party (families, couples, solo, groups) + 10% what travellers like you say in reviews. Camping is shown but not ranked first for children under 10, and a sold-out partner hotel is never a top pick. Each card lists up to two reasons, any caveats, and the full breakdown under *why?*.

Reviews: each listing keeps its platform rating and total count; a few written reviews per listing are generated deterministically from phrase pools in `mock_data.py` (Margalla View Hotel and Ali's Kitchen have hand-written ones). A review you write is blended into the live rating, so card stars, the min-rating filter and the Match % all update. Guests can read but not write; reviews need internet (NFR4).

## Assumptions made for the owner sketches

- **Opening hours** follow the Menu Mgmt sketch (Mon 9–5, Tue 10–5, Wed 11–5, Sat 9am–12am). Thu, Fri and Sun were not on paper, so they use the Dashboard sketch (9–5 weekdays, 8am–12am weekends).
- **"Clean Restaurant"** is the layout name; the restaurant is *Ali's Kitchen*.
- **Row tick boxes** in Menu Mgmt select rows for Change Price / Promote / Release Offer; each row also has its own Available switch.
- **Fish Fry, Steamy Kebab, Cold drink and Shake** (from Popular Dishes and Recent Orders) sit behind **More**, so order bills add up from menu prices.
- **Hotel rates** are in PKR (sketch shows $), and booking dates are relative to today (sketch: Dec 3 and Dec 4–6). "Rm 12" on the sketch is read as Rm 112.
