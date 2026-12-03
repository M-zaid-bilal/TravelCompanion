"""
views/restaurant_menu.py
Menu Management View (Menu Mgmt) for the Restaurant Owner and its endpoints:
inline / per-item price changes, menu-level Change Price, availability,
Release Offer and the dismissible live booking alert.

Wireframe notes carried into the code:
  * The Menu Management dialog is drawn in its EXPANDED state, so every price
    is an inline editable field (no separate edit screen is needed).
  * Each product has its own compact "change price" button, and the menu as a
    whole also has Change Price and Promote, which act on the ticked rows.
"""

from flask import Blueprint, render_template

import restaurant_service as rs
from helpers import current_state, fail, ok, payload
from views.owner_context import owner_context

bp = Blueprint("restaurant_menu", __name__)


@bp.route("/restaurant/menu")
def menu():
    state = current_state()
    return render_template("restaurant/menu.html", view="restaurant_menu", **owner_context(state))


@bp.post("/api/restaurant/menu/price")
def api_inline_price():
    """Inline edit of one price cell."""
    state = current_state()
    data = payload()
    price = rs.clean_price(data.get("price"))
    if price is None:
        return fail(f"Price must be between PKR {rs.MIN_PRICE} and PKR {rs.MAX_PRICE:,}.")
    try:
        tier = int(data.get("tier"))
    except (TypeError, ValueError):
        return fail("Unknown price column")
    old = state.set_price(data.get("item_id"), tier, price)
    if old is None:
        return fail("Menu item not found")
    item = state.find_menu_item(data["item_id"])
    return ok(message=f"{item['name']} ({item['tiers'][tier]['label']}): PKR {old:,} → PKR {price:,}", price=price, old=old)


@bp.post("/api/restaurant/menu/item-prices")
def api_item_prices():
    """Per-item 'change price' sheet: all portions of one dish at once."""
    state = current_state()
    data = payload()
    item = state.find_menu_item(data.get("item_id"))
    if not item:
        return fail("Menu item not found")
    prices = [rs.clean_price(p) for p in data.get("prices", [])]
    if len(prices) != len(item["tiers"]) or None in prices:
        return fail(f"Every price must be between PKR {rs.MIN_PRICE} and PKR {rs.MAX_PRICE:,}.")
    for i, p in enumerate(prices):
        item["tiers"][i]["price"] = p
    return ok(message=f"{item['name']} prices updated", tiers=item["tiers"])


@bp.post("/api/restaurant/menu/bulk-price")
def api_bulk_price():
    """Menu-level Change Price for the ticked rows (or the whole menu)."""
    state = current_state()
    data = payload()
    mode = data.get("mode")
    try:
        value = float(data.get("value"))
    except (TypeError, ValueError):
        return fail("Enter how much to change the price by.")
    if mode == "percent" and not (-50 <= value <= 100 and value != 0):
        return fail("Percent change must be between -50% and +100% (not 0).")
    if mode == "amount" and not (-5000 <= value <= 5000 and value != 0):
        return fail("Amount must be between -5,000 and +5,000 PKR (not 0).")
    if mode not in ("percent", "amount"):
        return fail("Choose percent or amount.")
    item_ids = data.get("item_ids") or []
    if data.get("scope") == "all":
        item_ids = [it["id"] for sec in state.menu_items for it in sec["items"]]
    if not item_ids:
        return fail("Tick at least one item, or choose Whole menu.")
    changed = state.bulk_change_price(item_ids, mode, value)
    sign = "+" if value > 0 else ""
    unit = "%" if mode == "percent" else " PKR"
    return ok(message=f"{sign}{value:g}{unit} applied to {len(changed)} item{'s' if len(changed) != 1 else ''}", changed=changed)


@bp.post("/api/restaurant/menu/availability")
def api_availability():
    state = current_state()
    data = payload()
    item = state.set_availability(data.get("item_id"), data.get("available"))
    if not item:
        return fail("Menu item not found")
    return ok(message=f"{item['name']} is {'available' if item['available'] else 'marked sold out'}",
              available=item["available"])


@bp.post("/api/restaurant/offers")
def api_release_offer():
    state = current_state()
    data = payload()
    title = (data.get("title") or "").strip()
    try:
        percent = int(data.get("percent"))
        days = int(data.get("days"))
    except (TypeError, ValueError):
        return fail("Enter the discount and how many days it runs.")
    item_ids = [i for i in (data.get("item_ids") or []) if state.find_menu_item(i)]
    if not 3 <= len(title) <= 40:
        return fail("Give the offer a short name (3 to 40 characters).")
    if not 5 <= percent <= 50:
        return fail("Discount must be between 5% and 50%.")
    if not 1 <= days <= 30:
        return fail("An offer can run for 1 to 30 days.")
    if not item_ids:
        return fail("Tick the items the offer applies to.")
    offer = state.release_offer(title, percent, item_ids, days)
    return ok(message=f"Offer released: {title} ({percent}% off {len(item_ids)} item{'s' if len(item_ids) != 1 else ''}). Travellers can see it now.",
              offer=offer)


@bp.post("/api/restaurant/offers/end")
def api_end_offer():
    current_state().end_offer(payload().get("id"))
    return ok(message="Offer ended")


@bp.post("/api/restaurant/notification")
def api_notification():
    state = current_state()
    data = payload()
    state.booking_notification_visible = bool(data.get("visible")) if "visible" in data else not state.booking_notification_visible
    return ok(visible=state.booking_notification_visible,
              message="Booking alert shown" if state.booking_notification_visible else "Booking alert hidden")
