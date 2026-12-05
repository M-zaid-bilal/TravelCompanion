# Our Travel Companion v1.0.0

[![Tests](https://github.com/M-zaid-bilal/TravelCompanion/actions/workflows/tests.yml/badge.svg)](https://github.com/M-zaid-bilal/TravelCompanion/actions/workflows/tests.yml)

A working Python (Flask) web prototype of a travel app for Pakistan and South Asia, built from our PRD and hand-sketched wireframes. One app covers three roles that talk to each other: the **Traveller**, the **Restaurant Owner** and the **Hotel Owner**.

<p align="center">
  <img src="docs/screenshots/hero.png" alt="Traveller home screen, Restaurant Owner dashboard and Hotel Owner dashboard side by side" width="900">
</p>

**New to the app?** Read the [User Guide](USER_GUIDE.md): step-by-step help for travellers, restaurant owners and hotel owners. It's also built into the app: tap **Help** in the bottom bar (`/guide`) to see only the sections for your role.

**Contents:** [Quick start](#quick-start) · [Accounts and sign-in](#accounts-and-sign-in) · [Traveller](#traveller) · [Restaurant Owner](#restaurant-owner--alis-kitchen-karachi) · [Hotel Owner](#hotel-owner--margalla-view-hotel-islamabad) · [How the roles connect](#how-the-roles-connect) · [Cancelling a booking](#cancelling-a-booking-step-by-step) · [Smart features](#smart-features) · [Architecture](#architecture) · [Requirement coverage](#requirement-coverage) · [Testing](#testing) · [Deployment notes](#deployment-notes) · [Assumptions](#assumptions)

---

## Quick start

```bash
git clone https://github.com/M-zaid-bilal/TravelCompanion.git
cd TravelCompanion
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt    # Flask, numpy, Authlib (Google sign-in), python-dotenv
cp .env.example .env               # optional: Google sign-in keys, secret key (see below)
python app.py
```

Open **http://127.0.0.1:5000**. If port 5000 is busy, run `PORT=8000 python app.py` (Windows: `set PORT=8000 && python app.py`).

- On a desktop the app sits inside an Android-style phone frame; on a real phone it fills the screen.
- The dark **prototype bar** above the phone switches between roles and views (signing in as the demo owner or traveller for you), shows who is signed in, simulates going offline, and resets the sample data.
- The panel beside the phone lists what to try on each screen.
- Accounts, saved trips and the shared restaurant + hotel are stored in `instance/travel.db` (SQLite, created on first start, gitignored).

---

## Accounts and sign-in

| Who                           | How they sign in                                                                                    | What they can do                                                                                                                                                                                                   |
| ----------------------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Guest**               | Nobody signed in                                                                                    | Search, plan and book; the trip lives in this browser only. Sharing, inviting, calendar sync, writing reviews and the profile need an account.                                                                     |
| **Traveller**           | **Create account** (name, email, optional mobile, password) or **Continue with Google** | Everything a guest can, plus the trip is **saved to the account**: it's there in another browser and after a server restart. Signing in moves the guest's trip into the account if the account has none yet. |
| **Ali's Kitchen owner** | Owner account                                                                                       | `/restaurant` and `/restaurant/menu`                                                                                                                                                                           |
| **Margalla View owner** | Owner account                                                                                       | `/hotel`                                                                                                                                                                                                         |

**Demo accounts** (created on first start; listed on the sign-in page in demo mode):

| Role                | Email                       | Password        |
| ------------------- | --------------------------- | --------------- |
| Traveller           | `ayesha.khan@example.com` | `travel123`   |
| Ali's Kitchen owner | `ali@aliskitchen.pk`      | `kitchen123`  |
| Margalla View owner | `owner@margallaview.pk`   | `margalla123` |

- **Passwords** are stored only as salted scrypt hashes (Werkzeug), never in plain text. They need 8+ characters with letters and a number. After 5 wrong attempts, sign-in pauses for a minute. A wrong email and a wrong password get the same message, so nobody can probe which emails have accounts.
- **Owner dashboards** need that owner signed in. A guest is sent to the sign-in page, which says whose account is needed. A traveller (or the other owner) gets "not allowed". Booking a table at Ali's Kitchen stays open to travellers.
- **One shared restaurant and hotel.** Every traveller books the same Ali's Kitchen and Margalla View, and the owner sees all of their bookings, from any browser. An owner's answer (confirm, decline, cancellation, fee) is delivered to the itinerary of the traveller who booked.
- **Reviews** are shared too: everyone sees them, and only their author can delete one.
- **Prototype bar (demo mode):** the owner links sign in as the demo owner and the traveller links switch back to whoever you were (a guest or your account), so the whole story still works in one browser.

### Google sign-in

1. In [Google Cloud Console → Credentials](https://console.cloud.google.com/apis/credentials), create an **OAuth client ID** of type **Web application**.
2. Add the authorised redirect URI `http://127.0.0.1:5000/auth/google/callback` (and your deployed URL's `/auth/google/callback`).
3. Put the client ID and secret in `.env` as `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET`, then restart the app.

Without them, **Continue with Google** is greyed out with a note saying it isn't set up. Google sign-in creates a traveller account, or links to an existing account with the same **verified** email (an unverified Google email is refused). A Google-only account can later **Set a password** in Profile.

---

## Traveller

| Screen                                             | URL                | From                                 |
| -------------------------------------------------- | ------------------ | ------------------------------------ |
| View 2 · Minimalist (default home)                | `/minimal`       | Sketch "View 2: Customer Minimalist" |
| View 1 · Mega                                     | `/mega`          | Sketch "View 1: Customer Mega View"  |
| Search results: Fares · Stays · Dining · Sights | `/results`       | PRD FR2, FR3, FR4, FR8, FR10         |
| Itinerary                                          | `/itinerary`     | Sketch "Itinerary View – Customer"  |
| Read-only shared itinerary                         | `/share/<token>` | PRD FR5                              |
| Flow diagrams                                      | `/flows`         | `INTERACTIONS.md`                  |

### Two home layouts

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/minimal.png" width="260" alt="Minimalist home view"><br><b>Minimalist</b>: smart defaults, top 3 cards + More</td>
    <td align="center"><img src="docs/screenshots/mega.png" width="260" alt="Mega home view"><br><b>Mega</b>: every destination + an always-visible utility column</td>
    <td align="center"><img src="docs/screenshots/sidebar.png" width="260" alt="Minimalist view with the profile sidebar open"><br><b>Sidebar open</b>: cards 2 and 3 of each row step aside, so nothing overlaps</td>
  </tr>
</table>

- **Trip inputs:** dates, From / To (searchable preset list, Google Maps preview), adults and children under 10, and an optional **trip budget** (travel + stays + food for the whole group, in PKR).
- **Trending Destinations:** landmark cards ranked live by a recommender, each with a short reason such as *Peak season pick*. Tap a card to fill **To**; tap **+** to add it to the itinerary (on both Minimalist and Mega), and tap the ✓ again to remove it.
- **Un-ticking a destination** always asks first. A sheet lists what's planned there (a stay, a booking, sights, events, notes, or "nothing else") and offers three choices:

  - **Remove** (or **Remove & request cancellation** when there's a hotel or restaurant booking): everything planned there goes. Each live booking is sent to its owner as a cancellation request and stays in the itinerary as *Cancellation requested* until they answer.
  - **Edit booking instead** (**Edit in itinerary instead** when nothing is booked): opens the itinerary in Edit mode at that stop, and nothing changes.
  - **Keep *city***: closes the sheet, and nothing changes.

  In the itinerary's Edit mode, the block's trash icon opens the same sheet (Remove / Keep), and ✕ on a booked table sends the restaurant a cancellation request instead of deleting it. Everything else in Edit mode works as before.
- **Payments (mock):** pre-booking and the hotel confirming are free. The only charge is a cancellation fee the hotel may set when approving a cancellation. It appears under **Payments** at the top of the itinerary with a **Pay** button (mock card, JazzCash or Easypaisa; no real money and no external API). Paid fees get a receipt number and are not refunded.
- **Utility panel:** Profile, Change Password, Share, Google Calendar `[12]` and Invite.

### Accessibility mode

<table>
  <tr>
    <td align="center" width="290"><img src="docs/screenshots/access.png" width="260" alt="Accessibility mode with large text and the screen-reader bar"></td>
    <td>
      The <b>Access</b> button switches on:
      <ul>
        <li>larger text and high contrast,</li>
        <li>thicker borders and focus rings,</li>
        <li>a screen-reader bar that announces each control you focus or tap, with an optional <i>Speak</i> mode that reads it aloud.</li>
      </ul>
    </td>
  </tr>
</table>

### Search results and the itinerary

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/results_fares.png" width="260" alt="Two-way fares in PKR"><br><b>Fares</b>: two-way PKR estimates for the whole party</td>
    <td align="center"><img src="docs/screenshots/results_stays.png" width="260" alt="Stays with match scores and filters"><br><b>Stays</b>: <i>Recommended for you</i>, Match %, filters</td>
    <td align="center"><img src="docs/screenshots/results_dining.png" width="260" alt="Dining results with Ali's Kitchen offers"><br><b>Dining</b>: live offers and <i>Book table</i></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/itinerary.png" width="260" alt="Itinerary blocks by date"><br><b>Itinerary</b>: blocks per city and leg</td>
    <td align="center"><img src="docs/screenshots/itinerary_grid.png" width="260" alt="Itinerary calendar grid"><br><b>Calendar grid</b>: tap a day to jump to it or add to it</td>
    <td align="center"><img src="docs/screenshots/booking_confirmed.png" width="260" alt="Traveller sees the hotel confirmed the stay"><br><b>Owner answers</b>: <i>Confirmed by hotel</i></td>
  </tr>
</table>

- **Trip plan:** a trip can have up to 3 more stops after **To**. Search has a stop switcher, and the itinerary keeps one block per stop and one travel block per leg.
- **Itinerary:** location pills filter the legs, **Edit** changes notes, stops and events, and **Offline view** badges choose what is cached on the phone.
- **Trip budget** (`budget.py`). The brief asks for options "displayed according to the budget", so the budget changes what Search shows:
  - **Above the result tabs:** the budget, the cheapest plan's total, and whether it fits. **Within budget only** hides the options that don't fit and says how many it hid.
  - **Each fare and stay** shows the trip total if you pick it: *Trip ≈ PKR 62,000 · within budget* or *PKR 9,000 over budget*.
  - **Each restaurant** shows a meal for your group against the food money left after travel and stays.
  - **Recommended for you** puts stays within budget first, then the ones that overshoot least. For a family it never recommends a campsite first, and it says when no hotel fits.
  - **The Itinerary** shows a budget card: planned total against the budget with a bar, and each line marked *your choice*, *cheapest option* or *estimate*.

  The estimate counts the fares and stays you've chosen, otherwise the cheapest, plus food at 2 meals a day at PKR 900 a person (children half). Stays need one room per two adults. Without a budget, Search and the Itinerary still show the estimated trip cost.
- **One stay per stop, never replaced silently:** if a stop's stay has a live hotel booking, tapping **Save** or **Pre-book** on another stay first asks **Replace your Margalla View Hotel booking?** with **Replace & request cancellation** or **Keep Margalla View Hotel**. On Replace, the new stay takes the stop, and the old booking stays listed as *Replaced · … Cancellation requested* until the hotel answers. If the hotel keeps it, the stop shows both stays. Booking the same hotel twice is refused.

---

## Restaurant Owner · Ali's Kitchen, Karachi

| Screen                     | URL                  | From                      |
| -------------------------- | -------------------- | ------------------------- |
| Clean Restaurant Dashboard | `/restaurant`      | Sketch "Clean Restaurant" |
| Menu Management            | `/restaurant/menu` | Sketch "Menu Mgmt"        |

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/restaurant_dashboard.png" width="300" alt="Clean Restaurant Dashboard"><br><b>Dashboard</b></td>
    <td align="center"><img src="docs/screenshots/restaurant_menu.png" width="300" alt="Menu Management"><br><b>Menu Management</b></td>
  </tr>
</table>

- **Dashboard:**
  - Op Hours with a day-by-day editor, including setting a range of days at once.
  - Recent Orders, with cancelled orders struck through.
  - Popular Dishes with **Promote**.
  - Current Bookings with **Confirm all bookings**. Bookings outside opening hours are flagged.
- **Menu Management:**
  - Every price can be edited in place, and turns green when saved. The ✎ on a row changes all portions of one dish.
  - Tick rows, then use **Change Price** (by % or PKR), **Promote** or **Release Offer**.
  - Each dish has an Available / Sold out switch, and **More** reveals extra sections.
  - The live booking alert can be hidden with **Hide Notification**.
  - **Guest Reviews** with owner replies.

---

## Hotel Owner · Margalla View Hotel, Islamabad

| Screen                                                      | URL        | From                           |
| ----------------------------------------------------------- | ---------- | ------------------------------ |
| Hotel Owner Dashboard (Dashboard · Rooms · Calendar tabs) | `/hotel` | Sketch "Hotel Owner Dashboard" |

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/hotel_dashboard.png" width="300" alt="Hotel Owner Dashboard"><br><b>Dashboard</b></td>
    <td align="center"><img src="docs/screenshots/hotel_rooms.png" width="300" alt="All 24 rooms with filters"><br><b>Rooms</b></td>
  </tr>
</table>

- **Real-Time Occupancy:** shown overall (e.g. *79% · 19 of 24 rooms*) and per room type.
- **Incoming Booking Alerts:** accept ✓, decline ✕ or **View** each one. The bell shows how many are pending, including cancellation requests.
- **Cancellation requests:** **Approve cancellation…** offers **No charge**, **Full charge** (the whole stay) or a **Custom fee** (PKR 1 up to the stay total); **Keep booking** leaves it as it was. The guest pays any fee in the app.
- **Desk payments:** walk-in and phone guests pay at the hotel (cash or cheque). Use **Mark paid at desk** on a phone booking (*view all* or **View**) or on a walk-in room; check-out says whether the walk-in paid.
- **Daily Rates Controls:** pick any date up to 6 months ahead, adjust with −/+ PKR 500 or type a rate, then **Apply Rates** or **Reset**.
- **Room Status:** switch a free room ON or OFF (open for sale / closed). A room with a guest today (🔒) has its own switch: OFF stops selling it for any new booking while the guest stays, and it becomes Closed when they check out. Tap a room for walk-in, check-out or maintenance.
- **Which rooms travellers can get:** a room is offered for a stay when it isn't closed or off sale and has no Pending, Confirmed or Cancel-requested booking overlapping those dates. Today's guests only block stays that start today, since they'll have left by a later date.
- **Calendar tab:** arrivals and rates month by month.
- **Guest Reviews** with owner replies.

---

## How the roles connect

The traveller and the owners can be in different browsers: they share one restaurant and one hotel. In demo mode, the prototype bar also lets you play every role in one browser.

| Traveller does                                                                                          | Owner sees                                                                                                            | Traveller then sees                                                                                                                |
| ------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| **Pre-book** Margalla View Hotel (Search → Stays)                                                | Incoming Booking Alert, bell +1, room *Held*                                                                        | Itinerary: **Awaiting hotel**                                                                                                |
|                                                                                                         | Owner taps ✓ or ✕                                                                                                   | **Confirmed by hotel** / **Declined by hotel**, plus an update banner                                                  |
| **Book table** at Ali's Kitchen (Search → Dining)                                                | New booking in Current Bookings + live alert                                                                          | Itinerary: **Awaiting restaurant**                                                                                           |
|                                                                                                         | Owner confirms or declines                                                                                            | **Confirmed by restaurant** / **Declined by restaurant**, plus an update banner                                        |
| Un-ticks Islamabad (or Karachi), or deletes its block, and taps **Remove & request cancellation** | Booking shows **Cancel requested** with **Approve cancellation** / **Keep booking** (hotel bell +1) | Itinerary: **Cancellation requested**                                                                                        |
|                                                                                                         | Owner approves (hotel: no charge, full charge or custom fee)                                                          | Booking removed from the itinerary (room released), plus an update banner; a fee shows under **Payments** with **Pay** |
|                                                                                                         | Owner keeps the booking                                                                                               | Back to **Confirmed by hotel / restaurant**, plus an update banner                                                           |
| Browses Dining in Karachi                                                                               | Owner's promotions, offers, prices, sold-out dishes and opening hours                                                 | Shown on Ali's Kitchen's card                                                                                                      |
| Browses Stays in Islamabad                                                                              | Owner's Daily Rates and Room Status                                                                                   | *Live rate* and *N rooms left* on Margalla View Hotel                                                                          |

Use **Preview as traveller** on either owner side to jump straight to the matching search results.

### WhatsApp and email messages (`notifier.py`)

Every booking and cancellation is sent **automatically**, with nobody asked, to the **customer** and to the **restaurant / hotel**, on every channel available: the in-app 🔔 **bell**, **WhatsApp** and **email**.

| Event                                     | Customer | Restaurant / hotel |
| ----------------------------------------- | :------: | :----------------: |
| Booking made (table or room)              |    ✓     |         ✓          |
| Owner confirms or declines                |    ✓     |                    |
| Cancellation requested                    |    ✓     |         ✓          |
| Cancellation approved (with any fee) or refused |    ✓     |         ✓          |

- **In the app:** the same 🔔 bell in the header of every screen, for every role. Owners: the number counts bookings and cancellation requests waiting for their answer, and a red dot means only new notifications; the popup lists what's waiting (restaurant owners can confirm, decline, approve or keep right there; elsewhere an **Answer** link opens the dashboard), then the notifications. Travellers: the number is unread notifications (their requests and the owners' answers); the owners' answers also appear in the banner. Opening the popup marks notifications read.
- **Sent from the server** in a background worker, so a booking never waits for a mail server or fails because a message did. Set the keys in `.env` (see `.env.example`):
  - **Email:** SMTP (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`). Gmail works with an App Password.
  - **WhatsApp:** Twilio (`TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_WHATSAPP_FROM`; the free sandbox is enough for testing) or the WhatsApp Cloud API (`WHATSAPP_TOKEN`, `WHATSAPP_PHONE_ID`, and `WHATSAPP_TEMPLATE` for an approved one-variable template).
  - A channel without keys logs its messages as *Not set up*. The tests set `OTC_SEND_MESSAGES=0`, so they never message anyone.
- WhatsApp goes to the mobile number on the booking or in the owner's profile (`whatsapp` in `mock_data.py`); email goes to the traveller's account email and the owner's `email`. A guest who isn't signed in has no email on file, so they only get WhatsApp when the booking has a mobile number.
- **Messages** in the prototype bar (`/outbox`) is the message log: each message is *Sending*, *Sent*, *Failed* (with the error) or *Not set up*, with **Retry** for the last two. Owners see their business's messages, and a traveller sees the ones about their own trip.

### Family members editing the trip

**Invite** (utility panel) takes an email or Pakistani mobile number and a permission:

- **Can edit**: the invite link (`/join/<token>`) is sent automatically by WhatsApp or email. The family member signs in or creates an account **with that email or mobile number**, opens the link, and edits the same trip: plans, bookings, notes, removals. The owner sees every change. A banner shows *Editing Ayesha Khan's trip as family*, with **Back to my trip**. They can return later from **Invite → Family trips you can edit**.
- **Can view**: the link opens the read-only shared itinerary.
- Only the owner can invite or remove members. Removing someone (or the invite) ends their access on their next request. Profile and password changes always apply to the member's own account.

### Cancelling a booking, step by step

The traveller un-ticks a destination that has a confirmed hotel booking, the hotel approves the cancellation with a fee, and the traveller pays it (mock payment, no real money).

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/remove_sheet.png" width="250" alt="Remove Islamabad from your trip? sheet listing the booking that needs the owner's approval"><br><b>1. Un-tick ✓</b>: the sheet lists what's planned and asks first</td>
    <td align="center"><img src="docs/screenshots/cancel_requested.png" width="250" alt="Itinerary showing Cancellation requested on the hotel stay"><br><b>2. Traveller</b>: the stay waits as <i>Cancellation requested</i></td>
    <td align="center"><img src="docs/screenshots/hotel_cancel_alert.png" width="250" alt="Hotel dashboard with a cancellation request in Incoming Booking Alerts"><br><b>3. Hotel owner</b>: the request arrives with the bell</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/approve_cancel.png" width="250" alt="Approve cancellation sheet with no charge, full charge or custom fee"><br><b>4. Approve</b>: no charge, full charge or a custom fee</td>
    <td align="center"><img src="docs/screenshots/payments_due.png" width="250" alt="Itinerary Payments section with the fee due and a Pay button"><br><b>5. Traveller</b>: an update, and the fee under <b>Payments</b></td>
    <td align="center"><img src="docs/screenshots/pay_sheet.png" width="250" alt="Pay cancellation fee sheet with card, JazzCash and Easypaisa options"><br><b>6. Pay</b>: card, JazzCash or Easypaisa (mock)</td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/paid.png" width="250" alt="Payments section showing the fee paid with a receipt number"><br><b>7. Paid</b>: receipt number, non-refundable</td>
    <td colspan="2">
      <ul>
        <li><b>Edit booking instead</b> or <b>Keep <i>city</i></b> on the first sheet changes nothing.</li>
        <li>If the hotel taps <b>Keep booking</b>, the stay goes back to <i>Confirmed by hotel</i>.</li>
        <li>Restaurant tables work the same way, without a fee: the owner taps <b>Approve cancellation</b> or <b>Keep booking</b> in Current Bookings.</li>
        <li>Walk-in and phone guests pay at the desk instead: <b>Mark paid at desk</b> (cash or cheque).</li>
      </ul>
    </td>
  </tr>
</table>

---

## Smart features

### Trending Destinations recommender (`recommender.py`)

<p align="center"><img src="docs/screenshots/recommender_panel.png" width="720" alt="Ranked cards next to the 'Why this order?' score table"></p>

Each card's score is **S = w1·Trend + w2·ContextMatch + w3·UserSim**:

- **Trend:** views, searches, adds and bookings across all users, with exponential time decay. It is seeded with 45 days of synthetic activity, so it works on the first visit (cold start).
- **ContextMatch:** the season of the start date, whether children are coming, the two-way fare from the From city, and the optional **Budget**.
- **UserSim:** cosine similarity between destination feature vectors and your itinerary and clicks, blended with item-to-item collaborative filtering.

Weights are 0.5 / 0.5 / 0 with no history and 0.35 / 0.35 / 0.30 once you have some. The cards re-rank live when you change dates, people or budget, or tap **+**. The *Why this order?* panel beside the phone shows every score. See section 11 of `INTERACTIONS.md`.

### Stay recommendations (FR3) and reviews (`stay_service.py`, `reviews.py`)

The **Match score** for each stay is made of:

| Weight | Signal                                                                                                                                      |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------- |
| 30%    | Guest rating                                                                                                                                |
| 25%    | Distance to the spots you care about: the spot you filter by, else the sights on your itinerary for that city, else the stay's nearest spot |
| 20%    | Value for money vs the city's typical price                                                                                                 |
| 15%    | Fit for your party (families, couples, solo, groups)                                                                                        |
| 10%    | What travellers like you say in reviews                                                                                                     |

- Camping is shown but never ranked first for children under 10: it sorts after the other stays in every order (Match, price, rating, nearest, most reviewed) and is never a top pick. The other stays keep the order you chose. A sold-out partner hotel is never a top pick.
- Each card lists up to two reasons, any caveats, and the full breakdown under *why?*.

**Reviews:**

- Each listing keeps its platform rating and total count.
- A few written reviews per listing are generated from phrase pools in `mock_data.py`. Margalla View Hotel and Ali's Kitchen have hand-written ones.
- A review you write is blended into the live rating, so card stars, the min-rating filter and the Match % all update.
- Guests can read reviews but not write them, and reviews need internet (NFR4).

---

## Architecture

```mermaid
flowchart LR
    Browser["Browser<br/>Jinja templates + app.js / restaurant.js / hotel.js / reviews.js"] -->|pages + JSON /api calls| Routes
    subgraph Flask
        Routes["app.py<br/>traveller routes"]
        BP["views/<br/>restaurant + hotel blueprints"]
    end
    Routes --> State
    BP --> State
    Routes --> Auth["views/auth.py<br/>sign up / in / out, Google, demo switch"]
    Auth --> DB
    State["state.py<br/>TripState per traveller + one shared World"] --> Services["services.py · stay_service.py<br/>restaurant_service.py · hotel_service.py<br/>reviews.py · recommender.py"]
    State --> DB[("db.py · SQLite<br/>users · trips · world")]
    Services --> Data["mock_data.py<br/>cities, stays, dining, sights, menu, rooms (PKR)"]
```

- **Separation of concerns:** routes only route, `state.py` owns every change to the data, and the `*_service.py` files hold the business rules.
- **Low coupling between roles:** the owner sides and the traveller side never call each other; they meet only through the shared `World` (one restaurant, one hotel, reviews).
- **One source of truth for docs:** `/flows` renders the Mermaid diagrams straight from `INTERACTIONS.md`.

<p align="center"><img src="docs/screenshots/flow_navigation.png" width="900" alt="App overview diagram rendered at /flows: account, home, tick or untick, search results, itinerary, cancellation and the owner dashboards"></p>

`/flows` starts with this **App overview** and then has one smaller diagram per area (home and trip inputs, ticking and unticking, search results, itinerary, sign-in and access, cancelling a booking, booking statuses, the trip budget and more).

### Project structure

```
TravelCompanion/
├── app.py                 Traveller routes + JSON endpoints, owner-only guard, saving; registers the blueprints
├── helpers.py             Session (signed-in user or guest), sign in / out, JSON helpers
├── db.py                  SQLite: users (hashed passwords, Google id, role), saved trips, the shared world
├── state.py               TripState (server-side session state): traveller, restaurant and hotel operations,
│                          tick / untick, cancellation requests, mock payments
├── services.py            Fares, dining/sight filters, validation, booking window, Google Calendar + .ics
├── stay_service.py        FR3 Match score + top picks, FR4 filters incl. distance to any tourist spot
├── reviews.py             Reviews for stays + restaurants: summaries, sample reviews, write / reply / helpful
├── restaurant_service.py  Hours summary, opening checks, price/offer maths, traveller summary
├── hotel_service.py       Daily rates, occupancy, room availability (incl. rooms held by a cancellation request)
├── recommender.py         Hybrid recommender for the Trending Destinations cards (numpy)
├── guide.py               In-app User Guide (/guide): renders USER_GUIDE.md, only the sections for the user's role
├── notifier.py            Automatic WhatsApp (Twilio / Cloud API) + email (SMTP) for bookings, cancellations, invites
├── budget.py              Trip budget: whole-trip estimate (travel + stays + food) and how each option fits
├── mock_data.py           Cities, landmarks, stays, dining, sights + restaurant and hotel data (PKR)
├── views/
│   ├── auth.py                   Sign-in page, sign up / in / out, Google (Authlib), prototype-bar demo switch
│   ├── restaurant_dashboard.py   Clean Restaurant Dashboard + hours, bookings, cancellation requests, promote, Book table
│   ├── restaurant_menu.py        Menu Management + inline/bulk prices, availability, offers, alert
│   ├── hotel_dashboard.py        Hotel Owner Dashboard + rates, booking alerts, cancellations + fees, desk payments, room status
│   └── owner_context.py          Template data shared by both restaurant screens
├── templates/
│   ├── base.html                 Phone frame, prototype bar, screen-reader bar, bottom nav, toasts, updates
│   ├── login.html                Sign in / Create account / Continue with Google
│   ├── _macros.html              Icons, landmark illustrations, destination card, trip form, why-panel
│   ├── _modals.html              Profile, Password, Share, Calendar [12], Invite, Remove destination, City picker, Map, Reviews
│   ├── _reviews.html             Reviews block (traveller sheet + owner Guest Reviews card)
│   ├── mega.html · minimal.html · results.html · itinerary.html · shared.html · flows.html
│   ├── outbox.html · join.html   Message log (WhatsApp / email) and a bad invite link
│   ├── guide.html                In-app User Guide
│   ├── _itinerary_body.html      Blocks, leg pills and calendar grid (shared with the read-only view)
│   ├── restaurant/               dashboard.html, menu.html, _owner_modals.html, _owner_macros.html
│   └── hotel/                    dashboard.html
├── static/
│   ├── css/app.css
│   ├── js/app.js                 Traveller interactions + shared helpers (window.OTCApp)
│   ├── js/restaurant.js · hotel.js · reviews.js · plan.js
│   └── vendor/mermaid.min.js     (MIT licence)
├── docs/screenshots/             Images used in this README
├── USER_GUIDE.md                 Step-by-step guide for travellers and owners
├── INTERACTIONS.md               Every control: action, result, requirement + Mermaid diagrams
├── .github/workflows/tests.yml   CI: runs the tests on every push and pull request
├── tests/                        pytest suite: unit/, integration/, regression/, e2e/ (+ conftest.py fixtures)
├── check_app.py                  Original script-style checks (kept for now)
├── pytest.ini                    Test paths; browser tests opt-in with -m e2e
├── requirements.txt              Flask, numpy, Authlib, requests, python-dotenv, markdown
├── .env.example                  OTC_SECRET, GOOGLE_CLIENT_ID / SECRET, OTC_DEMO, ... (copy to .env)
└── requirements-dev.txt          + pytest, playwright (tests only)
```

### How state works

`state.py` has two kinds of state:

- **`TripState`, one per traveller.** A guest's lives in server memory for their browser session. A signed-in traveller's is saved as JSON in SQLite (`trips` table) after every change, and loaded again after a restart.
- **`World`, one for everybody:** the restaurant, the hotel and all reviews, saved in SQLite (`world` table). `TripState` exposes its fields under the same names (`state.hotel_bookings`, `state.menu_items`, ...), so owner and traveller code read the same data.

Each owner booking stores which traveller made it (`traveller`), so the owner's answer reaches that traveller's itinerary, payments and updates, whichever browser they use.

- **Traveller (`TripState`):** `start_date`, `end_date`, `from_city`, `to_city`, `adults`, `children_under_10`, `max_budget_pkr`, `saved_itinerary`, `payments`, `accessibility_mode`, `sidebar_open`, `selected_date`. A block ticked from a Trending card carries `trending` (the card ids) and `quick_add` (what the + itself added).
- **Restaurant (`World`):** `restaurant_profile`, `operating_hours`, `recent_orders`, `current_bookings`, `menu_items`, `popular_dishes`, `active_offers`, `active_promotions`, `booking_notification_visible`.
- **Hotel (`World`):** `hotel_profile`, `hotel_rooms`, `room_rates`, `daily_rates`, `hotel_bookings`, `hotel_rate_date`.
- **Reviews (`World`):** `user_reviews` (each with its `author`), `review_replies`.
- **Per traveller, other:** `active_role`, `traveller_updates`, `helpful_votes`, `edit_mode`, `active_leg`, `offline_mode`, `guest`, `profile` (from the account), `calendar_synced`, `invites`, `share_token`.

**Booking statuses.** Hotel bookings and restaurant tables go *Pending* → *Confirmed* / *Declined*. When the traveller removes a booked destination they become *Cancel requested* (the previous status is kept in `cancel_prev`, and a hotel room stays held), then *Cancelled* if the owner approves or back to the previous status if the owner keeps it. A hotel cancellation may set `cancel_fee`, which adds a *Due* entry to `payments`; paying it (mock) marks it *Paid* with a receipt. Walk-in rooms and phone bookings use `paid_at_desk`.

Every button calls a JSON endpoint. The endpoint changes the `TripState` and returns the new values, and the page updates in place. Layout-heavy changes, such as edit mode or deleting a block, reload the page and keep the scroll position. Restarting the server keeps accounts, signed-in travellers' trips and the shared restaurant + hotel (SQLite); only guests' trips are lost.

---

## Requirement coverage

| PRD item                                          | Where                                                                                                                                                                                            |
| ------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| FR1 Location & destination selection              | Trip form (preset list, Q picker, pin + Google Maps, landmark cards)                                                                                                                             |
| Multiple destinations (2–3)                      | **Trip plan**: To + up to 3 more stops with nights each; stop switcher in Search with one-way leg fares, stays, food and sights per stop; the itinerary syncs a block per stop and per leg |
| FR2 Two-way fares in PKR                          | Search → Fares (flight / bus / train / private car, child discount)                                                                                                                             |
| FR3 Stay recommendations                          | Search → Stays: *Recommended for you* + Match % with reasons and a breakdown                                                                                                                  |
| Budget: options displayed accordingly (brief)     | Trip budget in the trip form; every fare, stay and restaurant shows whether it fits; *Within budget only*; Recommended stays prefer fits; Itinerary budget card                     |
| FR4 Filter by price, nearest tourist spot, rating | Price slider, min rating (live, incl. new reviews), type, distance to **any** tourist spot (*Within 1/3/5/10 km*)                                                                        |
| Reviews of stays & restaurants                    | Rating bars, aspect scores, filters, sort, Helpful, write / delete your own; owners reply from **Guest Reviews**                                                                           |
| FR5 Calendar, invite, collaboration               | `[12]` Google Calendar links + `.ics`, Share link, Invite (family members with **Can edit** edit the same trip)                                                                                                                                    |
| FR6 Party size                                    | Adults + Children (under 10)                                                                                                                                                                     |
| FR7 Date filtering                                | Start / return dates, itinerary calendar grid                                                                                                                                                    |
| FR8 Sightseeing with reviews                      | Search → Sights, itinerary Sightseeing tags                                                                                                                                                     |
| FR9 Authentication / guest                        | Profile, sign out to guest, Change Password                                                                                                                                                      |
| FR10 Dining discovery                             | Search → Dining                                                                                                                                                                                 |
| NFR4 Offline                                      | Offline view badges (localStorage cache) + *Simulate offline*                                                                                                                                  |
| NFR6 Landmark visuals                             | Hand-drawn SVG landmark cards, ranked by the recommender with a reason pill                                                                                                                      |
| NFR8 Extensibility                                | Add a city to `mock_data.py` and it appears everywhere                                                                                                                                         |
| Booking window (6 months ahead)                   | One setting, `BOOKING_WINDOW_MONTHS` in `services.py`, used by hotel rates, Calendar, Pre-book and Book table                                                                                |
| Restaurant: show / update timings                 | Op Hours editor (day by day or ranges)                                                                                                                                                           |
| Restaurant: share / update menu                   | Inline prices, per-item and menu-level Change Price, availability, More                                                                                                                          |
| Restaurant: see / promote popular dishes          | Popular Dishes + Promote, Release Offer                                                                                                                                                          |
| Hotel: real-time status, avoid overbooking        | Room Status switches, Daily Rates, occupancy, room held on request                                                                                                                               |
| Hotel: notifications for new bookings             | Bell + Incoming Booking Alerts (accept / decline / view)                                                                                                                                         |
| Traveller: hear back from owners                  | *Awaiting* → *Confirmed / Declined by hotel or restaurant* + update banner                                                                                                                  |
| Remove a destination / cancel a booking           | Un-tick a card or delete a block: Remove / Edit booking instead / Keep sheet; live bookings become cancellation requests the owner approves or keeps                                             |
| Accounts (FR9)                                    | Sign up / sign in with hashed passwords or Google; trip saved to the account; owner-only dashboards; guests browse and plan                                                                      |
| Cancellation fee + payment                        | Hotel approves with no charge, full charge or custom fee; traveller pays in **Payments** (mock, non-refundable); walk-in / phone guests marked *paid at desk*                            |

Out of scope by design: Admin screens, real payments (a mock **Pay** button stands in, with no external API), email verification and password-reset emails.

---

## Testing

### pytest suite

```bash
pip install -r requirements-dev.txt
pytest                 # unit + integration + regression (~860 tests, about 10 s)
pytest tests/unit      # one layer at a time
pytest -m e2e          # opt-in browser tests (needs: python -m playwright install chromium)
```

| Layer       | Folder                 | What it checks                                                                                                                                                                                                                                                                                        |
| ----------- | ---------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Unit        | `tests/unit/`        | Pure logic with no Flask: fares and booking window, hotel rates / occupancy / free rooms, restaurant hours and prices, the stay Match score, reviews, the recommender, and every `TripState` operation (trip plan, itinerary, tick / untick, cancellation requests, fees, payments, owner actions). |
| Integration | `tests/integration/` | Every JSON endpoint and page through Flask's test client: traveller, both owner dashboards, the links between roles, trip plan, reviews, untick and cancellation, payments and offline mode. Covers everything `check_app.py` checks, as independent tests.                                         |
| Regression  | `tests/regression/`  | One test per bug that was found and fixed, so it can't come back.                                                                                                                                                                                                                                     |
| End-to-end  | `tests/e2e/`         | Real headless Chromium clicking through untick → Remove / Edit booking / Keep, the trash icon, the hotel's cancellation fee, the mock Pay sheet, table cancellation and walk-in desk payment. Fails on any console error or browser dialog.                                                          |

Each test gets its own browser session, a fresh temporary database (only the demo accounts) and a fresh shared restaurant + hotel, so tests don't depend on each other or on their order. Tests marked `@pytest.mark.signed_in` start signed in as the demo traveller. Most feature tests run with the owner-login check off; `tests/integration/test_auth.py` and the browser tests run with it on, and cover sign-up, sign-in, hashing, owner-only access, two browsers (traveller + owner), restarts, the demo switch and Google (with a fake Google). Tests use a cheap password hash and skip disk syncs (`OTC_HASH_METHOD`, `OTC_DB_FAST`) only to run fast. Shared fixtures, such as a confirmed Margalla View booking or a booked table, live in `tests/conftest.py`.

Known bugs are kept as tests marked `xfail(strict=True)`, with the reason in the marker; `pytest -rx` lists them (none at the moment). When a bug is fixed, its test starts reporting a failure until the marker is removed, so the fix can't go unnoticed, and the bug gets a test in `tests/regression/`.

### Continuous integration

GitHub Actions (`.github/workflows/tests.yml`) runs on every push and pull request, and from the Actions tab (**Run workflow**):

- **tests:** `pytest` and `python check_app.py` on Python 3.12 and 3.13.
- **e2e:** installs Chromium and runs `pytest -m e2e`. In CI a missing browser fails the job instead of skipping the tests.

The badge at the top of this README shows the result for the latest run.

### Concurrency: the last room

```bash
python scripts/race_last_room.py              # 10 travellers, 1 free room, all at once
python scripts/race_last_room.py --users 25 --rounds 5
```

It starts the app on a throwaway database with exactly one free Standard room at Margalla View Hotel, then fires N pre-bookings from N separate sessions at the same instant. The expected result is 1 booking and N−1 clean "no Standard rooms left" answers (HTTP 400), with no server errors. Before the write lock in `app.py`, a 50 ms pause between "check free rooms" and "create booking" let all 10 travellers book the same room. `tests/regression/test_concurrency.py` runs both cases, with and without that pause, on every push.

### check_app.py

```bash
python check_app.py
```

The original quick check, kept for now: 186 checks in one script, run in order against one session. No server or port is needed. It prints PASS or FAIL per line and the total at the end.

## Deployment notes

- **Set `OTC_DEMO=0`** for real use: no demo accounts on the sign-in page, no prototype-bar role switch, and **Reset** only resets your own trip.
- **Set `OTC_SECRET`** to a long random string (`python -c "import secrets; print(secrets.token_hex(32))"`). It signs the login cookie; with `OTC_DEMO=0` the app refuses to start without it.
- **Behind HTTPS, set `OTC_SECURE_COOKIES=1`** so the login cookie is only sent over HTTPS. Cookies are already `HttpOnly` and `SameSite=Lax`, and the API only accepts JSON, which together block cross-site form posts.
- **One worker process only.** The shared restaurant + hotel are kept in memory and saved to SQLite after each change, so several workers would overwrite each other. With gunicorn: `gunicorn app:app --workers 1 --threads 4`. Threads are safe: every change (POST) holds one lock in `app.py` from its first check until it is saved, so two travellers can't both take the last room; page loads stay parallel. Several processes or servers would need a real database lock instead (e.g. PostgreSQL row locks).
- **Back up `instance/travel.db`** (or point `OTC_DB` at a persistent disk): it holds the accounts, saved trips and the shared restaurant + hotel. Guests' trips are in memory and are lost on restart.

## Assumptions

- **Opening hours** follow the Menu Mgmt sketch (Mon 9–5, Tue 10–5, Wed 11–5, Sat 9am–12am). Thu, Fri and Sun were not on paper, so they use the Dashboard sketch (9–5 weekdays, 8am–12am weekends).
- **"Clean Restaurant"** is the layout name; the restaurant is *Ali's Kitchen*.
- **Row tick boxes** in Menu Mgmt select rows for Change Price / Promote / Release Offer; each row also has its own Available switch.
- **Fish Fry, Steamy Kebab, Cold drink and Shake** (from Popular Dishes and Recent Orders) sit behind **More**, so order bills add up from menu prices.
- **Hotel rates** are in PKR (the sketch shows $), and booking dates are relative to today (sketch: Dec 3 and Dec 4–6). "Rm 12" on the sketch is read as Rm 112.
- **Accounts:** new sign-ups are travellers; the two owner accounts are created with the app (there is one restaurant and one hotel). There is no email verification or password-reset email yet.
- **Payments** are mock and hotel-only. Pre-booking and the hotel confirming charge nothing; the only charge is a cancellation fee the hotel chooses when approving (none, the full stay, or a custom amount up to the stay total). Paid fees are not refunded. Restaurant tables are never charged.
- **Walk-in and phone guests** pay at the hotel desk (cash or cheque), so the owner records it with **Mark paid at desk**; only online guests use the in-app **Pay** button.
- **Un-ticking a card always asks first**, even when only the + is in that stop, so nothing is removed by a stray tap.
- **Recommender activity** is synthetic: 45 days of sample events that follow the current season, kept in memory.
