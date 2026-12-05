# Our Travel Companion: User Guide

This guide shows how to use the app as a **traveller**, a **restaurant owner** (Ali's Kitchen, Karachi) or a **hotel owner** (Margalla View Hotel, Islamabad). For installing and running the app, see the [README](README.md#quick-start).

**Inside the app**, tap **Help** in the bottom bar: it shows only the sections for your role.

**Contents:** [Getting started](#1-getting-started) · [Plan a trip](#2-plan-a-trip) · [Search and book](#3-search-and-book) · [Your itinerary](#4-your-itinerary) · [Cancel a booking](#5-cancel-a-booking) · [WhatsApp and email updates](#6-whatsapp-and-email-updates) · [Plan together with family](#7-plan-together-with-family) · [Restaurant owners](#8-restaurant-owners) · [Hotel owners](#9-hotel-owners) · [Accessibility and offline use](#10-accessibility-and-offline-use) · [Questions](#11-common-questions)

---

## 1. Getting started
<!-- roles: traveller -->

Open the app in your browser (for example **http://127.0.0.1:5000**). On a computer it appears inside a phone frame; on a phone it fills the screen.

### Signing in

You can search and plan **without an account**. Your trip then lives in this browser only. Sign in to:

- keep your trip in your account, on any device,
- share it, invite family, sync it to Google Calendar and write reviews.

| To…                    | Do this                                                                        |
| ---------------------- | ------------------------------------------------------------------------------ |
| Create an account      | **Sign in → Create account**: name, email, mobile (optional) and a password  |
| Use Google             | **Continue with Google**                                                       |
| Change your details    | Tap your **profile** icon → **Profile**                                         |
| Change your password   | Profile → **Change password**                                                  |

Passwords need at least 8 characters with letters and a number. After 5 wrong attempts, sign-in pauses for a minute.

If you sign in after planning as a guest, your trip moves into your account (when the account doesn't have a trip yet).

> **Trying the demo?** Use the demo traveller `ayesha.khan@example.com` / `travel123`. The dark bar above the phone switches between the traveller, restaurant and hotel screens for you.

---

## 2. Plan a trip
<!-- roles: traveller -->

There are two home screens with the same features. Pick whichever you like:

| Minimalist (default)                                                     | Mega                                                                        |
| ------------------------------------------------------------------------ | --------------------------------------------------------------------------- |
| <img src="docs/screenshots/minimal.png" width="230" alt="Minimalist home"> | <img src="docs/screenshots/mega.png" width="230" alt="Mega home">            |
| Top 3 destinations per row, **More** shows the rest. Account options are behind the profile icon. | Every destination at once, with the account options always on the right. |

**Fill in your trip:**

1. **Dates**: start and return date. They start as today to today + 3 days.
2. **From** and **To**: type a city, or tap the **search** icon to pick from the list. The **pin** previews the city on Google Maps.
3. **No. of people**: adults, and children under 10 (this matters for family-friendly suggestions).
4. **Trip budget** (optional): what the whole group wants to spend on travel, stays and food, in PKR.

**Trending Destinations** are ranked for you based on the season, your group and what you've looked at. Each card says why (for example *Peak season pick*).

- Tap a **card** to set it as your destination.
- Tap **+** on a card to add it straight to your itinerary. It turns into a ✓.
- Tap the **✓** to remove it. You're always asked first (see [Cancel a booking](#5-cancel-a-booking)).

**Visiting more than one place?** Once **To** is set, tap **Add stop** to add up to 3 more cities and choose the nights at each.

---

## 3. Search and book
<!-- roles: traveller -->

Tap **Search** to see four tabs for your destination:

| Tab        | What you get                                                                                          |
| ---------- | ----------------------------------------------------------------------------------------------------- |
| **Fares**  | Two-way fares in PKR for your whole group. Pick one to put it in your itinerary.                       |
| **Stays**  | Hotels and guest houses with a **Match %**, filters (price, rating, amenities, distance to sights) and *Recommended for you*. |
| **Dining** | Restaurants with live offers and opening hours.                                                         |
| **Sights** | Things to see, with the best time to visit.                                                             |

If you set a budget, every fare and stay shows the trip total if you pick it: *within budget* or *PKR 9,000 over budget*. Tick **Within budget only** to hide what doesn't fit.

### Book a hotel room

On **Margalla View Hotel** (Islamabad), tap **Pre-book**. Pre-booking is free. The stay appears in your itinerary as **Awaiting hotel** until the hotel answers, then as **Confirmed by hotel** or **Declined by hotel**.

### Book a table

On **Ali's Kitchen** (Karachi), tap **Book table**, then enter the guest name, mobile number, party size, date and time (it must be within opening hours). The table appears as **Awaiting restaurant**, then **Confirmed** or **Declined**.

After either booking, you and the restaurant or hotel are notified automatically: in the app (the 🔔 bell) and by WhatsApp and email (see [section 6](#6-whatsapp-and-email-updates)).

---

## 4. Your itinerary
<!-- roles: traveller -->

Tap **Itinerary** at the bottom of the screen.

<img src="docs/screenshots/itinerary.png" width="260" alt="Itinerary">

- Your trip is shown as **blocks**: one per city and one per journey between cities.
- The **location pills** (ISB, Lhr, Khi - ISB…) highlight one city or journey. **All** shows everything.
- The **calendar grid** shows the dates. Tap a day to jump to it or add something to it.
- Tap **Edit** to change notes, remove events, sights, restaurants or whole blocks. Tap **Done** when finished.
- Answers from the hotel and restaurant appear as **updates** at the top of the screen.
- If you set a budget, a **budget card** compares your plan with it.

**Other buttons at the top:**

| Button       | What it does                                                                     |
| ------------ | -------------------------------------------------------------------------------- |
| **[12]**     | Add your trip to Google Calendar, or download it as a calendar file (`.ics`)       |
| **Share**    | Make a read-only link and send it by WhatsApp or email                             |

---

## 5. Cancel a booking
<!-- roles: traveller -->

You never lose a booking by accident. When you un-tick a city (or delete its block in Edit mode), a sheet lists everything planned there and asks:

- **Remove & request cancellation**: the booking is sent to the hotel or restaurant as a cancellation request. It shows as **Cancellation requested** until they answer.
- **Edit booking instead**: opens the itinerary at that city so you can change one thing. Nothing is removed.
- **Keep *city***: nothing changes.

**What happens next:**

| The owner…                          | You see                                                                    |
| ----------------------------------- | -------------------------------------------------------------------------- |
| approves at no charge               | The booking is removed from your itinerary                                 |
| approves with a fee (hotels only)   | The fee appears under **Payments** at the top of the itinerary             |
| keeps the booking                   | The booking is back to **Confirmed**                                       |

To pay a fee, tap **Pay** and choose card, JazzCash or Easypaisa. You get a receipt number. Paid fees are not refunded.

> In this prototype, payments are simulated: no real money moves.

---

## 6. WhatsApp and email updates
<!-- roles: traveller restaurant hotel -->

You don't need to do anything: every booking and cancellation is sent **automatically** to both the **customer** and the **restaurant or hotel**, on every channel available:

- **In the app**: the 🔔 **bell** at the top of every screen. Tap it to see them all. For travellers, the red number shows how many are new. For owners, it shows bookings waiting for your answer (you can answer them in the popup), and a red dot means new notifications.
- **WhatsApp**: to the mobile number.
- **Email**: to the email address.

| What happened                        | Customer | Restaurant / hotel |
| ------------------------------------ | :------: | :----------------: |
| A booking is made                    |    ✓     |         ✓          |
| The owner confirms or declines       |    ✓     |                    |
| A cancellation is requested          |    ✓     |         ✓          |
| A cancellation is approved or refused |    ✓     |         ✓          |

**Message log:** tap **Messages** in the top bar to see every WhatsApp and email message and whether it was **Sent**. If one **Failed** (for example, no internet), tap **Retry**.

**Where messages go:** WhatsApp goes to the mobile number on the booking; email goes to the email address on the traveller's account. If you book without signing in, there's no email on file, so you get WhatsApp only (when the booking has a mobile number).

---

## 7. Plan together with family
<!-- roles: traveller -->

Invite family members so they can **plan the same trip with you**.

**To invite someone** (you need to be signed in):

1. Open **Invite** (in the menu on Minimalist, or the right-hand column on Mega).
2. Enter their **email** or **mobile number** (03XX-XXXXXXX).
3. Choose a permission:
   - **Can edit**: they can add and remove plans, book, and change notes, just like you.
   - **Can view**: they can only look at the trip.
4. Tap **Send invite**. The invite link is sent to them automatically by WhatsApp or email.

**When you're invited:**

1. Open the link you received.
2. Sign in, or create an account, **with the same email or mobile number the invite was sent to**. Otherwise the link won't open.
3. With **Can edit**, you land on the shared itinerary. A green banner says *Editing Ayesha Khan's trip as family*.
4. Tap **Back to my trip** to return to your own trip. To go back to the family trip later, open **Invite → Family trips you can edit**.

**Good to know:**

- Everyone sees changes as soon as they're made.
- Only the trip owner can invite or remove people. Removing someone ends their access straight away.
- Changing your profile or password while editing a family trip only changes **your own** account.

---

## 8. Restaurant owners
<!-- roles: restaurant -->

Sign in with the restaurant owner account (demo: `ali@aliskitchen.pk` / `kitchen123`).

<img src="docs/screenshots/restaurant_dashboard.png" width="260" alt="Restaurant dashboard">

The 🔔 **bell** at the top of each screen shows how many bookings and cancellation requests are waiting. Tap it to confirm, decline, approve or keep them right there, and to see your notifications.

### Dashboard

| Section              | What you can do                                                                                    |
| -------------------- | -------------------------------------------------------------------------------------------------- |
| **Op Hours**         | Set opening and closing times for each day, or for a range of days at once                           |
| **Recent Orders**    | See today's orders; cancelled orders are struck through                                              |
| **Popular Dishes**   | **Promote** a dish for a number of days                                                              |
| **Current Bookings** | **Confirm** or **Decline** each booking, or **Confirm all bookings**. Bookings outside opening hours are flagged. |

**Cancellation requests** show as *Cancel requested* in Current Bookings. Tap **Approve cancellation** or **Keep booking**. The customer is told automatically: in the app, by WhatsApp and by email.

### Menu Management

- Tap a **price** to change it. It turns green when saved. The ✎ on a row changes every portion size of one dish.
- Tick several dishes, then use **Change Price** (by % or PKR), **Promote** or **Release Offer**.
- Switch a dish between **Available** and **Sold out**.
- **Hide Notification** hides the live booking alert. A new booking shows it again.
- Reply to **Guest Reviews**.

Travellers see your offers, prices, sold-out dishes and hours on your restaurant's card right away. Use **Preview as traveller** to check.

---

## 9. Hotel owners
<!-- roles: hotel -->

Sign in with the hotel owner account (demo: `owner@margallaview.pk` / `margalla123`).

<img src="docs/screenshots/hotel_dashboard.png" width="260" alt="Hotel dashboard">

The bottom bar has three tabs: **Dashboard**, **Rooms** and **Calendar**.

### New bookings

New bookings appear under **Incoming Booking Alerts**. The 🔔 **bell** at the top shows how many are waiting, including cancellation requests. Tap it to answer them; your notifications are listed underneath. A red dot on the bell means new notifications with nothing waiting for an answer.

- Tap **✓** to accept or **✕** to decline. Tap **View** for the details.
- The guest's stay updates in their itinerary straight away, and they're told by WhatsApp and email automatically.

### Cancellation requests

Tap **Approve cancellation…** and choose:

- **No charge**,
- **Full charge** (the whole stay), or
- **Custom fee** (from PKR 1 up to the stay total).

Or tap **Keep booking** to leave it as it was. The guest pays any fee in the app.

### Rates and rooms

- **Daily Rates**: pick a date (up to 6 months ahead), adjust with − / + (PKR 500 steps) or type a rate, then **Apply Rates**. **Reset** goes back to the standard rate.
- **Room Status**: switch a free room **ON** (for sale) or **OFF** (closed). A room with a guest today (🔒) can be taken off sale for new bookings; it closes when the guest checks out.
- Tap a room for **walk-in**, **check-out** or **maintenance**.
- Walk-in and phone guests pay at the desk: tap **Mark paid at desk**.
- **Calendar**: arrivals and rates, month by month.

---

## 10. Accessibility and offline use
<!-- roles: traveller -->

**Access** (top of the Minimalist home) turns on:

- larger text and high contrast,
- thicker borders and focus outlines,
- a screen-reader bar that describes each button you tap. Tick **Speak** to hear it read aloud.

**Offline:** your saved itinerary stays available without internet. In the itinerary, the **Offline view** badge on a block marks it as saved on your phone. Booking, cancelling, sharing and inviting need internet; the app tells you if you try them offline.

---

## 11. Common questions
<!-- roles: traveller -->

**Do I pay when I pre-book a hotel?**
No. Pre-booking and the hotel's confirmation are free. The only possible charge is a cancellation fee, if the hotel sets one when you cancel.

**Why didn't my invite link open?**
You must sign in with the same email or mobile number the invite was sent to. Ask the trip owner to check the address, or invite you again.

**Did my message really go out?**
Tap **Messages** in the top bar. Each message shows *Sent*, *Failed* (tap **Retry**) or *Not set up* (WhatsApp or email hasn't been connected to the app yet).

**Can I book the same hotel twice for one stop?**
No. If you pick a different stay for a stop that already has a booking, the app asks whether to replace it and sends the old hotel a cancellation request.

**Why can't I pick a time for my table?**
The time must be inside the restaurant's opening hours for that day. The error message shows the hours.

**Where is my trip saved?**
When signed in, in your account (it's there in any browser). As a guest, only in this browser session.
