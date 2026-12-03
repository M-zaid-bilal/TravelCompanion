# Our Travel Companion v1.0.0 — Interaction Specification

Scope: Customer (Traveler) flow (sections 1–6), Restaurant Owner / Vendor (sections 7–8), Hotel Owner (section 9) and the links between them (section 10). Admin screens are out of scope.
Each row lists the control, what the user does, what the system does (state change + visible feedback), and the PRD requirement it traces to.

State keys referred to below live in `state.py → TripState`: `start_date`, `end_date`, `from_city`, `to_city`, `adults`, `children_under_10`, `saved_itinerary`, `accessibility_mode`, `sidebar_open`, `selected_date`, plus `edit_mode`, `active_leg`, `offline_mode`, `guest`, `calendar_synced`, `invites`.

---

## 1. Shared trip inputs (Mega + Minimalist)

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 1.1 | Start date `[calendar]` | Pick a date | `start_date` saved. If it passes the return date, `end_date` moves with it. Return picker's minimum updates. | FR7 |
| 1.2 | Return date `[calendar]` | Pick a date | `end_date` saved. Earlier than start shows "Return date must be on or after the start date." with a red outline; state is not changed. | FR7 |
| 1.3 | From / To text field | Type a city name (autocomplete list) | Name is matched to the preset list and `from_city` / `to_city` saved. Unknown names show an inline error. From = To is rejected. | FR1 |
| 1.4 | **Q** (search) icon | Tap | Opens the *Choose city* sheet: searchable list grouped Pakistan / International with airport codes. Tapping a city fills the field, saves state, closes the sheet. | FR1 |
| 1.5 | **Pin** icon | Tap | Opens the *Location preview* sheet with an embedded Google Map of the chosen city and an *Open Google Maps* link. *Use my location* asks for geolocation and fills the nearest supported city. | FR1 |
| 1.6 | Adults / Children steppers | Tap − / + or type | `adults` (1–9) and `children_under_10` (0–6) saved. Limits show a toast. Fares and room counts on Results use these values. | FR6 |
| 1.7 | Trip summary + **Search** | Read / tap | Summary line updates live ("Karachi → Lahore · 03 Dec–06 Dec · 2 adults + 1 child"). Search opens the Results view. | FR1, FR7 |

## 2. View 1 — Customer Mega View

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 2.1 | International cards (Dubai · Burj Khalifa, China · Great Wall, Saudi Arabia · Kaaba, Japan, USA) | Tap card | `to_city` set to the card's city. Dates and people are kept. Card gets a green outline, the Search box flashes, toast offers *See results*. | FR1, NFR6 |
| 2.2 | Local cards (Karachi · Quaid's Mausoleum, Lahore · Minar-e-Pakistan, Islamabad · Faisal Masjid, Swat, Gilgit, Naran · Lake Saif-ul-Mulook) | Tap card | Same as 2.1. Choosing the city you are travelling *from* is rejected with a toast. | FR1, NFR6 |
| 2.3 | Utility column · **Profile** | Tap | Profile sheet: edit name / mobile (validated), sign out to guest, link to Change Password. | FR9 |
| 2.4 | Utility column · **Change Password** | Tap | Password sheet with show/hide, strength meter, rules (8+ chars, letters + number, must differ, must match). Success closes the sheet with a toast. | FR9 |
| 2.5 | Utility column · **Share Itinerary** | Tap → *Create share link* | Creates a read-only `/share/<token>` link with Copy, WhatsApp, Email, Preview and `.ics` download. | FR5 |
| 2.6 | Utility column · **[12] Calendar** | Tap → tick consent → *Connect & sync* | Without consent: inline error. With consent: `calendar_synced = true`, one Google Calendar event link per itinerary block, `.ics` download, Disconnect. | FR5 |
| 2.7 | Utility column · **Invite** | Enter email or 03XX mobile, choose *Can view* / *Can edit* | Validated; invite appended to the member list as *Pending*; duplicates rejected; ✕ removes. | FR5 |

## 3. View 2 — Customer Minimalist View

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 3.1 | Smart defaults | Open the view | Dates prefilled today → today + 3; people 2 adults + 1 child (under 10). | FR6, FR7 |
| 3.2 | **Access** button | Tap | `accessibility_mode` toggles: larger text (≈125%), high contrast, thicker borders and focus rings, two-column cards, and the black **screen-reader bar** at the top. The bar announces every focused or tapped control (label, role, state). Tick *Speak* to read it aloud with the browser's speech engine. | Usability (non-technical users) |
| 3.3 | Top-3 cards per section | View | International: Dubai, China, Saudi Arabia. Local: Swat, Lahore, Islamabad. | NFR6 |
| 3.4 | **… More** | Tap | Reveals the remaining cards (Japan, USA / Karachi, Gilgit, Naran); label becomes *Less*; `aria-expanded` updates. | NFR8 |
| 3.5 | **+** quick-add on a card | Tap | Adds that destination as an itinerary block for the current dates (with its landmark as a sightseeing stop). Icon turns into a green ✓, pops, the Itinerary badge goes up and a toast links to the itinerary. A second tap says it is already added. | FR3, FR8 |
| 3.6 | Card picture | Tap | Same as 2.1 (auto-fill To). | FR1 |
| 3.7 | **Profile icon** | Tap | `sidebar_open` toggles. Sidebar slides in with Profile, Change Password, Share, Calendar, Invite, Close. **Collision rule:** while it is open, cards 2 and 3 of every row are hidden (CSS `nth-child(3n+2), (3n+3)`), the grid becomes one column, and a hint explains why. Closing restores all cards. | Layout rule |

## 4. Search Results View

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 4.1 | Header chip / Edit | Tap Edit or back | Returns to the last home view with inputs intact. | — |
| 4.2 | Tabs: Fares · Stays · Dining · Sights | Tap | Switches panel; URL `?tab=` updates so refresh keeps the tab. | — |
| 4.3 | Fare cards | View | Two-way PKR estimates for the whole party. Flights (domestic or international carriers), Daewoo / Faisal Movers buses, Pakistan Railways trains, and private car for northern areas. Children under 10 pay 75% (flights) or 50% (bus/train). Cheapest is tagged. | FR2, FR6 |
| 4.4 | Fare **Add** | Tap | Adds an outbound transit block on the start date and a return block on the end date. | FR2 |
| 4.5 | Stay filters: Sort (price / nearest tourist spot / rating), Type, Min rating, Max price slider | Change | Page reloads with filtered and sorted stays; slider shows the live value. | FR3, FR4 |
| 4.6 | Stay **Save** / **Pre-book** | Tap | Adds the stay to that city's block with check-in / check-out events; status *Saved* or *Pre-booked*. Button turns into ✓. | FR3 |
| 4.7 | Dining cuisine chips + **Add** | Tap | Filters restaurants; Add puts the restaurant into the city block's Dining list. | FR10 |
| 4.8 | Sights reviews + **Add** | Expand / tap | Shows user reviews; Add appends the sight to the city block's Sightseeing tags. | FR8 |
| 4.9 | Empty states | No destination / offline | No destination: quick destination chips. Offline: explains that search needs internet and links to the saved itinerary. | NFR4 |

## 5. Customer Itinerary View

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 5.1 | Header | View | Overall range (e.g. 27/08/2026 – 18/09/2026) computed from all blocks. | FR7 |
| 5.2 | **Edit** toggle | Tap | `edit_mode` toggles (label becomes *Done*). Edit shows ✕ on events, sightseeing and dining chips, an *Add stop* field with suggestions, a notes box with Save, and a delete button per block. | FR5 |
| 5.3 | **[12]** Add to Calendar | Tap | Same flow as 2.6. | FR5 |
| 5.4 | **Share** | Tap | Same flow as 2.5. | FR5 |
| 5.5 | Location pills (ISB, Lhr, Pesh, Khi - ISB, Pesh - Khi) | Tap | `active_leg` set: other blocks dim, view scrolls to the first matching block. Tap again or *All* to clear. Transit pills are dashed. | FR1 |
| 5.6 | Date blocks | View | Grouped by date range with leg colour, stay line ("4 Night stay · Serena Hotel Islamabad · Booked"), timeline of dated events, Sightseeing tags, Dining tags, notes. | FR3, FR8, FR10 |
| 5.7 | **Offline view** badge | Tap | Toggles whether the block is cached. Cached blocks are written to the browser's `localStorage`; the footer shows "3 of 5 blocks saved…". | NFR4 |
| 5.8 | Bottom calendar grid (6 columns, 24 days per page, ◀ ▶) | Tap a date | `selected_date` saved. If a block covers it: scroll to the block, highlight it and that day's events, and show *＋ Add for <date>* and *↓ Calendar*. If nothing is planned: open the Day sheet directly. Tapping the selected date again also opens the Day sheet. | FR7 |
| 5.9 | Day sheet | Choose type, time, text (+ city on a free day) → Add | Item is added to the block for that date (or a new one-day block is created), the page refreshes and the sheet reopens on the same day. Items listed in the sheet can be removed. | FR5 |
| 5.10 | Shared link view | Open `/share/<token>` | Read-only copy: pills and grid work, edit controls hidden. | FR5 |

## 6. Cross-cutting states

| # | State | Trigger | Behaviour | Req. |
|---|-------|---------|-----------|------|
| 6.1 | Guest | Profile → *Sign out (guest)* | Browsing, search and adding to the itinerary still work. Share, Invite, Calendar and Change Password show "Sign in to use this" and open Profile. | FR9 |
| 6.2 | Offline | Prototype bar → *Simulate offline* | Offline banner; Results shows the offline empty state; Share / Invite / Calendar / Password / fare add return "You are offline". The itinerary stays fully viewable. | NFR4 |
| 6.3 | Reset | Prototype bar | *Reset sample trip* restores the sketch's itinerary; *Start empty trip* clears it. | — |

## 7. Restaurant Owner · Clean Restaurant Dashboard (`/restaurant`)

Restaurant: **Ali's Kitchen, Clifton, Karachi** (owner Ali). "Clean Restaurant" is the name of the layout, not the restaurant.
State keys: `active_role`, `restaurant_profile`, `operating_hours`, `recent_orders`, `current_bookings`, `popular_dishes`, `active_promotions`, `booking_notification_visible`.

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 7.1 | Greeting "Hi Ali," + top-right box | Tap *Menu Mgmt* / *Promote* / *Manage Reservations* | Opens Menu Management, opens the Promote sheet, or scrolls to Current Bookings. | — |
| 7.2 | Op Hours + **Edit** | Tap Edit | Day-by-day editor (opens / closes / closed per day). *Set several days at once* fills a range, e.g. Mon–Wed 10am–5pm. Save validates times and updates `operating_hours`; the summary regroups days with the same hours ("Mon–Wed: 10am – 5pm"). 12:00 AM closing = midnight. | Owner story: show and update timings |
| 7.3 | Recent Orders table | View | Order ID, time, itemised details with quantities, bill and status. Cancelled orders are struck through with a red *Cancelled* chip. | — |
| 7.4 | Popular Dishes · **Promote** / **Promo** | Tap | Promote sheet (pre-ticked dishes, 1/3/7/14 days, audience). Creates an active promotion: dish gets a *Promoted* badge, a *Live* line with **Stop** appears, travellers see "Promoted: …" on the Dining card. Sold-out dishes can't be promoted. | Owner story: promote most-viewed dishes |
| 7.5 | Current Bookings · **Confirm all bookings** | Tap | Every *Pending* booking becomes *Confirmed*; button turns into a disabled *All confirmed*; toast reports how many changed. | — |
| 7.6 | Booking row · Confirm / Decline | Tap | Changes that booking only. Bookings outside the day's opening hours show a ⚠ warning (the sample 8am booking on a 9am day). | — |
| 7.7 | **Preview as traveller** | Tap | Sets a trip to Karachi and opens Search → Dining so the owner sees their live card. | — |

## 8. Restaurant Owner · Menu Management (`/restaurant/menu`)

State keys: `menu_items`, `active_offers`, `active_promotions`, `booking_notification_visible`.
Wireframe notes (also in code comments): the Menu Management dialog is drawn **expanded**, so prices are edited **inline**; each product has its own compact **change price** button, and the menu as a whole has **Change Price** and **Promote**.

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 8.1 | Operating Hours box + Edit | Tap Edit | Same editor as 7.2. Today's row is highlighted. | — |
| 8.2 | Live booking alert ("XYZ booked a table of 2 …") | **Hide Notification** / **Show booking alert** / **Manage Bookings** | Toggles `booking_notification_visible` (kept after reload). Manage Bookings opens the dashboard at Current Bookings. A new traveller booking shows the alert again. | Owner story: booking notifications |
| 8.3 | Most Popular Dishes · Promote | Tap | Same as 7.4. | — |
| 8.4 | Inline price fields (Single / Family, 6 Pcs / 12 Pcs, Single / Double / Family) | Type a price, press Enter or leave the field | Saved straight away; field flashes green; toast "Biryani (Single): PKR 300 → PKR 320". Invalid prices (below PKR 10 or above 50,000) flash red and revert. | Owner story: update menu |
| 8.5 | Row ✎ (per-item change price) | Tap | Sheet with every portion of that dish plus −10% / −5% / +5% / +10% nudges; Save updates all portions. | — |
| 8.6 | Row tick box | Tick | Selects the row for menu-level actions; the "n ticked" counter updates; *Tick all* / *Clear*. | — |
| 8.7 | Row **Available** switch | Toggle | Marks the dish available or sold out (name struck through). Travellers see "Sold out today: …". | — |
| 8.8 | Top bar **Change Price** | Tap → choose scope, % or PKR, value | Preview of new prices; applies to ticked rows or the whole menu; prices rounded to PKR 10. | — |
| 8.9 | Top bar **Promote** | Tap | Promote sheet with the ticked rows pre-selected (asks to tick first if none). | — |
| 8.10 | **More** | Tap | Reveals *Fish & Grill* (Fish Fry, Steamy Kebab) and *Beverages* (Cold drink, Shake). | NFR8 |
| 8.11 | **Release Offer** | Tap → name, 5–50% slider, duration, items | Live preview of discounted prices. Creates an active offer: rows show "−15%" and the price after the offer; travellers see the offer on the Dining card and the discounted Biryani price. **End** stops it. | Owner story: attract travellers |

## 9. Hotel Owner Dashboard (`/hotel`)

Hotel: **Margalla View Hotel, F-7, Islamabad** (owner Sana Malik), 24 rooms (10 Standard, 8 Deluxe, 6 Suite).
The sketch shows $ rates; the app is PKR-based, so $120 / $180 / $260 became PKR 12,000 / 18,000 / 26,000 and the ±$10 steps became ±PKR 500.
State keys: `hotel_profile`, `hotel_rooms`, `room_rates`, `daily_rates`, `hotel_bookings`, `hotel_rate_date`.

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 9.1 | Tabs **Dashboard · Rooms · Calendar** | Tap | Switches section (also in the bottom navigation). | — |
| 9.2 | 🔔 with count | Tap | Sheet with every booking (pending ones can be accepted / declined; others show their status). Count = pending bookings. | Hotel story: notifications for new bookings |
| 9.3 | Profile icon | Tap | Hotel profile and **Preview as traveller** (sets a trip to Islamabad and opens Search → Stays). | — |
| 9.4 | Real-Time Occupancy | View / *overview ›* | Bar and "75% (18 of 24 rooms)", free and closed counts, per-type bars. Updates whenever a room changes. *overview ›* opens Rooms. | Hotel story: real-time status |
| 9.5 | Incoming Booking Alerts | ✓ / ✕ / **View** / *view all ›* | ✓ confirms (room becomes Booked if the stay starts today), ✕ declines (a held room is released), View shows guest, phone, room, dates, nights, total at the current rates. Handled bookings can't be decided twice. | Hotel story: confirm quickly |
| 9.6 | Daily Rates Controls · **Date ▾** | Pick one of the next 14 days | Loads the saved rates for that date. | FR7 |
| 9.7 | −500 / rate / +500 per room type | Tap or type | Draft changes are highlighted until applied. | — |
| 9.8 | **Apply Rates** | Tap | Validated (PKR 1,000–500,000; Standard < Deluxe < Suite). Saves a per-date override (marked *custom*). Travellers see the new Standard rate for that start date. | Hotel story: avoid overbooking / pricing |
| 9.9 | **Reset** | Tap | Removes that date's overrides; base rates return. | — |
| 9.10 | Room Status cards | ON/OFF switch on a free room | ON = open for sale, OFF = closed (not sold to travellers). Booked rooms show 🔒 and can't be closed. | Hotel story: avoid overbooking |
| 9.11 | Room card › | Tap | Room sheet: status, next booking; actions depend on status (Walk-in, Check out guest, Close for maintenance, Mark available). | — |
| 9.12 | Rooms tab | Filter chips + type | All 24 rooms filtered by Available / Occupied / Closed and room type. | — |
| 9.13 | Calendar tab | Tap a day | Next 14 days with arrivals, confirmed guests in house and the rates per type (custom rates highlighted); tapping a day opens Daily Rates for it. | FR7 |

## 10. Links between the Traveller and Owner sides

| # | Traveller does | Owner sees |
|---|----------------|-----------|
| 10.1 | Search → Dining in Karachi | Ali's Kitchen card shows today's hours (from `operating_hours`), live Biryani price (with any offer), *Promoted* dishes, offers and sold-out dishes. |
| 10.2 | **Book table** on Ali's Kitchen | Must be inside that day's opening hours. Creates a *Pending* booking in Current Bookings and re-opens the live alert in Menu Mgmt. |
| 10.3 | Search → Stays in Islamabad | Margalla View Hotel shows *Live rate* (Daily Rates for the trip's start date) and Standard rooms left for the trip dates (*Sold out* disables Pre-book). |
| 10.4 | **Pre-book** Margalla View Hotel | A free Standard room is assigned; a *Pending* alert appears in Incoming Booking Alerts (room *Held* if the stay starts today) and the bell count goes up. |

## 11. Trending Destinations recommender (Mega + Minimalist)

The landmark cards are no longer in a fixed order. `recommender.py` ranks them with a hybrid score:
**S(u, d, c) = w1·Trend(d, t) + w2·ContextMatch(d, c) + w3·UserSim(u, d)**.

| Signal | What it uses | Notes |
|--------|--------------|-------|
| Trend | Views, searches, itinerary adds and bookings across all users, with exponential time decay (0.08 per day, half-life ≈ 9 days), compressed with log1p and scaled to 0–1 | Platform-wide log, seeded with 45 days of synthetic activity that follows the current season |
| ContextMatch | 40% season of the start date, 30% party (family score if children under 10, otherwise adult-leaning), 15% budget, 15% two-way fare from the From city | Over-budget destinations score 0.4 on budget; your own From city is scaled down ×0.3 |
| UserSim | 60% cosine similarity between the destination vector (tags, family score, international flag, daily cost) and your history; 40% item-to-item collaborative filtering from past itineraries | History = cities in your itinerary (+2) and your clicks (view 1, search 1, add 3, booking 5) |

Weights: **cold start** (no history) 0.50 / 0.50 / 0; **with history** 0.35 / 0.35 / 0.30.

| # | Control | User action | System response / state change | Req. |
|---|---------|-------------|--------------------------------|------|
| 11.1 | Trending cards | Open Mega or Minimalist | Cards are shown in ranked order per section. Minimalist shows the top 3 and **More** reveals the rest in ranked order; Mega shows all. | NFR6, NFR8 |
| 11.2 | Reason pill under each landmark | View | One honest reason: *Your departure city*, *Above your budget*, *In your plans*, *Matches your trip style*, *Often paired with …*, *Peak season pick*, *Top-rated for families*, *Trending this week*, *Off-peak, fewer crowds* or *Easy reach from …*. | Explainability |
| 11.3 | Dates / people / From | Change | `/api/recommendations` is called and the cards re-order in place with a short animation; pills update. | FR6, FR7 |
| 11.4 | **Budget** (new, optional) | Type a PKR amount or clear it | Saved as `max_budget_pkr` (PKR 5,000 – 10,000,000, blank = no limit). Destinations whose cheapest two-way fare for the party is above it drop and show *Above your budget*. | PRD assumption 7 |
| 11.5 | **+** quick-add / card tap / search / pre-book | Tap | Logged as add / view / search / booking for both Trend (everyone) and UserSim (you). The first + switches from cold start to personalised. | — |
| 11.6 | "Why this order?" panel (beside the phone) | View | Rank, T, C, U and final score for every card, and whether you are in cold start. | — |

---

## Flow diagrams

### Customer navigation flow
How a traveller moves between the two home layouts, search results, the itinerary and the utility panel.

```mermaid
flowchart TD
    Start([Open app]) --> Home{Home layout}
    Home -->|View 1| Mega["Customer Mega View"]
    Home -->|View 2, default| Min["Customer Minimalist View<br/>smart defaults"]
    Mega --> Inputs["Trip inputs<br/>Dates · From · To · People"]
    Min --> Inputs
    Inputs -->|Q icon| Picker["City picker sheet"]
    Inputs -->|Pin icon| Map["Google Maps preview"]
    Picker -->|choose city| Inputs
    Map -->|use my location| Inputs
    Mega -->|tap landmark card| Fill["Auto-fill To<br/>keep Dates + People"]
    Min -->|tap landmark card| Fill
    Min -->|tap + on card| Quick["Quick-add block<br/>icon becomes ✓, badge +1"]
    Fill --> Search["Search CTA flashes"]
    Inputs --> Search
    Search --> Results["Search Results"]
    Results --> Fares["Fares, two-way PKR<br/>FR2"]
    Results --> Stays["Stays + filters<br/>FR3 / FR4"]
    Results --> Dining["Dining<br/>FR10"]
    Results --> Sights["Sights + reviews<br/>FR8"]
    Fares -->|Add| Itin["Itinerary View"]
    Stays -->|Save / Pre-book| Itin
    Dining -->|Add| Itin
    Sights -->|Add| Itin
    Quick --> Itin
    Mega -->|utility column| Util["Profile · Change Password · Share · Calendar 12 · Invite"]
    Min -->|profile icon sidebar| Util
    Itin -->|12 / Share| Util
```

### Search to itinerary sequence
Request/response path for picking a landmark, searching, filtering stays and pre-booking.

```mermaid
sequenceDiagram
    actor U as Traveller
    participant UI as Browser (Jinja + JS)
    participant F as Flask app.py
    participant S as state.py
    participant SV as services.py
    U->>UI: Tap the Lahore landmark card
    UI->>F: POST /api/destination/select
    F->>S: to_city = lahore, dates and people unchanged
    F-->>UI: to_name, summary, results_url
    UI-->>U: To filled, Search flashes, toast "See results"
    U->>UI: Tap Search
    UI->>F: GET /results
    F->>SV: estimate_fares, filter_stays, filter_dining, sights_for
    F-->>UI: Results page with four tabs
    U->>UI: Stays tab, sort by nearest tourist spot
    UI->>F: GET /results?tab=stays&sort=nearest
    F-->>UI: Re-sorted stays
    U->>UI: Tap Pre-book
    UI->>F: POST /api/itinerary/add (type stay, prebook)
    F->>S: add_stay creates or updates the Lahore block
    F-->>UI: message, count
    UI-->>U: Button shows ✓ Pre-booked, badge +1
```

### Minimalist view UI states
Progressive disclosure, the sidebar collision rule and accessibility mode.

```mermaid
stateDiagram-v2
    [*] --> Collapsed: open View 2 with smart defaults
    Collapsed --> Expanded: tap More
    Expanded --> Collapsed: tap Less
    Collapsed --> SidebarOpen: tap profile icon
    Expanded --> SidebarOpen: tap profile icon
    SidebarOpen --> Collapsed: Close menu or profile icon
    state SidebarOpen {
        [*] --> CardsTrimmed
        CardsTrimmed: cards 2 and 3 of every row hidden
        CardsTrimmed --> UtilitySheet: Change Password, Share, Calendar or Invite
        UtilitySheet --> CardsTrimmed: close sheet
    }
    state AccessMode {
        [*] --> Off
        Off --> On: tap Access
        On --> Off: tap Access
        On: large font, high contrast, screen-reader bar
    }
```

### Itinerary interactions
Leg filtering, the bottom calendar grid, edit mode and collaboration actions.

```mermaid
flowchart TD
    View["Itinerary View"] -->|tap leg pill| Filter["Dim other legs<br/>scroll to first block"]
    Filter -->|tap again or All| View
    View -->|tap date cell| Covered{"Block covers<br/>this date?"}
    Covered -->|yes| Highlight["Highlight block + day events<br/>show Add for date"]
    Covered -->|no| Sheet["Day sheet<br/>pick city, add item"]
    Highlight -->|Add for date or tap date again| Sheet
    Sheet -->|Add| Save["POST /api/itinerary/day-item"]
    Save --> View
    View -->|Edit| Edit["Edit mode"]
    Edit -->|remove event, stop, dining or block<br/>save notes| Edit
    Edit -->|Done| View
    View -->|12| Cal["Consent, sync<br/>Google Calendar links + .ics"]
    View -->|Share| Share["Read-only link<br/>WhatsApp · Email · Preview"]
    View -->|Offline badge| Cache["Toggle cached block<br/>NFR4"]
```

### Guest and offline gating
Which actions stay available when the traveller is a guest or has no connection.

```mermaid
flowchart TD
    Action["User taps an action"] --> Kind{"Action type"}
    Kind -->|Browse, search, add to itinerary| Online{"Offline?"}
    Kind -->|Share, Invite, Calendar, Password| Guest{"Guest?"}
    Guest -->|yes| SignIn["Toast: sign in to use this<br/>open Profile"]
    Guest -->|no| Online
    Online -->|no| Do["Perform action, update state, toast"]
    Online -->|yes, needs network| Block["Toast: you are offline<br/>saved itinerary still available"]
    Online -->|yes, itinerary view| Cached["Show cached blocks"]
```

### Restaurant owner flow
How Ali moves between the Clean Restaurant Dashboard, Menu Management and the sheets, and what reaches travellers.

```mermaid
flowchart TD
    Dash["Clean Restaurant Dashboard<br/>Hi Ali"] -->|Edit| Hours["Hours editor<br/>day by day or range"]
    Menu["Menu Management<br/>expanded dialog"] -->|Edit| Hours
    Hours -->|Save| Summary["Grouped summary<br/>Mon–Wed: 10am – 5pm"]
    Dash -->|Menu Mgmt| Menu
    Dash -->|Promote or Promo| Promote["Promote sheet<br/>dishes, days, audience"]
    Menu -->|Promote| Promote
    Dash -->|Confirm all bookings| Confirmed["Pending → Confirmed"]
    Dash -->|Manage Reservations| Bookings["Current Bookings<br/>confirm or decline one"]
    Menu -->|type in a price cell| Inline["Inline save + green flash"]
    Menu -->|row pencil| ItemPrice["Change price of one dish"]
    Menu -->|tick rows + Change Price| Bulk["Change by % or PKR"]
    Menu -->|tick rows + Release Offer| Offer["Offer: name, %, days"]
    Menu -->|Hide Notification| Alert["Booking alert hidden<br/>Show booking alert restores"]
    Promote --> Traveller["Traveller Dining card<br/>Promoted, offers, price, hours"]
    Offer --> Traveller
    Inline --> Traveller
    Summary --> Traveller
```

### Traveller booking reaches the owners
Sequence for a traveller booking a table at Ali's Kitchen and pre-booking Margalla View Hotel.

```mermaid
sequenceDiagram
    actor T as Traveller
    participant UI as Browser
    participant F as Flask (blueprints)
    participant S as state.py
    actor R as Restaurant owner
    actor H as Hotel owner
    T->>UI: Dining, Ali's Kitchen, Book table 4 people at 3:30pm
    UI->>F: POST /api/restaurant/book
    F->>S: check opening hours, add_booking (Pending)
    F-->>UI: Table requested
    R->>F: GET /restaurant/menu
    F-->>R: Live alert "Guest booked a table of 4"
    R->>F: POST /api/restaurant/bookings/confirm-all
    T->>UI: Stays, Margalla View Hotel, Pre-book
    UI->>F: POST /api/itinerary/add (stay, prebook)
    F->>S: add_hotel_booking assigns a free Standard room
    F-->>UI: Pre-booked, Rm 108
    H->>F: GET /hotel
    F-->>H: Bell count +1, new Incoming Booking Alert
    H->>F: POST /api/hotel/bookings/decide (accept)
    F->>S: Confirmed, room Booked (online)
```

### Hotel room states
How one room changes status from the Room Status cards, booking alerts and the room sheet.

```mermaid
stateDiagram-v2
    [*] --> Available
    Available --> Closed: switch OFF / close for maintenance
    Closed --> Available: switch ON / mark available
    Available --> Held: traveller pre-books for today
    Held --> BookedOnline: owner accepts alert
    Held --> Available: owner declines alert
    Available --> Booked: walk-in
    Booked --> Available: check out guest
    BookedOnline --> Available: check out guest
```

### Recommender pipeline
How a trip context and the event logs become the ranked Trending Destinations cards.

```mermaid
flowchart TD
    Inputs["Trip inputs<br/>dates · From · adults · children · budget"] --> Ctx["ContextMatch<br/>season 40% · party 30%<br/>budget 15% · fare from From 15%"]
    Events[("Platform event log<br/>view · search · add · booking")] --> Trend["Trend<br/>time-decayed activity, log1p, 0–1"]
    History["Your itinerary cities + your clicks"] --> Cold{"Any history?"}
    Cold -->|no: cold start| W1["Weights 0.50 · 0.50 · 0"]
    Cold -->|yes| User["UserSim<br/>60% cosine on feature vectors<br/>40% item-to-item CF"]
    User --> W2["Weights 0.35 · 0.35 · 0.30"]
    Trend --> Score["S = w1·Trend + w2·Context + w3·UserSim"]
    Ctx --> Score
    W1 --> Score
    W2 --> Score
    Score --> Rank["Rank per section<br/>International · Local"]
    Rank --> Cards["Cards re-ordered + reason pills<br/>Minimalist: top 3 + More"]
    Cards -->|tap, +, search, pre-book| Events
    Cards -->|tap, +| History
```
