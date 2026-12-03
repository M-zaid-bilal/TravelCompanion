# Our Travel Companion v1.0.0 — Customer Interaction Specification

Scope: Customer (Traveler) flow only. Hotel Owner, Restaurant Owner and Admin screens are out of scope for this prototype.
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
