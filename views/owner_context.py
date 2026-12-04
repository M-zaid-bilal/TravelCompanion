"""
views/owner_context.py
Builds the template data shared by the Restaurant Dashboard and Menu Management
screens, so both show the same hours, dishes, bookings and alert.
"""

import datetime as dt

import restaurant_service as rs
from mock_data import WEEK_DAYS


def booking_view(state, booking):
    """Adds display fields, including a warning when the time is outside opening hours."""
    date = dt.date.fromisoformat(booking["date"])
    day = state.operating_hours[date.weekday()]
    return dict(booking,
                day_name=WEEK_DAYS[date.weekday()],
                is_today=date == dt.date.today(),
                time_text=rs.ampm(booking["time"]),
                outside_hours=not rs.is_open_at(day, booking["time"]),
                day_hours=rs.day_hours_text(day))


def owner_context(state):
    items = {it["id"]: it for sec in state.menu_items for it in sec["items"]}
    dishes = []
    for d in state.popular_dishes:
        item = items.get(d["item_id"])
        dishes.append(dict(d, promoted=rs.is_promoted(d["item_id"], state.active_promotions),
                           price=item["tiers"][0]["price"] if item else None,
                           available=item["available"] if item else True))
    promotions = [dict(p, names=[items[i]["name"] for i in p["item_ids"] if i in items])
                  for p in state.active_promotions if rs.is_active(p)]
    offers = [dict(o, names=[items[i]["name"] for i in o["item_ids"] if i in items])
              for o in state.active_offers if rs.is_active(o)]
    bookings = [booking_view(state, b) for b in state.current_bookings if b["status"] not in ("Declined", "Cancelled")]
    alert = state.notification_booking()
    return {
        "hours_summary": rs.hours_summary(state.operating_hours),
        "hours_days": [dict(d, text=rs.day_hours_text(d), short=d["day"][:3]) for d in state.operating_hours],
        "today_index": rs.today_index(),
        "dishes": dishes,
        "promotions": promotions,
        "offers": offers,
        "bookings": bookings,
        "pending_count": sum(1 for b in bookings if b["status"] == "Pending"),
        "cancel_count": sum(1 for b in bookings if b["status"] == "Cancel requested"),
        "alert": booking_view(state, alert) if alert else None,
        "menu_lookup": items,
        "item_offer": {i: rs.offer_percent(i, state.active_offers) for i in items if rs.offer_percent(i, state.active_offers)},
        "item_promoted": {i for i in items if rs.is_promoted(i, state.active_promotions)},
    }
