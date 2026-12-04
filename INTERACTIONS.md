# Our Travel Companion v1.0.0 — Interaction Specification

Scope: Customer (Traveler) flow (sections 1–6), Restaurant Owner / Vendor (sections 7–8), Hotel Owner (section 9), the links between them (section 10), the destination recommender (section 11), multi-destination trip plans (section 12) and reviews for stays and restaurants (section 13). Admin screens are out of scope.
Each row lists the control, what the user does, what the system does (state change + visible feedback), and the PRD requirement it traces to.

State keys referred to below live in `state.py → TripState`: `start_date`, `end_date`, `from_city`, `to_city`, `adults`, `children_under_10`, `saved_itinerary`, `accessibility_mode`, `sidebar_open`, `selected_date`, plus `edit_mode`, `active_leg`, `offline_mode`, `guest`, `calendar_synced`, `invites`, `max_budget_pkr`, the trip plan (`stops`, `to_nights`, `active_stop`) and reviews (`user_reviews`, `review_replies`, `helpful_votes`).

Booking window: tables, hotel pre-bookings and hotel rates accept dates from today up to **6 months ahead** (`services.BOOKING_WINDOW_MONTHS`).

---

## 1. Shared trip inputs (Mega + Minimalist)

| #   | Control                                    | User action                           | System response / state change                                                                                                                                                                                                                                                | Req.     |
| --- | ------------------------------------------ | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------- |
| 1.1 | Start date `[calendar]`                  | Pick a date                           | `start_date` saved. If it passes the return date, `end_date` moves with it. Return picker's minimum updates.                                                                                                                                                              | FR7      |
| 1.2 | Return date `[calendar]`                 | Pick a date                           | `end_date` saved. Earlier than start shows "Return date must be on or after the start date." with a red outline; state is not changed.                                                                                                                                      | FR7      |
| 1.3 | From / To text field                       | Type a city name (autocomplete list)  | Name is matched to the preset list and `from_city` / `to_city` saved. Unknown names show an inline error. From = To is rejected. On a trip plan, From can't be one of the stops and To can't repeat a later stop. From can also be changed in the Trip plan sheet (12.2). | FR1      |
| 1.4 | **Q** (search) icon                  | Tap                                   | Opens the *Choose city* sheet: searchable list grouped Pakistan / International with airport codes. Tapping a city fills the field, saves state, closes the sheet.                                                                                                          | FR1      |
| 1.5 | **Pin** icon                         | Tap                                   | Opens the *Location preview* sheet with an embedded Google Map of the chosen city and an *Open Google Maps* link. *Use my location* asks for geolocation and fills the nearest supported city.                                                                          | FR1      |
| 1.6 | Adults / Children steppers                 | Tap − / + or type                    | `adults` (1–9) and `children_under_10` (0–6) saved. Limits show a toast. Fares and room counts on Results use these values.                                                                                                                                             | FR6      |
| 1.7 | **Stops** row (shown once To is set) | Tap *Add stop* / *Edit trip plan* | Opens the Trip plan sheet (section 12). With more than one destination the row lists the route with nights, e.g. "Islamabad (3n) → Gilgit (2n)".                                                                                                                             | FR1      |
| 1.8 | Trip summary + **Search**            | Read / tap                            | Summary line updates live ("Karachi → Lahore · 03 Dec–06 Dec · 2 adults + 1 child", or the whole route on a trip plan: "Karachi → Islamabad → Gilgit → Karachi"). Search opens the Results view.                                                                       | FR1, FR7 |

## 2. View 1 — Customer Mega View

| #   | Control                                                                                                                                        | User action                                                    | System response / state change                                                                                                                              | Req.      |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | --------- |
| 2.1 | International cards (Dubai · Burj Khalifa, China · Great Wall, Saudi Arabia · Kaaba, Japan, USA)                                            | Tap card                                                       | `to_city` set to the card's city. Dates and people are kept. Card gets a green outline, the Search box flashes, toast offers *See results*.             | FR1, NFR6 |
| 2.2 | Local cards (Karachi · Quaid's Mausoleum, Lahore · Minar-e-Pakistan, Islamabad · Faisal Masjid, Swat, Gilgit, Naran · Lake Saif-ul-Mulook) | Tap card                                                       | Same as 2.1. Choosing the city you are travelling *from* is rejected with a toast.                                                                        | FR1, NFR6 |
| 2.3 | Utility column · **Profile** | Tap | Guest: **Sign in**, **Create an account** (and, in demo mode, *use the demo traveller*). Signed in: name / mobile (validated, saved to the account), email, *Google account linked*, **Change password** (or **Set a password** for a Google-only account), **Sign out**. | FR9 |
| 2.4 | Utility column · **Change Password** | Tap | Signed-in only. Password sheet with show/hide, strength meter, rules (8+ chars, letters + number, must differ, must match). The current password is checked against the stored hash. Success closes the sheet with a toast. | FR9 |
| 2.5 | Utility column · **Share Itinerary**                                                                                                    | Tap → *Create share link*                                   | Creates a read-only `/share/<token>` link with Copy, WhatsApp, Email, Preview and `.ics` download.                                                      | FR5       |
| 2.6 | Utility column · **[12] Calendar**                                                                                                      | Tap → tick consent → *Connect & sync*                      | Without consent: inline error. With consent: `calendar_synced = true`, one Google Calendar event link per itinerary block, `.ics` download, Disconnect. | FR5       |
| 2.7 | Utility column · **Invite**                                                                                                             | Enter email or 03XX mobile, choose *Can view* / *Can edit* | Validated; invite appended to the member list as *Pending*; duplicates rejected; ✕ removes.                                                              | FR5       |

## 3. View 2 — Customer Minimalist View

| #   | Control                         | User action   | System response / state change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       | Req.                            |
| --- | ------------------------------- | ------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| 3.1 | Smart defaults                  | Open the view | Dates prefilled today → today + 3; people 2 adults + 1 child (under 10).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | FR6, FR7                        |
| 3.2 | **Access** button         | Tap           | `accessibility_mode` toggles: larger text (≈125%), high contrast, thicker borders and focus rings, two-column cards, and the black **screen-reader bar** at the top. The bar announces every focused or tapped control (label, role, state). Tick *Speak* to read it aloud with the browser's speech engine.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                              | Usability (non-technical users) |
| 3.3 | Top-3 cards per section         | View          | International: Dubai, China, Saudi Arabia. Local: Swat, Lahore, Islamabad.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | NFR6                            |
| 3.4 | **… More**               | Tap           | Reveals the remaining cards (Japan, USA / Karachi, Gilgit, Naran); label becomes *Less*; `aria-expanded` updates.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | NFR8                            |
| 3.5 | **+** quick-add on a card | Tap           | Adds that destination as an itinerary block for the current dates (with its landmark as a sightseeing stop). Icon turns into a green ✓, pops, the Itinerary badge goes up and a toast links to the itinerary. Same on the Mega view. Tapping the ✓ again (un-tick) removes the destination. It always asks first: a **Remove destination?** sheet lists (or says "Nothing else is planned") *Bookings: the owner must approve cancelling* and *Removed straight away*, with **Remove** / **Remove & request cancellation**, **Edit booking instead** (Edit mode, scrolled to that block; nothing changes) and **Keep *city*** (nothing changes). On Remove: live hotel or restaurant bookings become cancellation requests (blocked offline) and stay as *Cancellation requested*; everything else in the block goes; a trip-plan stop keeps its empty block. Icon back to +, badge updates. Itinerary editing is unchanged. | FR3, FR8                        |
| 3.6 | Card picture                    | Tap           | Same as 2.1 (auto-fill To).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | FR1                             |
| 3.7 | **Profile icon**          | Tap           | `sidebar_open` toggles. Sidebar slides in with Profile, Change Password, Share, Calendar, Invite, Close. **Collision rule:** while it is open, cards 2 and 3 of every row are hidden (CSS `nth-child(3n+2), (3n+3)`), the grid becomes one column, and a hint explains why. Closing restores all cards.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Layout rule                     |

## 4. Search Results View

| #    | Control                                                                                                                                                                                                                                                  | User action              | System response / state change                                                                                                                                                                                                                                                                                                                                                 | Req.     |
| ---- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------- |
| 4.1  | Header chip / Edit                                                                                                                                                                                                                                       | Tap Edit or back         | Returns to the last home view with inputs intact.                                                                                                                                                                                                                                                                                                                              | —       |
| 4.2  | Tabs: Fares · Stays · Dining · Sights                                                                                                                                                                                                                 | Tap                      | Switches panel; URL `?tab=` updates so refresh keeps the tab.                                                                                                                                                                                                                                                                                                                | —       |
| 4.2a | Route strip (From → stops → From)                                                                                                                                                                                                                      | Tap a stop               | `active_stop` set (`?stop=`). Every tab now shows that stop's city, dates and nights; a note reads "Showing Gilgit, stop 2 of 2 …". Tapping the From city or *Add stop* / *Edit plan* opens the Trip plan sheet.                                                                                                                                                      | FR1, FR7 |
| 4.3  | Fare cards                                                                                                                                                                                                                                               | View                     | Two-way PKR estimates for the whole party (one-way per leg on a trip plan: the leg into the stop and, for the last stop, the trip home). Flights (domestic or international carriers), Daewoo / Faisal Movers buses, Pakistan Railways trains, and private car for northern areas. Children under 10 pay 75% (flights) or 50% (bus/train). Cheapest is tagged.                 | FR2, FR6 |
| 4.4  | Fare **Add**                                                                                                                                                                                                                                       | Tap                      | Single destination: adds an outbound transit block on the start date and a return block on the end date. Trip plan: fills that leg's travel block (e.g. "ISB - Glt").                                                                                                                                                                                                          | FR2      |
| 4.5  | **Recommended for you** (top 3 stays)                                                                                                                                                                                                              | View / tap *why?*      | Every stay gets a **Match %** for this stop: 30% guest rating, 25% distance to the spots you care about, 20% value for money, 15% fit for your party, 10% what travellers like you rate it. The best one is tagged *Best match*; each card shows two reasons and any caveat (far away, camping with children under 10, sold out). *why?* shows the score per factor. | FR3      |
| 4.6  | Stay filters: Sort (best match / price / nearest tourist spot / rating / most reviewed), **Near tourist spot** (any sight in the city), **Within** 1 / 3 / 5 / 10 km, Type (hotel, lodge, guesthouse, camping), Min rating, Max price slider | Change                   | Page reloads with filtered and sorted stays. Distances are measured to the chosen spot (or to the sights already on your itinerary, otherwise to each stay's nearest spot). Ratings include reviews written in this session. Shows "n of m stays" and a *Clear filters* link. With children under 10, camping sorts after every other stay in whichever order is chosen.                                                                                                | FR3, FR4 |
| 4.7  | Stay **Save** / **Pre-book**                                                                                                                                                                                                                 | Tap                      | Adds the stay to that city's block with check-in / check-out events for the stop's dates; status *Saved* or *Pre-booked*. Button turns into ✓. Pre-book is refused for dates in the past or more than 6 months ahead. If the stop's stay has a live hotel booking, a **Replace your … booking?** sheet asks first: **Replace & request cancellation** (old booking listed as *Replaced · Cancellation requested* until the hotel answers; blocked offline) or **Keep …** (nothing changes). Saving or pre-booking the same hotel again is refused.                                                                                                                                                     | FR3      |
| 4.8  | Dining cuisine chips, Sort (top rated / most reviewed / price for two / nearest) + **Add**                                                                                                                                                         | Tap                      | Filters and sorts restaurants; Add puts the restaurant into the city block's Dining list.                                                                                                                                                                                                                                                                                      | FR10     |
| 4.9  | **N reviews ›** on a stay or restaurant card                                                                                                                                                                                                      | Tap                      | Opens the Reviews sheet (section 13).                                                                                                                                                                                                                                                                                                                                          | FR8      |
| 4.10 | Sights reviews + **Add**                                                                                                                                                                                                                           | Expand / tap             | Shows user reviews; Add appends the sight to the city block's Sightseeing tags.                                                                                                                                                                                                                                                                                                | FR8      |
| 4.11 | Empty states                                                                                                                                                                                                                                             | No destination / offline | No destination: quick destination chips. Offline: explains that search needs internet and links to the saved itinerary.                                                                                                                                                                                                                                                        | NFR4     |

## 5. Customer Itinerary View

| #    | Control                                                   | User action                                           | System response / state change                                                                                                                                                                                                                                                                                                                                                                                                                                          | Req.           |
| ---- | --------------------------------------------------------- | ----------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------- |
| 5.1  | Header                                                    | View                                                  | Overall range (e.g. 27/08/2026 – 18/09/2026) computed from all blocks.                                                                                                                                                                                                                                                                                                                                                                                                 | FR7            |
| 5.2  | **Edit** toggle                                     | Tap                                                   | `edit_mode` toggles (label becomes *Done*). Edit shows ✕ on events, sightseeing and dining chips, an *Add stop* field with suggestions, a notes box with Save, and a delete button per block. The delete (trash) button opens the same **Remove** / **Keep** sheet as un-ticking a card; live hotel or restaurant bookings in the block become cancellation requests. ✕ on a booked table also sends a cancellation request instead of deleting it. | FR5            |
| 5.3  | **[12]** Add to Calendar                            | Tap                                                   | Same flow as 2.6.                                                                                                                                                                                                                                                                                                                                                                                                                                                       | FR5            |
| 5.4  | **Share**                                           | Tap                                                   | Same flow as 2.5.                                                                                                                                                                                                                                                                                                                                                                                                                                                       | FR5            |
| 5.5  | Location pills (ISB, Lhr, Pesh, Khi - ISB, Pesh - Khi)    | Tap                                                   | `active_leg` set: other blocks dim, view scrolls to the first matching block. Tap again or *All* to clear. Transit pills are dashed.                                                                                                                                                                                                                                                                                                                                | FR1            |
| 5.6  | Date blocks                                               | View                                                  | Grouped by date range with leg colour, stay line ("4 Night stay · Serena Hotel Islamabad · Booked"), timeline of dated events, Sightseeing tags, Dining tags, notes.                                                                                                                                                                                                                                                                                                  | FR3, FR8, FR10 |
| 5.7  | **Offline view** badge                              | Tap                                                   | Toggles whether the block is cached. Cached blocks are written to the browser's `localStorage`; the footer shows "3 of 5 blocks saved…".                                                                                                                                                                                                                                                                                                                             | NFR4           |
| 5.8  | Bottom calendar grid (6 columns, 24 days per page, ◀ ▶) | Tap a date                                            | `selected_date` saved. If a block covers it: scroll to the block, highlight it and that day's events, and show *＋ Add for <date></date>* and *↓ Calendar*. If nothing is planned: open the Day sheet directly. Tapping the selected date again also opens the Day sheet.                                                                                                                                                                                        | FR7            |
| 5.9  | Day sheet                                                 | Choose type, time, text (+ city on a free day) → Add | Item is added to the block for that date (or a new one-day block is created), the page refreshes and the sheet reopens on the same day. Items listed in the sheet can be removed.                                                                                                                                                                                                                                                                                       | FR5            |
| 5.10 | Shared link view                                          | Open `/share/<token>`                               | Read-only copy: pills and grid work, edit controls hidden.                                                                                                                                                                                                                                                                                                                                                                                                              | FR5            |
| 5.11 | Trip plan blocks                                          | Any trip plan change (section 12)                     | One block per stop with its own dates and nights, plus a travel block per leg including the trip home. Stays, sights and dining already added stay in their city block; the check-in / check-out dates move with the stop. Removing a stop keeps its block if you added anything to it.                                                                                                                                                                                 | FR1, FR5       |

## 6. Cross-cutting states

| #   | State   | Trigger                               | Behaviour                                                                                                                                                                                             | Req. |
| --- | ------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 6.1 | Guest   | Profile → *Sign out (guest)*       | Browsing, search, reading reviews, the trip plan and adding to the itinerary still work. Share, Invite, Calendar, Change Password and *Write a review* show "Sign in to use this" and open Profile. | FR9  |
| 6.2 | Offline | Prototype bar → *Simulate offline* | Offline banner; Results shows the offline empty state; Share / Invite / Calendar / Password / fare add / writing a review return "You are offline". The itinerary stays fully viewable.               | NFR4 |
| 6.3 | Reset   | Prototype bar                         | *Reset sample trip* restores the sketch's itinerary; *Start empty trip* clears it.                                                                                                                | —   |

## 7. Restaurant Owner · Clean Restaurant Dashboard (`/restaurant`)

Restaurant: **Ali's Kitchen, Clifton, Karachi** (owner Ali). "Clean Restaurant" is the name of the layout, not the restaurant.
State keys: `active_role`, `restaurant_profile`, `operating_hours`, `recent_orders`, `current_bookings`, `popular_dishes`, `active_promotions`, `booking_notification_visible`.

| #   | Control                                               | User action                                                                                  | System response / state change                                                                                                                                                                                                                                                        | Req.                                    |
| --- | ----------------------------------------------------- | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------- |
| 7.1 | Greeting "Hi Ali," + top-right box                    | Tap *Menu Mgmt* / *Promote* / *Manage Reservations*                                    | Opens Menu Management, opens the Promote sheet, or scrolls to Current Bookings.                                                                                                                                                                                                       | —                                      |
| 7.2 | Op Hours + **Edit**                             | Tap Edit                                                                                     | Day-by-day editor (opens / closes / closed per day). *Set several days at once* fills a range, e.g. Mon–Wed 10am–5pm. Save validates times and updates `operating_hours`; the summary regroups days with the same hours ("Mon–Wed: 10am – 5pm"). 12:00 AM closing = midnight. | Owner story: show and update timings    |
| 7.3 | Recent Orders table                                   | View                                                                                         | Order ID, time, itemised details with quantities, bill and status. Cancelled orders are struck through with a red *Cancelled* chip.                                                                                                                                                 | —                                      |
| 7.4 | Popular Dishes · **Promote** / **Promo** | Tap                                                                                          | Promote sheet (pre-ticked dishes, 1/3/7/14 days, audience). Creates an active promotion: dish gets a *Promoted* badge, a *Live* line with **Stop** appears, travellers see "Promoted: …" on the Dining card. Sold-out dishes can't be promoted.                            | Owner story: promote most-viewed dishes |
| 7.5 | Current Bookings · **Confirm all bookings**    | Tap                                                                                          | Every *Pending* booking becomes *Confirmed*; button turns into a disabled *All confirmed*; toast reports how many changed.                                                                                                                                                      | —                                      |
| 7.6 | Booking row · Confirm / Decline                      | Tap                                                                                          | Changes that booking only. Bookings outside the day's opening hours show a ⚠ warning (the sample 8am booking on a 9am day).                                                                                                                                                          | —                                      |
| 7.7 | **Preview as traveller**                        | Tap                                                                                          | Sets a trip to Karachi and opens Search → Dining so the owner sees their live card.                                                                                                                                                                                                  | —                                      |
| 7.8 | **Guest Reviews** card                          | Tap a star bar or trip type, **Reply** / **Edit reply** / **Remove reply** | Same summary as travellers see (average, star bars, aspect scores). Low ratings (1–2★) without a reply are flagged. Replies (2–400 characters) appear under the review as "Response from the owner".                                                                               | FR8, owner story                        |

## 8. Restaurant Owner · Menu Management (`/restaurant/menu`)

State keys: `menu_items`, `active_offers`, `active_promotions`, `booking_notification_visible`.
Wireframe notes (also in code comments): the Menu Management dialog is drawn **expanded**, so prices are edited **inline**; each product has its own compact **change price** button, and the menu as a whole has **Change Price** and **Promote**.

| #    | Control                                                                         | User action                                                                            | System response / state change                                                                                                                                                                                     | Req.                               |
| ---- | ------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------- |
| 8.1  | Operating Hours box + Edit                                                      | Tap Edit                                                                               | Same editor as 7.2. Today's row is highlighted.                                                                                                                                                                    | —                                 |
| 8.2  | Live booking alert ("XYZ booked a table of 2 …")                               | **Hide Notification** / **Show booking alert** / **Manage Bookings** | Toggles `booking_notification_visible` (kept after reload). Manage Bookings opens the dashboard at Current Bookings. A new traveller booking shows the alert again.                                              | Owner story: booking notifications |
| 8.3  | Most Popular Dishes · Promote                                                  | Tap                                                                                    | Same as 7.4.                                                                                                                                                                                                       | —                                 |
| 8.4  | Inline price fields (Single / Family, 6 Pcs / 12 Pcs, Single / Double / Family) | Type a price, press Enter or leave the field                                           | Saved straight away; field flashes green; toast "Biryani (Single): PKR 300 → PKR 320". Invalid prices (below PKR 10 or above 50,000) flash red and revert.                                                        | Owner story: update menu           |
| 8.5  | Row ✎ (per-item change price)                                                  | Tap                                                                                    | Sheet with every portion of that dish plus −10% / −5% / +5% / +10% nudges; Save updates all portions.                                                                                                            | —                                 |
| 8.6  | Row tick box                                                                    | Tick                                                                                   | Selects the row for menu-level actions; the "n ticked" counter updates; *Tick all* / *Clear*.                                                                                                                  | —                                 |
| 8.7  | Row **Available** switch                                                  | Toggle                                                                                 | Marks the dish available or sold out (name struck through). Travellers see "Sold out today: …".                                                                                                                   | —                                 |
| 8.8  | Top bar **Change Price**                                                  | Tap → choose scope, % or PKR, value                                                   | Preview of new prices; applies to ticked rows or the whole menu; prices rounded to PKR 10.                                                                                                                         | —                                 |
| 8.9  | Top bar **Promote**                                                       | Tap                                                                                    | Promote sheet with the ticked rows pre-selected (asks to tick first if none).                                                                                                                                      | —                                 |
| 8.10 | **More**                                                                  | Tap                                                                                    | Reveals *Fish & Grill* (Fish Fry, Steamy Kebab) and *Beverages* (Cold drink, Shake).                                                                                                                           | NFR8                               |
| 8.11 | **Release Offer**                                                         | Tap → name, 5–50% slider, duration, items                                            | Live preview of discounted prices. Creates an active offer: rows show "−15%" and the price after the offer; travellers see the offer on the Dining card and the discounted Biryani price. **End** stops it. | Owner story: attract travellers    |

## 9. Hotel Owner Dashboard (`/hotel`)

Hotel: **Margalla View Hotel, F-7, Islamabad** (owner Sana Malik), 24 rooms (10 Standard, 8 Deluxe, 6 Suite).
The sketch shows $ rates; the app is PKR-based, so $120 / $180 / $260 became PKR 12,000 / 18,000 / 26,000 and the ±$10 steps became ±PKR 500.
State keys: `hotel_profile`, `hotel_rooms`, `room_rates`, `daily_rates`, `hotel_bookings`, `hotel_rate_date`.

| #     | Control                                       | User action                                  | System response / state change                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                         | Req.                                        |
| ----- | --------------------------------------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------------------- |
| 9.1   | Tabs **Dashboard · Rooms · Calendar** | Tap                                          | Switches section (also in the bottom navigation).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | —                                          |
| 9.2   | 🔔 with count                                 | Tap                                          | Sheet with every booking (pending ones can be accepted / declined; others show their status). Count = pending bookings.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                | Hotel story: notifications for new bookings |
| 9.3   | Profile icon                                  | Tap                                          | Hotel profile and **Preview as traveller** (sets a trip to Islamabad and opens Search → Stays).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                 | —                                          |
| 9.4   | Real-Time Occupancy                           | View / *overview ›*                       | Bar and "75% (18 of 24 rooms)", free and closed counts, per-type bars. Updates whenever a room changes. *overview ›* opens Rooms.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Hotel story: real-time status               |
| 9.5   | Incoming Booking Alerts                       | ✓ / ✕ / **View** / *view all ›*   | ✓ confirms (room becomes Booked if the stay starts today), ✕ declines (a held room is released), View shows guest, phone, room, dates, nights, total at the current rates. Handled bookings can't be decided twice. A traveller's cancellation request shows at the top as **Cancel requested** with **Approve cancellation** (booking *Cancelled*, a held room is released) or **Keep booking** (back to how it was); the bell counts these too. **Approve cancellation…** opens a sheet: **No charge**, **Full charge** (stay total) or **Custom fee** (PKR 1 to the stay total). A fee becomes a mock payment for the guest; *view all* then shows *Fee PKR … · paid/unpaid* or *No charge*. Phone bookings get **Mark paid at desk**. | Hotel story: confirm quickly                |
| 9.6   | Daily Rates Controls · **Date** picker | Pick any day from today up to 6 months ahead | Loads the saved rates for that date. Dates outside the window are refused.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                             | FR7                                         |
| 9.7   | −500 / rate / +500 per room type             | Tap or type                                  | Draft changes are highlighted until applied.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                           | —                                          |
| 9.8   | **Apply Rates**                         | Tap                                          | Validated (PKR 1,000–500,000; Standard < Deluxe < Suite). Saves a per-date override (marked *custom*). Travellers see the new Standard rate for that start date.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                    | Hotel story: avoid overbooking / pricing    |
| 9.9   | **Reset**                               | Tap                                          | Removes that date's overrides; base rates return.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      | —                                          |
| 9.10  | Room Status cards                             | ON/OFF switch on a free room                 | ON = open for sale, OFF = closed (not sold to travellers). Booked rooms show 🔒 and can't be closed.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | Hotel story: avoid overbooking              |
| 9.11  | Room card ›                                  | Tap                                          | Room sheet: status, next booking; actions depend on status (Walk-in, Check out guest, Close for maintenance, Mark available).                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                          | —                                          |
| 9.11a | Walk-in payment                               | Room sheet on a walk-in room                 | Shows *Walk-in payment: Not paid yet / Paid at desk*; **Mark paid at desk** records cash or cheque. **Check out guest** says whether the walk-in paid.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | —                                          |
| 9.12  | Rooms tab                                     | Filter chips + type                          | All 24 rooms filtered by Available / Occupied / Closed and room type.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                  | —                                          |
| 9.13  | Calendar tab                                  | ◀ ▶ month, tap a day                       | One month at a time, from this month up to 6 months ahead. Each day shows arrivals, confirmed guests in house and the rates per type (custom rates highlighted); tapping a day opens Daily Rates for it.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                               | FR7                                         |
| 9.14  | **Guest Reviews** card (Dashboard)      | Filter, **Reply**                      | Same as 7.8 for Margalla View Hotel.                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   | FR8, owner story                            |

## 10. Links between the Traveller and Owner sides

| #    | Traveller does                                                                                                     | Owner sees                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |
| ---- | ------------------------------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 10.1 | Search → Dining in Karachi                                                                                        | Ali's Kitchen card shows today's hours (from `operating_hours`), live Biryani price (with any offer), *Promoted* dishes, offers and sold-out dishes.                                                                                                                                                                                                                                                                                                                                  |
| 10.2 | **Book table** on Ali's Kitchen                                                                              | Any day up to 6 months ahead, inside that day's opening hours. Creates a *Pending* booking in Current Bookings and re-opens the live alert in Menu Mgmt.                                                                                                                                                                                                                                                                                                                                |
| 10.3 | Search → Stays in Islamabad                                                                                       | Margalla View Hotel shows *Live rate* (Daily Rates for the trip's start date) and Standard rooms left for the trip dates (*Sold out* disables Pre-book).                                                                                                                                                                                                                                                                                                                              |
| 10.4 | **Pre-book** Margalla View Hotel                                                                             | For the Islamabad stop's dates (up to 6 months ahead). A free Standard room is assigned; a *Pending* alert appears in Incoming Booking Alerts (room *Held* if the stay starts today) and the bell count goes up.                                                                                                                                                                                                                                                                      |
| 10.5 | Waits for the hotel                                                                                                | Itinerary stay shows **Awaiting hotel**; the button on the Stays card says *Requested*.                                                                                                                                                                                                                                                                                                                                                                                           |
| 10.6 | Hotel owner taps ✓ or ✕                                                                                          | Itinerary stay changes to **Confirmed by hotel** or **Declined by hotel**, and a green or red update appears at the top of the traveller's screens (dismiss with ✕ or *Dismiss all*).                                                                                                                                                                                                                                                                                      |
| 10.7 | Restaurant owner confirms (one or *Confirm all*) or declines a traveller's table                                 | The table item in the itinerary (added as **Awaiting restaurant** in the Karachi block) changes to **Confirmed by restaurant** or **Declined by restaurant**, with the same update banner. Sample phone bookings have no traveller, so they send no update.                                                                                                                                                                                                             |
| 10.8 | Traveller un-ticks a destination with a hotel stay or table in it and taps **Remove & request cancellation** | Owner's booking becomes **Cancel requested** (hotel alert / restaurant Current Bookings with the live alert raised again). Plain Accept / Confirm / Decline are refused on it. The hotel may charge a fee (see 9.5). **Approve cancellation**: booking *Cancelled*, the item leaves the itinerary and the traveller gets a green update. **Keep booking**: status returns to what it was (*Confirmed by …* / *Awaiting …*) and the traveller gets a red update. |
| 10.5 | **Write a review** on Ali's Kitchen or Margalla View Hotel                                                   | The review appears in Guest Reviews straight away. The owner's reply shows under the review for every traveller.                                                                                                                                                                                                                                                                                                                                                                          |
| 10.6 | Filter or sort stays / dining by rating                                                                            | Uses the live rating, which includes reviews written in this session.                                                                                                                                                                                                                                                                                                                                                                                                                     |

## 11. Trending Destinations recommender (Mega + Minimalist)

The landmark cards are no longer in a fixed order. `recommender.py` ranks them with a hybrid score:
**S(u, d, c) = w1·Trend(d, t) + w2·ContextMatch(d, c) + w3·UserSim(u, d)**.

| Signal       | What it uses                                                                                                                                                                               | Notes                                                                                        |
| ------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------- |
| Trend        | Views, searches, itinerary adds and bookings across all users, with exponential time decay (0.08 per day, half-life ≈ 9 days), compressed with log1p and scaled to 0–1                   | Platform-wide log, seeded with 45 days of synthetic activity that follows the current season |
| ContextMatch | 40% season of the start date, 30% party (family score if children under 10, otherwise adult-leaning), 15% budget, 15% two-way fare from the From city                                      | Over-budget destinations score 0.4 on budget; your own From city is scaled down ×0.3        |
| UserSim      | 60% cosine similarity between the destination vector (tags, family score, international flag, daily cost) and your history; 40% item-to-item collaborative filtering from past itineraries | History = cities in your itinerary (+2) and your clicks (view 1, search 1, add 3, booking 5) |

Weights: **cold start** (no history) 0.50 / 0.50 / 0; **with history** 0.35 / 0.35 / 0.30.

| #    | Control                                              | User action                   | System response / state change                                                                                                                                                                                                                                               | Req.             |
| ---- | ---------------------------------------------------- | ----------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------- |
| 11.1 | Trending cards                                       | Open Mega or Minimalist       | Cards are shown in ranked order per section. Minimalist shows the top 3 and **More** reveals the rest in ranked order; Mega shows all.                                                                                                                                 | NFR6, NFR8       |
| 11.2 | Reason pill under each landmark                      | View                          | One honest reason: *Your departure city*, *Above your budget*, *In your plans*, *Matches your trip style*, *Often paired with …*, *Peak season pick*, *Top-rated for families*, *Trending this week*, *Off-peak, fewer crowds* or *Easy reach from …*. | Explainability   |
| 11.3 | Dates / people / From                                | Change                        | `/api/recommendations` is called and the cards re-order in place with a short animation; pills update.                                                                                                                                                                     | FR6, FR7         |
| 11.4 | **Trip budget** (optional) | Type a PKR amount or clear it | Saved as `max_budget_pkr` (PKR 5,000 – 10,000,000, blank = no limit): the whole trip for the whole group (travel + stays + food). Destinations whose cheapest two-way fare alone is above it drop and show *Above your budget*. Search and the Itinerary use it too (section 16). | Brief: budget |
| 11.5 | **+** quick-add / card tap / search / pre-book | Tap                           | Logged as add / view / search / booking for both Trend (everyone) and UserSim (you). The first + switches from cold start to personalised.                                                                                                                                   | —               |
| 11.6 | "Why this order?" panel (beside the phone)           | View                          | Rank, T, C, U and final score for every card, and whether you are in cold start.                                                                                                                                                                                             | —               |

## 12. Trip plan · multiple destinations (Trip plan sheet)

A trip has a start city (From), up to **4 destinations** in order (To is the first), and nights per stop (1–14). Stop dates follow each other from the start date, the return date is the end of the last stop, and the trip returns to From. Every change calls `/api/plan`, syncs the itinerary (5.11) and reloads with the sheet still open.

| #    | Control                                   | User action                                                                                                                 | System response / state change                                                                                                                                                                   | Req.     |
| ---- | ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------- |
| 12.1 | Open the sheet                            | *Add stop* / *Edit trip plan* on the home form, *Add stop* / *Edit plan* or the From city on the Search route strip | Sheet lists Start, each stop with its dates, and *Back home* with the return date.                                                                                                             | FR1      |
| 12.2 | **Start from** dropdown             | Pick a city                                                                                                                 | `from_city` changes straight away. The first leg and the trip home use the new city; fares and the summary follow. Cities already on the plan are not offered (and are refused by the server). | FR1      |
| 12.3 | **Add a stop** (city + nights)      | Choose a city, nights, *Add*                                                                                              | Appended after the last stop; the return date moves later. Refused if it is the start city, already on the plan, or the plan already has 4 destinations.                                         | FR1, FR7 |
| 12.4 | Nights − / + per stop                    | Tap                                                                                                                         | 1–14 nights. Later stops shift and the return date follows.                                                                                                                                     | FR7      |
| 12.5 | ↑ / ↓ per stop                          | Tap                                                                                                                         | Reorders stops; dates and travel legs are rebuilt in the new order.                                                                                                                              | FR1      |
| 12.6 | ✕ per stop                               | Tap                                                                                                                         | Removes the stop (at least one destination stays). Its itinerary block is kept if you added anything to it.                                                                                      | FR1      |
| 12.7 | Trip dates on the home form               | Change the return date                                                                                                      | The last stop absorbs the change (it must keep at least one night). Changing the start date moves every stop.                                                                                    | FR7      |
| 12.8 | *Search this trip* / *Open itinerary* | Tap                                                                                                                         | Opens Results at the current stop, or the itinerary.                                                                                                                                             | —       |

## 13. Reviews for stays and restaurants (Reviews sheet)

Every stay and restaurant has a rating, a star breakdown, aspect scores (stays: Cleanliness, Location, Value, Staff; restaurants: Food, Service, Value, Ambience) and written reviews. Seed reviews are mock data; reviews written in the session count towards the live rating.

| #    | Control                                                               | User action                                                                          | System response / state change                                                                                                                                                                                                           | Req. |
| ---- | --------------------------------------------------------------------- | ------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---- |
| 13.1 | Summary                                                               | View                                                                                 | Average, review count, % per star and aspect bars.                                                                                                                                                                                       | FR8  |
| 13.2 | Star bar                                                              | Tap                                                                                  | Shows only that star rating; tap again to clear.                                                                                                                                                                                         | FR8  |
| 13.3 | Sort + trip type chips (All, Family, Couple, Solo, Friends, Business) | Change                                                                               | Most recent / highest rated / lowest rated / most helpful; trip chips show that group's average. The sheet re-loads in place.                                                                                                            | FR8  |
| 13.4 | **Write a review**                                              | Pick stars, who you travelled with (defaults from your party), text, *Post review* | Needs sign-in and a connection. Validated: 1–5 stars, 10–500 characters, one review per place. Saved as `user_reviews`; the card rating, the min-rating filter and Match % update. Your review is marked *You* and can be deleted. | FR8  |
| 13.5 | **👍 Helpful**                                                  | Tap                                                                                  | Toggles your vote (`helpful_votes`); not allowed on your own review.                                                                                                                                                                   | FR8  |
| 13.6 | Owner reply                                                           | View                                                                                 | "Response from the owner" with its date under the review (see 7.8, 9.14).                                                                                                                                                                | FR8  |
| 13.7 | *Show all reviews*                                                  | Tap                                                                                  | Loads the rest of the list.                                                                                                                                                                                                              | —   |

---

## 14. Payments (mock, traveller)

| #    | Element                                    | Action                                                    | Result                                                                                                                                                                                                   | PRD |
| ---- | ------------------------------------------ | --------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --- |
| 14.1 | Charges                                    | —                                                        | Pre-booking and the hotel confirming are free. The only charge is a hotel cancellation fee (no charge / full / custom), set when the owner approves a cancellation. Restaurant tables are never charged. | —  |
| 14.2 | **Payments** card (top of Itinerary) | —                                                        | Each fee with payee, room and dates, amount and *Due since*. Red border while something is due.                                                                                                        | —  |
| 14.3 | **Pay** → *Pay now*               | Pick Card •••• 4242 / JazzCash / Easypaisa (all mock) | Marked *Paid* with a receipt number (RC-…), *non-refundable*. Paying twice is refused; paying needs internet. The hotel's *view all* shows *Fee PKR … · paid*.                                | —  |

## 15. Accounts and sign-in (`/login`, prototype bar)

| # | Element | Action | Result | PRD |
|---|---------|--------|--------|-----|
| 15.1 | **Sign in** tab | Email + password | Checked against the scrypt hash. Wrong email or password: one generic message. 5 wrong tries: a 1-minute pause. Success goes back to where you came from (only paths inside the app), or to your home (owners: their dashboard). A traveller's guest trip moves into the account if it has none; otherwise the account's saved trip loads and the toast says so. | FR9 |
| 15.2 | **Create account** tab | Name, email, mobile (optional), password + confirm | Validated (email format, unique email, PK mobile, password rules); creates a traveller account, signs in and saves the current trip to it. | FR9 |
| 15.3 | **Continue with Google** | Tap | With `GOOGLE_CLIENT_ID` / `SECRET` set: Google sign-in, then a traveller account is created or the account with the same verified email is linked. Unverified email, cancel or error: back to sign-in with a message. Not set up: the button is greyed out with a note. | FR9 |
| 15.4 | **Continue as guest** | Tap | Back to the app without signing in. | FR9 |
| 15.5 | Owner pages (`/restaurant`, `/restaurant/menu`, `/hotel`) | Open while not that owner | Guest: sign-in page with "The hotel dashboard is for Margalla View Hotel's owner". Traveller or the other owner: their APIs answer *not allowed*. | Owner stories |
| 15.6 | Prototype bar · role links (demo mode) | Tap an owner link | Signs in as that demo owner and opens the page; the traveller links switch back to the guest or account you were before. *Preview as traveller* on an owner screen also switches back. | — |
| 15.7 | Prototype bar · account | Tap **Sign in** / **Sign out** | Shows who is signed in and their role. Sign out returns to a fresh guest session. | FR9 |
| 15.8 | Demo accounts box (demo mode) | Tap **Use** | Fills and submits the sign-in form with that demo account. Hidden when `OTC_DEMO=0`. | — |

## 16. Trip budget (`budget.py`: Search results and Itinerary)

| # | Element | Action | Result | PRD |
|---|---------|--------|--------|-----|
| 16.1 | Budget line above the result tabs | View | With a budget: *Trip budget PKR B · cheapest plan ≈ PKR T* (within, or how much over), green or red. Without: the estimated trip cost and a *Set a trip budget* link. | Brief: budget |
| 16.2 | **Within budget only** chip | Tap | Keeps only the fares, stays and restaurants that fit (on every tab); each list says *N over budget hidden · show all*. Stay filters keep it on. Tap again to show all. | Brief: budget |
| 16.3 | Fare / stay card | View | *Trip ≈ PKR X · within budget* (green) or *PKR Y over budget* (red): the whole-trip estimate if you pick this option. | Brief: budget |
| 16.4 | Restaurant card | View | *Meal for your group ≈ PKR X* · fits your food budget / over the PKR Y per meal left (food money left after travel and stays, over the trip's meals). | Brief: budget |
| 16.5 | **Recommended for you** (Stays) | View | Stays within budget first, then those that overshoot least, each with a *within / over budget* tag. With children under 10 a campsite is never the first pick; if only a campsite fits: *No hotel fits your budget; the closest is …*. | FR3, brief |
| 16.6 | Itinerary · budget card | View | Planned total against the budget with a progress bar (*PKR … left* or *… over budget*), and one line per leg, stay and the food allowance, marked *your choice*, *cheapest option* or *estimate*. Updates when you add a fare or stay. | Brief: budget |

## Flow diagrams

### App overview

The top level: the main areas and how they connect. Each box names the diagram below that shows it in detail.

```mermaid
flowchart LR
    Open([Open the app]) --> Account["Account<br/>guest · sign in · Google<br/><i>Sign-in and access</i>"]
    Account --> Home["Home: Mega or Minimalist<br/>trip inputs · trip budget · Trending cards<br/><i>Home and trip inputs</i>"]
    Home -->|+ / ✓ on a card| Tick["Tick or untick a destination<br/><i>Ticking and unticking</i>"]
    Home -->|Search| Results["Search results<br/>fares · stays · dining · sights<br/><i>Search results</i>"]
    Results -->|Add · Save · Pre-book| Itin["Itinerary<br/>edit · budget card · payments<br/><i>Itinerary interactions</i>"]
    Tick --> Itin
    Itin -->|remove a booked stop| Cancel["Cancellation request<br/><i>Cancelling a booking</i>"]
    Account --> Owners["Owner dashboards<br/>signed-in owner only<br/><i>Restaurant owner flow · Hotel room states</i>"]
    Results -. table · pre-book .-> Owners
    Cancel -.-> Owners
    Owners -. confirm · decline · fee .-> Itin
```

### Home and trip inputs

Choosing where and when on either home layout, the trip plan, and starting a search.

```mermaid
flowchart TD
    Home{"Home layout"} -->|View 1| Mega["Mega View<br/>every card + utility column"]
    Home -->|View 2, default| Min["Minimalist View<br/>top 3 + More"]
    Mega --> Inputs["Trip inputs<br/>Dates · From · To · People · Trip budget"]
    Min --> Inputs
    Inputs -->|Q icon| Picker["City picker sheet"]
    Inputs -->|pin icon| Map["Google Maps preview"]
    Picker --> Inputs
    Map --> Inputs
    Inputs -->|Add stop| Plan["Trip plan sheet<br/>start city · stops · nights · reorder"]
    Plan -->|any change| Sync["Itinerary syncs<br/>block per stop, travel per leg"]
    Mega -->|tap a landmark card| Fill["Fill To<br/>keep dates and people"]
    Min -->|tap a landmark card| Fill
    Fill --> CTA["Search button flashes"]
    Inputs --> CTA
    CTA --> Results(["Search results"])
    Plan -->|Search this trip| Results
```

### Ticking and unticking a destination

The + / ✓ on a Trending card (both home views). Unticking always asks first.

```mermaid
flowchart TD
    Card["Trending card"] -->|tap +| Added["Destination added<br/>✓ shows, badge +1"]
    Added -->|tap ✓| Sheet["Remove destination? sheet<br/>lists bookings and plans there"]
    Sheet -->|Keep city| Added
    Sheet -->|Edit booking instead| Edit(["Itinerary in Edit mode, at that stop"])
    Sheet -->|Remove| Live{"Live hotel or<br/>restaurant booking?"}
    Live -->|no| Gone["Destination and its plans removed<br/>+ shows again"]
    Live -->|yes| Req["Plans removed, booking kept as<br/>Cancellation requested"]
    Req --> Owner(["Owner decides: see Cancelling a booking"])
```

### Search results

The four tabs, the trip budget and what each Add / Save / Pre-book does.

```mermaid
flowchart TD
    Results["Search results<br/>stop switcher strip"] --> BudgetLine["Budget line<br/>cheapest plan vs trip budget<br/>Within budget only"]
    Results --> Fares["Fares<br/>two-way, or one-way per leg<br/>trip total if picked"]
    Results --> Stays["Stays<br/>Recommended for you · Match %<br/>filters · trip total if picked"]
    Results --> Dining["Dining<br/>meal cost vs food money left"]
    Results --> Sights["Sights + reviews"]
    BudgetLine -->|filter on| Fit["Only options within budget<br/>N hidden · show all"]
    Stays -->|N reviews| Reviews["Reviews sheet"]
    Dining -->|N reviews| Reviews
    Dining -->|Ali's Kitchen| Table["Book table<br/>goes to the restaurant owner"]
    Stays --> Booked{"Stop already has<br/>a live hotel booking?"}
    Booked -->|no| Itin(["Itinerary"])
    Booked -->|yes| Replace["Replace your booking? sheet<br/>Replace & request cancellation · Keep"]
    Replace -->|Replace| Itin
    Fares -->|Add| Itin
    Dining -->|Add| Itin
    Sights -->|Add| Itin
    Table --> Itin
```

### Search to itinerary sequence

Request/response path for picking a landmark, searching with a trip budget, filtering stays and pre-booking.

```mermaid
sequenceDiagram
    actor U as Traveller
    participant UI as Browser (Jinja + JS)
    participant F as Flask app.py
    participant S as state.py
    participant SS as stay_service.py
    participant SV as services.py
    participant B as budget.py
    U->>UI: Tap the Lahore landmark card
    UI->>F: POST /api/destination/select
    F->>S: to_city = lahore, dates and people unchanged
    F-->>UI: to_name, summary, results_url
    UI-->>U: To filled, Search flashes, toast "See results"
    U->>UI: Tap Search
    UI->>F: GET /results
    F->>S: current_stop() gives city, dates and nights
    F->>SV: fare legs, dining, sights for that stop
    F->>SS: search() scores every stay (Match %), top 3 picks
    F->>B: estimate(), fare_fit / stay_fit / meal_fit for every option
    F-->>UI: Results page with stop strip, budget line and four tabs
    U->>UI: Tap Within budget only
    UI->>F: GET /results?tab=stays&fit=1
    F-->>UI: Only options that fit, "N over budget hidden"
    U->>UI: Stays tab, near Badshahi Mosque, within 3 km
    UI->>F: GET /results?tab=stays&spot=lhr-badshahi&max_km=3
    F->>SS: distances to that spot, filter, re-score
    F-->>UI: Filtered stays, distances to the chosen spot
    U->>UI: Tap Pre-book
    UI->>F: POST /api/itinerary/add (type stay, prebook)
    F->>S: stay_conflict: does this stop already have a live hotel booking?
    alt stop already has a live booking
        F-->>UI: needs_confirm, replace (current booking)
        UI-->>U: Replace your booking? sheet
        U->>UI: Replace & request cancellation
        UI->>F: POST /api/itinerary/add (replace)
        F->>S: replace_live_stay: old booking becomes Cancel requested
    end
    F->>SV: booking_window_error(stop dates), max 6 months ahead
    F->>S: add_stay puts the stay in the Lahore block
    F-->>UI: message, count
    UI-->>U: Button shows ✓ Pre-booked, badge +1
```

### Trip plan and itinerary sync

Building a multi-destination trip (Karachi → Islamabad → Gilgit → Karachi) and how the itinerary follows every change.

```mermaid
sequenceDiagram
    actor U as Traveller
    participant UI as Browser (plan.js)
    participant F as Flask app.py
    participant S as state.py
    U->>UI: From Karachi, To Islamabad, 3 nights
    U->>UI: Add stop, Gilgit, 2 nights
    UI->>F: POST /api/plan (add gilgit)
    F->>S: plan_add_stop checks start city, duplicates, max 4
    S->>S: plan() chains stop dates, end date = last stop end
    S->>S: sync_plan_blocks: Islamabad and Gilgit blocks, legs Khi-ISB, ISB-Glt, Glt-Khi
    F-->>UI: plan, summary "Karachi → Islamabad → Gilgit → Karachi"
    UI-->>U: Page reloads, sheet stays open
    U->>UI: Search, tap the Gilgit stop
    UI->>F: GET /results?stop=1
    F-->>UI: One-way Islamabad → Gilgit and Gilgit → Karachi fares, Gilgit stays for the Gilgit dates only
    U->>UI: Add a flight for Islamabad → Gilgit
    UI->>F: POST /api/itinerary/add (fare, leg islamabad>gilgit)
    F->>S: set_leg_fare fills that travel block
    U->>UI: Islamabad +1 night
    UI->>F: POST /api/plan (nights)
    F->>S: later stops move, blocks and check-in/out dates follow
    U->>UI: Start from Lahore instead
    UI->>F: POST /api/plan (from lahore)
    F->>S: plan_set_from (not a stop), legs rebuilt Lhr-ISB ... Glt-Lhr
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

Leg filtering, the bottom calendar grid, edit mode (with cancellation requests), trip plan sync, the budget card, payments and collaboration actions.

```mermaid
flowchart TD
    Plan["Trip plan change<br/>add, remove, reorder, nights, dates"] -->|sync| View
    View["Itinerary View"] -->|tap leg pill| Filter["Dim other legs<br/>scroll to first block"]
    Filter -->|tap again or All| View
    View -->|tap date cell| Covered{"Block covers<br/>this date?"}
    Covered -->|yes| Highlight["Highlight block + day events<br/>show Add for date"]
    Covered -->|no| Sheet["Day sheet<br/>pick city, add item"]
    Highlight -->|Add for date or tap date again| Sheet
    Sheet -->|Add| Save["POST /api/itinerary/day-item"]
    Save --> View
    View -->|Edit| Edit["Edit mode"]
    Edit -->|remove event, stop or dining<br/>save notes| Edit
    Edit -->|trash on a block| Trash["Remove sheet<br/>Remove & request cancellation · Keep"]
    Trash -->|Remove| Cancel["Live bookings: Cancellation requested<br/>everything else removed"]
    Trash -->|Keep| Edit
    Cancel --> View
    Edit -->|✕ on a booked table| Cancel
    Edit -->|Done| View
    View -->|budget card| Budget["Planned total vs trip budget<br/>your choice · cheapest option · estimate"]
    View -->|Payments · Pay| Pay["Mock payment sheet<br/>card · JazzCash · Easypaisa"]
    Pay --> Paid["Paid, receipt RC-…<br/>non-refundable"]
    View -->|12| Cal["Consent, sync<br/>Google Calendar links + .ics"]
    View -->|Share| Share["Read-only link<br/>WhatsApp · Email · Preview"]
    View -->|Offline badge| Cache["Toggle cached block<br/>NFR4"]
```

### Guest and offline gating

Which actions stay available when the visitor is a guest, a traveller or an owner, or has no connection.

```mermaid
flowchart TD
    Action["User taps an action"] --> Kind{"Action type"}
    Kind -->|Browse, search, read reviews,<br/>add to itinerary, trip plan| Online{"Offline?"}
    Kind -->|Share, Invite, Calendar, Profile,<br/>Password, write a review| Guest{"Signed in?"}
    Guest -->|no| SignIn["Profile sheet: Sign in · Create account<br/>trip moves into the account"]
    Guest -->|yes| Online
    Kind -->|Owner dashboard or owner action| Owner{"That owner<br/>signed in?"}
    Owner -->|guest| Login["Sign-in page<br/>says whose account is needed"]
    Owner -->|traveller or other owner| Refused["Not allowed (403)"]
    Owner -->|yes| Online
    Kind -->|Pay a fee, remove a booked destination| Online
    Online -->|no| Do["Perform action, update state, toast"]
    Online -->|yes, needs network| Block["Toast: you are offline<br/>saved itinerary still available<br/>no cancellation requests or payments"]
    Online -->|yes, itinerary view| Cached["Show cached blocks"]
```

### Stay recommendations (Match score)

How FR3 picks, FR4 filters and the trip budget work together on the Stays tab.

```mermaid
flowchart TD
    Trip["Stop being searched<br/>city · dates · nights · party"] --> Ctx["Context<br/>party type, typical price,<br/>target spots"]
    Spot{"Near tourist spot<br/>chosen?"} -->|yes| Target["That spot"]
    Spot -->|no, sights on plan| Planned["Sights on your itinerary"]
    Spot -->|no| Nearest["Each stay's nearest spot"]
    Target --> Ctx
    Planned --> Ctx
    Nearest --> Ctx
    Live["Live data<br/>partner rate + rooms left,<br/>ratings incl. new reviews"] --> Score
    Ctx --> Score["Match % = 30% rating + 25% distance<br/>+ 20% value + 15% party fit<br/>+ 10% travellers like you"]
    Score --> Caveats["Caveats<br/>camping with under-10s, far away,<br/>sold out halves the score"]
    Caveats --> Filters["FR4 filters<br/>max price · min rating · type · within km"]
    Budget["Trip budget<br/>budget.py: trip total with each stay"] --> Fit{"Within budget?"}
    Filters --> Fit
    Fit --> Picks["Recommended for you<br/>fits first, then least over<br/>top 3, Best match tag"]
    Fit -->|Within budget only| List["Sorted list<br/>match · price · nearest · rating · reviews<br/>each card: trip total vs budget"]
    Fit --> List
    Picks -->|children under 10| Camp["Camping never first<br/>No hotel fits? closest hotel named"]
    List -->|children under 10| CampLast["Camping after every other stay,<br/>in every sort order"]
    List -->|why?| Breakdown["Score breakdown per factor"]
```

### Reviews for stays and restaurants

Traveller reads and writes reviews (shared with everyone, only the author can delete), the owner replies when signed in, and the rating feeds back into search.

```mermaid
sequenceDiagram
    actor T as Traveller
    participant UI as Browser (reviews.js)
    participant F as Flask app.py
    participant R as reviews.py
    actor H as Hotel or restaurant owner
    T->>UI: Tap "N reviews" on a stay or restaurant
    UI->>F: GET /reviews/stay/isb-margalla
    F->>R: summary (bars, aspects) + review list
    F-->>UI: Reviews sheet
    T->>UI: Tap 3★ bar or Family chip, change sort
    UI->>F: GET /reviews/...?stars=3&trip=Family
    F-->>UI: Filtered list, same sheet
    T->>UI: Write a review, 4★, Family, text
    UI->>F: POST /api/reviews (signed in, online)
    F->>R: add_review validates, one per traveller per place, author = this account
    F-->>UI: new rating and count, page reloads, sheet reopens
    Note over F,R: Card stars, min-rating filter and Match % now include it
    H->>F: Sign in as the owner, GET /hotel or /restaurant
    F-->>H: Guest Reviews card (every traveller's reviews), low ratings without reply flagged
    H->>F: POST /api/reviews/reply
    F->>R: set_reply (signed-in owner of this listing only)
    T->>UI: Open the reviews again
    UI-->>T: "Response from the owner" under the review
```

### Restaurant owner flow

How Ali signs in and moves between the Clean Restaurant Dashboard, Menu Management and the sheets, and what reaches travellers.

```mermaid
flowchart TD
    SignIn["Sign in as Ali's Kitchen owner<br/>or prototype bar in demo mode"] --> Dash
    Dash["Clean Restaurant Dashboard<br/>Hi Ali"] -->|Edit| Hours["Hours editor<br/>day by day or range"]
    Menu["Menu Management<br/>expanded dialog"] -->|Edit| Hours
    Hours -->|Save| Summary["Grouped summary<br/>Mon–Wed: 10am – 5pm"]
    Dash -->|Menu Mgmt| Menu
    Dash -->|Promote or Promo| Promote["Promote sheet<br/>dishes, days, audience"]
    Menu -->|Promote| Promote
    Dash -->|Confirm all bookings| Confirmed["Pending → Confirmed"]
    Dash -->|Manage Reservations| Bookings["Current Bookings<br/>confirm or decline one"]
    Bookings -->|Cancel requested| CancelReq["Approve cancellation · Keep booking"]
    CancelReq -->|either way| Traveller
    Dash -->|Guest Reviews| Reviews["Filter by stars or trip type<br/>Reply · Edit reply"]
    Menu -->|type in a price cell| Inline["Inline save + green flash"]
    Menu -->|row pencil| ItemPrice["Change price of one dish"]
    Menu -->|tick rows + Change Price| Bulk["Change by % or PKR"]
    Menu -->|tick rows + Release Offer| Offer["Offer: name, %, days"]
    Menu -->|Hide Notification| Alert["Booking alert hidden<br/>Show booking alert restores"]
    Promote --> Traveller["Traveller Dining card<br/>Promoted, offers, price, hours"]
    Offer --> Traveller
    Inline --> Traveller
    Summary --> Traveller
    Reviews -->|reply| Traveller
    Bookings -->|confirm, decline, back to Pending| Traveller
```

### Traveller booking reaches the owners

Sequence for a traveller booking a table at Ali's Kitchen and pre-booking Margalla View Hotel, with each owner signed in on their own device. The restaurant and hotel are shared, so each answer reaches that traveller. Both accept dates up to 6 months ahead.

```mermaid
sequenceDiagram
    actor T as Traveller
    participant UI as Browser
    participant F as Flask (blueprints)
    participant S as state.py
    actor R as Restaurant owner
    actor H as Hotel owner
    T->>UI: Dining, Ali's Kitchen, Book table 4 people at 3:30pm
    UI->>F: POST /api/restaurant/book (open to travellers)
    F->>S: date within 6 months, opening hours, add_booking (Pending, traveller = this account)
    F-->>UI: Table requested
    R->>F: Sign in, GET /restaurant/menu
    F-->>R: Live alert "Guest booked a table of 4"
    R->>F: POST /api/restaurant/bookings/confirm-all
    F->>S: traveller_for(booking): that traveller's itinerary says Confirmed by restaurant
    T->>UI: Stays, Margalla View Hotel, Pre-book
    UI->>F: POST /api/itinerary/add (stay, prebook)
    F->>S: stop dates within 6 months, add_hotel_booking assigns a free Standard room
    F-->>UI: Request sent, Rm 108, Awaiting hotel
    H->>F: Sign in, GET /hotel
    F-->>H: Bell count +1, new Incoming Booking Alert
    H->>F: POST /api/hotel/bookings/decide (accept)
    F->>S: Confirmed, room Booked (online), that traveller's stay says Confirmed by hotel + update banner
    H->>F: Daily Rates for any date up to 6 months, Calendar month by month
```

### Hotel room states

How one room changes status from the Room Status cards, booking alerts, cancellation requests and the room sheet.

```mermaid
stateDiagram-v2
    state "Cancel requested<br/>(still held)" as CancelRequested
    state "Booked (walk-in)" as Booked
    state "Booked (online)" as BookedOnline
    [*] --> Available
    Available --> Closed: switch OFF
    Closed --> Available: switch ON
    Available --> Booked: walk-in
    Booked --> Booked: paid at desk
    Booked --> Available: check out
    Available --> Held: pre-book for today
    Held --> BookedOnline: owner accepts
    Held --> Available: owner declines
    BookedOnline --> Available: check out
    Held --> CancelRequested: traveller removes
    BookedOnline --> CancelRequested: traveller removes
    CancelRequested --> Available: owner approves (any fee)
    CancelRequested --> BookedOnline: owner keeps (was confirmed)
    CancelRequested --> Held: owner keeps (was pending)
```

### Recommender pipeline

How a trip context and the event logs become the ranked Trending Destinations cards.

```mermaid
flowchart TD
    Inputs["Trip inputs<br/>dates · From · adults · children · trip budget"] --> Ctx["ContextMatch<br/>season 40% · party 30%<br/>budget 15%: fare alone above it = Above your budget<br/>fare from From 15%"]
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

### Sign-in and access

Who can do what: guests, travellers (email + password or Google) and the two owners, and how a guest's trip follows them into an account.

```mermaid
flowchart TD
    Visit([Open the app]) --> Guest["Guest<br/>trip kept in this browser"]
    Guest -->|Create account| SignUp["Name · email · mobile · password<br/>validated, password hashed with scrypt"]
    Guest -->|Sign in| Check{"Email + password<br/>match the hash?"}
    Guest -->|Continue with Google| Google["Google sign-in<br/>Authlib, OpenID Connect"]
    Check -->|no| Wrong["Email or password is incorrect<br/>5 tries: 1-minute pause"]
    Wrong --> Check
    Google --> Verified{"Google email<br/>verified?"}
    Verified -->|no| Refuse["Back to sign-in with a message"]
    Verified -->|yes, same email exists| Link["Link Google to that account"]
    Verified -->|yes, new| NewG["New traveller account"]
    SignUp --> Move
    Check -->|yes, traveller| Move{"Account has<br/>a saved trip?"}
    Link --> Move
    NewG --> Move
    Move -->|no| Moved["Guest trip moves into the account"]
    Move -->|yes| Loaded["Saved trip loads<br/>guest trip is not merged"]
    Check -->|yes, owner| OwnerHome["Their dashboard<br/>/restaurant or /hotel"]
    Moved --> Saved[("SQLite<br/>trip saved after every change")]
    Loaded --> Saved
    Saved -->|another browser or a restart| Loaded
    OwnerHome --> Guard{"Owner page or action"}
    Guard -->|that owner| Allowed["Allowed"]
    Guard -->|guest| Login["Sign-in page: whose account is needed"]
    Guard -->|traveller or other owner| Forbidden["Not allowed"]
```

### Cancelling a booking

A traveller removes a destination with a confirmed hotel stay (untick the card, or the trash icon in Edit mode); the hotel owner, signed in elsewhere, decides; any fee is paid in the app.

```mermaid
sequenceDiagram
    actor T as Traveller
    participant UI as Browser
    participant F as Flask
    participant S as state.py
    actor H as Hotel owner
    T->>UI: Tap ✓ on the Islamabad card
    UI->>F: POST /api/itinerary/quick-remove
    F->>S: removal_preview: bookings to cancel, plans to remove
    F-->>UI: needs_confirm, preview
    UI-->>T: Remove Islamabad? Remove & request cancellation · Edit booking instead · Keep Islamabad
    T->>UI: Remove & request cancellation
    UI->>F: POST /api/itinerary/quick-remove (confirm)
    F->>S: booking becomes Cancel requested, room stays held
    F->>S: plans removed, the stay stays as Cancellation requested
    F-->>UI: Islamabad removed, request sent to Margalla View Hotel
    H->>F: GET /hotel (signed in)
    F-->>H: Cancel requested at the top of the alerts, bell +1
    alt owner keeps the booking
        H->>F: POST /api/hotel/bookings/cancellation (approve false)
        F->>S: back to Confirmed, the traveller sees Confirmed by hotel + banner
    else owner approves
        H->>F: POST /api/hotel/bookings/cancellation (approve, no charge / full / custom fee)
        F->>S: Cancelled, room released, stay leaves the itinerary
        F->>S: a fee becomes a Due payment in the traveller's account
        T->>UI: Itinerary, Payments, Pay
        UI->>F: POST /api/payments/pay (mock card / JazzCash / Easypaisa)
        F->>S: Paid, receipt RC-…, booking marked fee paid
        F-->>H: view all shows Fee PKR … · paid
    end
```

### Booking statuses

The life of a hotel booking or a traveller's table, from request to answer, cancellation and fee.

```mermaid
stateDiagram-v2
    [*] --> Pending: traveller pre-books / books a table
    Pending --> Confirmed: owner accepts
    Pending --> Declined: owner declines
    Confirmed --> Pending: restaurant sets it back to Pending
    Pending --> CancelRequested: traveller removes it
    Confirmed --> CancelRequested: traveller removes it
    CancelRequested --> Pending: owner keeps it (was pending)
    CancelRequested --> Confirmed: owner keeps it (was confirmed)
    CancelRequested --> Cancelled: owner approves
    Cancelled --> [*]
    Declined --> [*]
    state Cancelled {
        [*] --> NoCharge
        [*] --> FeeDue: hotel charges full or custom fee
        FeeDue --> FeePaid: traveller pays (mock), no refunds
    }
```

### Trip budget

How the budget turns into the trip estimate and the within / over marks on every option (`budget.py`).

```mermaid
flowchart TD
    Budget["Trip budget<br/>whole group: travel + stays + food"] --> Est
    Plan["Trip plan<br/>From · stops · nights · party"] --> Est
    Chosen["Chosen in the itinerary<br/>fares · stays"] --> Est["Estimate<br/>chosen, else cheapest fare per leg<br/>+ chosen, else cheapest stay per stop × nights × rooms<br/>+ 2 meals a day × PKR 900 a person, children half"]
    Est --> Line["Search: budget line<br/>cheapest plan within / over"]
    Est --> FareFit["Each fare: trip total if picked"]
    Est --> StayFit["Each stay: trip total if picked"]
    Est --> MealFit["Each restaurant: meal for the group<br/>vs food money left per meal"]
    FareFit --> Filter{"Within budget only?"}
    StayFit --> Filter
    MealFit --> Filter
    Filter -->|on| Hidden["Only options that fit<br/>N over budget hidden · show all"]
    Filter -->|off| Marked["Every option, marked within / over"]
    StayFit --> Picks["Recommended for you<br/>fits first, then least over"]
    Est --> Card["Itinerary budget card<br/>planned total, bar, per-item lines"]
```
