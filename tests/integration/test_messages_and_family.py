"""
WhatsApp + email messages (notifier.py) for bookings and cancellations, and family members
editing a shared trip (invite "Can edit" -> /join/<token>).
"""

from urllib.parse import unquote

import pytest

import notifier
import state as state_store
from support import DEMO_TRAVELLER, live_state

FAMILY = {"name": "Rida Khan", "email": "rida@example.com", "phone": "0301-7654321",
          "password": "family2026", "confirm": "family2026"}


def channels(messages, audience):
    return sorted(m["channel"] for m in messages if m["audience"] == audience)


# ----- notifier ------------------------------------------------------------------
@pytest.mark.parametrize("phone, number", [("0300-1234567", "923001234567"), ("+92 316 2345678", "923162345678"),
                                           ("", None), ("12", None)])
def test_whatsapp_numbers_are_international(phone, number):
    assert notifier.whatsapp_number(phone) == number


def test_links_open_whatsapp_and_email_with_the_message_ready():
    outbox = []
    business = {"name": "Ali's Kitchen", "phone": "0321-1112233", "email": "ali@aliskitchen.pk"}
    customer = {"name": "Rida", "phone": "0300-1234567", "email": "rida@example.com"}
    sent = notifier.booking_event(outbox, "booked", "restaurant", business, customer, "table for 2")
    assert len(sent) == 4 and outbox == sent[::-1]
    wa = next(m for m in sent if m["channel"] == "whatsapp" and m["audience"] == "customer")
    assert wa["link"].startswith("https://wa.me/923001234567?text=") and "Rida" in unquote(wa["link"])
    mail = next(m for m in sent if m["channel"] == "email" and m["audience"] == "restaurant")
    assert mail["link"].startswith("mailto:ali@aliskitchen.pk?subject=") and "New booking" in unquote(mail["link"])


def test_owner_answers_only_message_the_customer():
    outbox = []
    notifier.booking_event(outbox, "confirmed", "hotel", {"name": "H", "phone": "0333-5550101", "email": ""},
                           {"name": "G", "phone": "0300-1234567", "email": ""}, "Rm 101")
    assert [m["audience"] for m in outbox] == ["customer"]


# ----- bookings and cancellations --------------------------------------------------
@pytest.mark.signed_in
def test_table_booking_messages_customer_and_restaurant(api, empty_state):
    api.post("/api/restaurant/view-as-traveller")
    _, body = api.post("/api/restaurant/book", name="Rida", phone="0300-1234567", party=2,
                       date=empty_state.start_date, time="14:00")
    assert body["ok"]
    assert channels(body["messages"], "customer") == ["email", "whatsapp"]       # mobile + account email
    assert channels(body["messages"], "restaurant") == ["email", "whatsapp"]
    assert all(m["link"] for m in body["messages"])


@pytest.mark.signed_in        # a signed-in traveller has a mobile and email on file; a guest has neither
def test_hotel_cancellation_messages_both_sides(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    assert any(m["event"] == "cancel_requested" and m["audience"] == "hotel" for m in empty_state.outbox)
    _, body = api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="custom", fee=5000)
    audiences = {m["audience"] for m in body.get("messages", [])}
    assert audiences == {"customer", "hotel"}, body
    customer = next(m for m in empty_state.outbox if m["audience"] == "customer" and m["event"] == "cancelled")
    assert "PKR 5,000" in customer["body"]


def test_table_cancellation_kept_messages_both_sides(api, table_booking, empty_state):
    block, event, booking = table_booking
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Confirmed")
    api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert booking["status"] == "Cancel requested"
    _, body = api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=False)
    assert {m["audience"] for m in body.get("messages", [])} == {"customer", "restaurant"}, body


def test_restaurant_owner_sees_its_messages_in_the_outbox(api, table_booking):
    html = api.page("/outbox")
    assert "New booking from Test Guest" in html and "wa.me/92" in html


def test_marking_a_message_sent(api, table_booking, empty_state):
    message = empty_state.outbox[0]
    code, body = api.post("/api/outbox/sent", id=message["id"])
    assert body["ok"] and message["status"] == "Sent"


# ----- family members editing the trip ---------------------------------------------
def signup(app, data):
    c = app.test_client()
    c.get("/minimal")
    assert c.post("/api/auth/signup", json=data).get_json()["ok"]
    return c


def login_owner(app):
    c = app.test_client()
    c.get("/minimal")
    assert c.post("/api/auth/login", json=DEMO_TRAVELLER).get_json()["ok"]
    return c


def invite(owner, contact, role="edit"):
    body = owner.post("/api/invite", json={"contact": contact, "role": role}).get_json()
    assert body["ok"], body
    return body["link"].split("/join/")[1], body


def test_invite_sends_the_join_link_by_whatsapp_or_email(app):
    owner = login_owner(app)
    token, body = invite(owner, "rida@example.com")
    assert [m["channel"] for m in body["messages"]] == ["email"]
    assert token in unquote(body["messages"][0]["link"])
    _, body = invite(owner, "0301-7654321")
    assert [m["channel"] for m in body["messages"]] == ["whatsapp"]


def test_family_member_with_edit_rights_edits_the_owners_trip(app):
    owner = login_owner(app)
    token, _ = invite(owner, FAMILY["email"])
    member = signup(app, FAMILY)
    resp = member.get(f"/join/{token}")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/itinerary")
    owner_state = live_state(owner)
    assert live_state(member) is owner_state
    assert "Editing <b>Ayesha Khan</b>" in member.get("/itinerary").get_data(as_text=True)
    before = owner_state.item_count()
    assert member.post("/api/itinerary/quick-add", json={"id": "lahore"}).get_json()["ok"]
    assert owner_state.item_count() > before                    # the owner sees the member's change
    assert any("Rida Khan joined this trip as family" in n["text"] for n in owner_state.traveller_updates)
    # members can't invite; their profile edits change their own account only
    assert member.post("/api/invite", json={"contact": "x@example.com"}).status_code == 403
    member.post("/api/profile", json={"name": "Rida K", "phone": ""})
    assert owner_state.profile["name"] == "Ayesha Khan"


def test_switching_back_to_own_trip_and_losing_access(app):
    owner = login_owner(app)
    token, body = invite(owner, FAMILY["email"])
    member = signup(app, FAMILY)
    member.get(f"/join/{token}")
    owner_state = live_state(owner)
    assert member.post("/api/trip/switch", json={"owner": "mine"}).get_json()["ok"]
    assert live_state(member) is not owner_state
    owner_id = int(owner_state.owner_key[2:])
    assert member.post("/api/trip/switch", json={"owner": owner_id}).get_json()["ok"]
    assert live_state(member) is owner_state
    owner.post("/api/invite/remove", json={"id": body["invite"]["id"]})
    assert live_state(member) is not owner_state                 # removed: back on their own trip
    assert member.post("/api/trip/switch", json={"owner": owner_id}).status_code == 403


def test_view_only_invite_opens_the_read_only_page(app):
    owner = login_owner(app)
    token, _ = invite(owner, FAMILY["email"], role="view")
    member = signup(app, FAMILY)
    resp = member.get(f"/join/{token}")
    assert "/share/" in resp.headers["Location"]
    assert live_state(member) is not live_state(owner)


def test_invite_only_works_for_the_invited_account(app):
    owner = login_owner(app)
    token, _ = invite(owner, "someone.else@example.com")
    member = signup(app, FAMILY)
    assert member.get(f"/join/{token}").status_code == 403
    assert member.get("/join/not-a-token").status_code == 404


def test_join_link_asks_a_guest_to_sign_in(app):
    owner = login_owner(app)
    token, _ = invite(owner, FAMILY["email"])
    guest = app.test_client()
    resp = guest.get(f"/join/{token}")
    assert resp.status_code == 302 and "/login" in resp.headers["Location"]


def test_invite_link_still_works_after_a_restart(app):
    owner = login_owner(app)
    token, _ = invite(owner, FAMILY["email"])
    member = signup(app, FAMILY)
    state_store.forget_all()                                     # server restart: only SQLite remains
    assert member.get(f"/join/{token}").headers["Location"].endswith("/itinerary")
