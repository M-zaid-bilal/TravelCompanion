"""
notifier.py
WhatsApp and email messages about bookings and cancellations, for both sides: the
customer and the restaurant / hotel. Also trip invites for family members.

Messages go out the same way as "Share itinerary": through the person's own WhatsApp
and email apps, with no API keys. Each message gets a click-to-chat link
(https://wa.me/<number>?text=...) and a mailto: link with the subject and body filled in.
After a booking or cancellation the app opens a "Send updates" sheet with those buttons
(static/js/app.js), and every message is also listed in the Messages outbox (/outbox).

Messages made during a request are collected in flask.g so the JSON answer can carry
them to the browser (app.py adds them as "messages").
"""

import datetime as dt
import re
import uuid
from urllib.parse import quote

try:
    from flask import g, has_request_context
except ImportError:              # notifier works without Flask too (scripts)
    g, has_request_context = None, lambda: False

OUTBOX_LIMIT = 300

# Booking events and who hears about each one
EVENTS = ("booked", "confirmed", "declined", "cancel_requested", "cancelled", "cancel_refused")
TO_BUSINESS = {"booked", "cancel_requested", "cancelled", "cancel_refused"}
SUBJECTS = {
    "booked": "Booking request received",
    "confirmed": "Booking confirmed",
    "declined": "Booking declined",
    "cancel_requested": "Cancellation requested",
    "cancelled": "Booking cancelled",
    "cancel_refused": "Cancellation not accepted",
}


# ---------------------------------------------------------------------------
# Addresses
# ---------------------------------------------------------------------------
def whatsapp_number(phone):
    """'0300-1234567' / '+92 300 1234567' -> '923001234567' (international, digits only); None if unusable."""
    digits = re.sub(r"\D", "", phone or "")
    if digits.startswith("0"):
        digits = "92" + digits[1:]
    return digits if digits.startswith("92") and 11 <= len(digits) <= 13 else None


def valid_email(email):
    return bool(email) and re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) is not None


# ---------------------------------------------------------------------------
# Message text
# ---------------------------------------------------------------------------
def booking_text(event, audience, business, customer, what, fee=0):
    """One message. audience is 'customer' or 'business'."""
    biz, name = business["name"], customer["name"] or "Guest"
    if audience == "customer":
        text = {
            "booked": f"Hi {name}, your booking request at {biz} ({what}) was received. {biz} will confirm it soon.",
            "confirmed": f"Hi {name}, {biz} confirmed your booking: {what}.",
            "declined": f"Hi {name}, {biz} could not accept your booking: {what}. Please try another time or place.",
            "cancel_requested": f"Hi {name}, we asked {biz} to cancel your booking: {what}. "
                                "You'll hear back when they answer.",
            "cancelled": f"Hi {name}, {biz} cancelled your booking: {what}. "
                         + (f"A cancellation fee of PKR {fee:,} is due; pay it under Payments in the app."
                            if fee else "There is no charge."),
            "cancel_refused": f"Hi {name}, {biz} could not cancel your booking: {what}. It is still booked.",
        }[event]
    else:
        contact = f" ({customer['phone']})" if customer.get("phone") else ""
        text = {
            "booked": f"New booking from {name}{contact}: {what}. Open your dashboard to confirm or decline it.",
            "cancel_requested": f"{name}{contact} asked to cancel: {what}. Open your dashboard to approve or keep it.",
            "cancelled": f"Cancelled: {name}'s booking, {what}." + (f" Cancellation fee PKR {fee:,}." if fee else ""),
            "cancel_refused": f"Kept: {name}'s booking, {what}, was not cancelled. The guest has been told.",
        }[event]
    return f"{SUBJECTS[event]} · {biz}", text + "\n\n— Our Travel Companion"


# ---------------------------------------------------------------------------
# Sending: click-to-send links (WhatsApp click-to-chat and mailto:)
# ---------------------------------------------------------------------------
def whatsapp_link(number, body):
    return f"https://wa.me/{number}?text={quote(body)}"


def email_link(address, subject, body):
    return f"mailto:{quote(address, safe='@')}?subject={quote(subject)}&body={quote(body)}"


def send(outbox, channel, to, subject, body, meta=None):
    """Record one message in the outbox with its WhatsApp / email link."""
    link = whatsapp_link(to, body) if channel == "whatsapp" else email_link(to, subject, body)
    entry = {"id": "msg-" + uuid.uuid4().hex[:8], "channel": channel, "to": to, "subject": subject, "body": body,
             "link": link, "status": "Ready to send", "at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
             **(meta or {})}
    outbox.insert(0, entry)
    del outbox[OUTBOX_LIMIT:]
    if has_request_context():
        g.setdefault("new_messages", []).append(entry)
    return entry


def mark_sent(outbox, message_id):
    entry = next((m for m in outbox if m["id"] == message_id), None)
    if entry:
        entry["status"] = "Sent"
    return entry


def send_to(outbox, party, subject, body, meta=None):
    """WhatsApp to the party's mobile and email to their address (whichever they have)."""
    sent = []
    number = whatsapp_number(party.get("phone"))
    if number:
        sent.append(send(outbox, "whatsapp", number, subject, body, meta))
    if valid_email(party.get("email")):
        sent.append(send(outbox, "email", party["email"], subject, body, meta))
    return sent


def booking_event(outbox, event, kind, business, customer, what, fee=0, traveller_key=""):
    """
    A booking or cancellation happened: message the customer, and the restaurant / hotel
    for the events in TO_BUSINESS. kind is 'restaurant' or 'hotel'.
    """
    meta = {"kind": kind, "event": event, "traveller": traveller_key or ""}
    sent = []
    subject, body = booking_text(event, "customer", business, customer, what, fee)
    sent += send_to(outbox, customer, subject, body, {**meta, "audience": "customer", "name": customer["name"]})
    if event in TO_BUSINESS:
        subject, body = booking_text(event, "business", business, customer, what, fee)
        sent += send_to(outbox, business, subject, body, {**meta, "audience": kind, "name": business["name"]})
    return sent


def invite(outbox, contact, via, inviter, role, link, traveller_key=""):
    """Trip invite to a family member, by WhatsApp or email depending on the contact."""
    can = "view and edit" if role == "Can edit" else "view"
    subject = f"{inviter} invited you to their trip"
    body = (f"{inviter} invited you to {can} their trip on Our Travel Companion.\n"
            f"Sign in (or create an account) with this {'email' if via == 'email' else 'mobile number'}, "
            f"then open: {link}\n\n— Our Travel Companion")
    party = {"email": contact} if via == "email" else {"phone": contact}
    return send_to(outbox, party, subject, body, {"kind": "invite", "event": "invite", "audience": "member",
                                                  "name": contact, "traveller": traveller_key})
