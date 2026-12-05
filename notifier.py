"""
notifier.py
WhatsApp and email messages about bookings and cancellations, sent automatically to
both sides: the customer and the restaurant / hotel. Also trip invites for family.

Nobody is asked anything: each message goes out on every channel that is available,
meaning the person has that contact (a mobile number / an email) AND the channel is
set up in .env:

  email     SMTP: SMTP_HOST, SMTP_PORT (587 STARTTLS, 465 SSL), SMTP_USER, SMTP_PASSWORD, SMTP_FROM
  whatsapp  Twilio: TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM (e.g. +14155238886)
            or WhatsApp Cloud API (Meta): WHATSAPP_TOKEN, WHATSAPP_PHONE_ID
            (+ WHATSAPP_TEMPLATE / WHATSAPP_TEMPLATE_LANG for an approved one-variable template)

Every message is logged in the outbox (WORLD.outbox, newest first, shown at /outbox) as
Sending -> Sent / Failed, or "Not set up" when its channel has no credentials. Sending runs
in one background worker, so a booking never waits for a mail server and never fails
because a message did. OTC_SEND_MESSAGES=0 turns real sending off (the tests do this).
"""

import datetime as dt
import os
import queue
import re
import smtplib
import ssl
import threading
import uuid
from email.message import EmailMessage

import requests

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
    subject = "New booking" if (event, audience) == ("booked", "business") else SUBJECTS[event]
    return f"{subject} · {biz}", text + "\n\n— Our Travel Companion"


# ---------------------------------------------------------------------------
# Channels
# ---------------------------------------------------------------------------
def _env(name):
    return (os.environ.get(name) or "").strip()


def sending_enabled():
    return _env("OTC_SEND_MESSAGES") != "0"


def email_provider():
    return "smtp" if _env("SMTP_HOST") else None


def whatsapp_provider():
    if _env("TWILIO_ACCOUNT_SID") and _env("TWILIO_AUTH_TOKEN") and _env("TWILIO_WHATSAPP_FROM"):
        return "twilio"
    if _env("WHATSAPP_TOKEN") and _env("WHATSAPP_PHONE_ID"):
        return "meta"
    return None


def channel_status():
    """For the outbox page: which channels will really send."""
    return {"email": email_provider(), "whatsapp": whatsapp_provider(), "enabled": sending_enabled()}


def _send_email(to, subject, body):
    msg = EmailMessage()
    msg["From"] = _env("SMTP_FROM") or _env("SMTP_USER")
    msg["To"], msg["Subject"] = to, subject
    msg.set_content(body)
    host, port = _env("SMTP_HOST"), int(_env("SMTP_PORT") or 587)
    if port == 465:
        smtp = smtplib.SMTP_SSL(host, port, timeout=20, context=ssl.create_default_context())
    else:
        smtp = smtplib.SMTP(host, port, timeout=20)
    with smtp:
        if port != 465:
            smtp.starttls(context=ssl.create_default_context())
        if _env("SMTP_USER"):
            smtp.login(_env("SMTP_USER"), _env("SMTP_PASSWORD"))
        smtp.send_message(msg)


def _send_whatsapp(number, body):
    if whatsapp_provider() == "twilio":
        sid = _env("TWILIO_ACCOUNT_SID")
        sender = _env("TWILIO_WHATSAPP_FROM").removeprefix("whatsapp:")
        r = requests.post(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                          data={"From": f"whatsapp:{sender}", "To": f"whatsapp:+{number}", "Body": body},
                          auth=(sid, _env("TWILIO_AUTH_TOKEN")), timeout=20)
    else:
        if _env("WHATSAPP_TEMPLATE"):     # business-initiated messages need an approved template
            message = {"type": "template", "template": {
                "name": _env("WHATSAPP_TEMPLATE"), "language": {"code": _env("WHATSAPP_TEMPLATE_LANG") or "en"},
                "components": [{"type": "body", "parameters": [
                    {"type": "text", "text": re.sub(r"\s*\n+\s*", " · ", body)[:1000]}]}]}}
        else:
            message = {"type": "text", "text": {"body": body}}
        r = requests.post(f"https://graph.facebook.com/v20.0/{_env('WHATSAPP_PHONE_ID')}/messages",
                          json={"messaging_product": "whatsapp", "to": number, **message},
                          headers={"Authorization": f"Bearer {_env('WHATSAPP_TOKEN')}"}, timeout=20)
    if r.status_code >= 300:
        raise RuntimeError(f"{r.status_code}: {r.text[:200]}")


# One background worker sends everything in order, outside the request (and its write lock).
_QUEUE = queue.Queue()
_worker = None


def _work():
    while True:
        entry = _QUEUE.get()
        try:
            if entry["channel"] == "email":
                _send_email(entry["to"], entry["subject"], entry["body"])
            else:
                _send_whatsapp(entry["to"], entry["body"])
            entry["status"], entry["error"] = "Sent", ""
        except Exception as error:     # bad credentials, no network ...: logged, never breaks a booking
            entry["status"], entry["error"] = "Failed", str(error)[:300]
        entry["sent_at"] = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        _QUEUE.task_done()


def _dispatch(entry):
    """Queue the message if its channel is set up; otherwise mark why it wasn't sent."""
    global _worker
    provider = email_provider() if entry["channel"] == "email" else whatsapp_provider()
    if not sending_enabled():
        entry["status"], entry["error"] = "Not sent", "Sending is switched off (OTC_SEND_MESSAGES=0)."
    elif provider is None:
        entry["status"] = "Not set up"
        entry["error"] = ("Email isn't set up: add SMTP_HOST etc. to .env." if entry["channel"] == "email" else
                          "WhatsApp isn't set up: add Twilio or WhatsApp Cloud API keys to .env.")
    else:
        entry["status"], entry["error"], entry["provider"] = "Sending", "", provider
        if _worker is None or not _worker.is_alive():
            _worker = threading.Thread(target=_work, name="notifier", daemon=True)
            _worker.start()
        _QUEUE.put(entry)
    return entry


def wait_until_sent(timeout=30):
    """Scripts / tests: block until the queue is empty."""
    deadline = dt.datetime.now() + dt.timedelta(seconds=timeout)
    while _QUEUE.unfinished_tasks and dt.datetime.now() < deadline:
        threading.Event().wait(0.05)


def send(outbox, channel, to, subject, body, meta=None):
    """Log one message in the outbox and send it automatically."""
    entry = {"id": "msg-" + uuid.uuid4().hex[:8], "channel": channel, "to": to, "subject": subject, "body": body,
             "status": "", "error": "", "at": dt.datetime.now().strftime("%Y-%m-%d %H:%M"), **(meta or {})}
    outbox.insert(0, entry)
    del outbox[OUTBOX_LIMIT:]
    return _dispatch(entry)


def retry(outbox, message_id):
    """Send a Failed / Not set up message again (e.g. after adding the keys)."""
    entry = next((m for m in outbox if m["id"] == message_id), None)
    if entry and entry["status"] != "Sent":
        _dispatch(entry)
    return entry


def send_to(outbox, party, subject, body, meta=None):
    """Every channel the party can be reached on: WhatsApp to their mobile and email to their address."""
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
