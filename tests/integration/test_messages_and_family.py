"""
WhatsApp + email messages (notifier.py) for bookings and cancellations, and family members
editing a shared trip (invite "Can edit" -> /join/<token>).
"""

import re

import pytest

import notifier
import state as state_store
from support import DEMO_OWNERS, DEMO_TRAVELLER, live_state

FAMILY = {"name": "Rida Khan", "email": "rida@example.com", "phone": "0301-7654321",
          "password": "family2026", "confirm": "family2026"}


def channels(messages, audience, event=None):
    return sorted(m["channel"] for m in messages if m["audience"] == audience and (event is None or m["event"] == event))


@pytest.fixture
def live_sending(monkeypatch):
    """Sending on, with every channel 'set up' but fake senders: returns the list of what was sent."""
    sent = []
    monkeypatch.setenv("OTC_SEND_MESSAGES", "1")
    for key, value in {"SMTP_HOST": "smtp.test", "TWILIO_ACCOUNT_SID": "AC1", "TWILIO_AUTH_TOKEN": "t",
                       "TWILIO_WHATSAPP_FROM": "+14155238886"}.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(notifier, "_send_email", lambda to, subject, body: sent.append(("email", to, subject)))
    monkeypatch.setattr(notifier, "_send_whatsapp", lambda number, body: sent.append(("whatsapp", number, body)))
    return sent


# ----- notifier ------------------------------------------------------------------
@pytest.mark.parametrize("phone, number", [("0300-1234567", "923001234567"), ("+92 316 2345678", "923162345678"),
                                           ("", None), ("12", None)])
def test_whatsapp_numbers_are_international(phone, number):
    assert notifier.whatsapp_number(phone) == number


BUSINESS = {"name": "Ali's Kitchen", "phone": "0321-1112233", "email": "ali@aliskitchen.pk"}
CUSTOMER = {"name": "Rida", "phone": "0300-1234567", "email": "rida@example.com"}


def test_booking_is_sent_automatically_on_every_channel(live_sending):
    outbox = []
    notifier.booking_event(outbox, "booked", "restaurant", BUSINESS, CUSTOMER, "table for 2")
    notifier.wait_until_sent()
    assert sorted((c, to) for c, to, _ in live_sending) == [
        ("email", "ali@aliskitchen.pk"), ("email", "rida@example.com"),
        ("whatsapp", "923001234567"), ("whatsapp", "923211112233")]
    assert {m["status"] for m in outbox} == {"Sent"}


def test_a_failed_send_is_logged_and_can_be_retried(live_sending, monkeypatch):
    def broken(*args):
        raise OSError("connection refused")
    monkeypatch.setattr(notifier, "_send_email", broken)
    outbox = []
    notifier.send(outbox, "email", "rida@example.com", "Hi", "Body")
    notifier.wait_until_sent()
    assert outbox[0]["status"] == "Failed" and "connection refused" in outbox[0]["error"]
    monkeypatch.setattr(notifier, "_send_email", lambda *a: None)
    notifier.retry(outbox, outbox[0]["id"])
    notifier.wait_until_sent()
    assert outbox[0]["status"] == "Sent" and outbox[0]["error"] == ""


def test_channels_without_keys_are_marked_not_set_up(monkeypatch):
    monkeypatch.setenv("OTC_SEND_MESSAGES", "1")
    for key in ("SMTP_HOST", "TWILIO_ACCOUNT_SID", "WHATSAPP_TOKEN"):
        monkeypatch.delenv(key, raising=False)
    outbox = []
    notifier.booking_event(outbox, "booked", "hotel", BUSINESS, CUSTOMER, "Rm 101")
    assert {m["status"] for m in outbox} == {"Not set up"}


def test_tests_never_send_for_real():
    outbox = []
    notifier.send(outbox, "email", "rida@example.com", "Hi", "Body")
    assert outbox[0]["status"] == "Not sent"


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
    assert body["ok"] and "messages" not in body                               # nobody is asked anything
    assert channels(empty_state.outbox, "customer") == ["email", "whatsapp"]   # mobile + account email
    assert channels(empty_state.outbox, "restaurant") == ["email", "whatsapp"]
    # and in the app: the owner's bell and the traveller's updates
    assert "New booking from Rida" in empty_state.owner_inbox["restaurant"][0]["text"]
    assert "Booking request sent to Ali's Kitchen" in empty_state.traveller_updates[0]["text"]


@pytest.mark.signed_in        # a signed-in traveller has a mobile and email on file; a guest has neither
def test_hotel_cancellation_messages_both_sides(api, cancel_requested_booking, empty_state):
    _, booking = cancel_requested_booking
    assert channels(empty_state.outbox, "hotel", "cancel_requested") == ["email", "whatsapp"]
    assert "asked to cancel" in empty_state.owner_inbox["hotel"][0]["text"]
    api.post("/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="custom", fee=5000)
    assert channels(empty_state.outbox, "customer", "cancelled") == ["email", "whatsapp"]
    assert channels(empty_state.outbox, "hotel", "cancelled") == ["email", "whatsapp"]
    customer = next(m for m in empty_state.outbox if m["audience"] == "customer" and m["event"] == "cancelled")
    assert "PKR 5,000" in customer["body"]


def test_table_cancellation_kept_messages_both_sides(api, table_booking, empty_state):
    block, event, booking = table_booking
    api.post("/api/restaurant/bookings/status", id=booking["id"], status="Confirmed")
    api.post("/api/itinerary/event/remove", block_id=block["id"], event_id=event["id"])
    assert booking["status"] == "Cancel requested"
    api.post("/api/restaurant/bookings/cancellation", id=booking["id"], approve=False)
    assert channels(empty_state.outbox, "customer", "cancel_refused") == ["whatsapp"]   # guest: mobile only
    assert channels(empty_state.outbox, "restaurant", "cancel_refused") == ["email", "whatsapp"]


def test_message_log_shows_status_and_retry(api, table_booking):
    html = api.page("/outbox")
    assert "New booking from Test Guest" in html and "Not sent" in html and "data-message-retry" in html


def test_retrying_a_message(api, table_booking, empty_state, live_sending):
    message = empty_state.outbox[0]
    code, body = api.post("/api/outbox/retry", id=message["id"])
    notifier.wait_until_sent()
    assert body["ok"] and message["status"] == "Sent"


# ----- the bell --------------------------------------------------------------------
def bell(html):
    """(number on the bell, has a dot) for the page's one bell."""
    m = re.search(r'data-bell-role="(\w+)"[^>]*>\s*🔔(<b class="bell-badge">(\d+)</b>)?(<b class="bell-dot")?', html)
    assert m, "no bell on the page"
    return int(m.group(3) or 0), bool(m.group(4))


@pytest.mark.parametrize("page", ["/minimal", "/mega", "/results", "/itinerary", "/guide", "/outbox",
                                  "/restaurant", "/restaurant/menu", "/hotel"])
def test_every_screen_has_one_header_bell(api, page):
    html = api.page(page)
    assert html.count("data-bell-role=") == 1 and 'class="icon-btn bell"' in html


def test_restaurant_bell_counts_bookings_to_answer_with_actions_in_the_popup(api, table_booking, state):
    html = api.page("/restaurant")
    waiting = sum(1 for b in state.current_bookings if b["status"] == "Pending")
    assert bell(html) == (waiting, False)
    popup = html[html.index('id="modal-notifications"'):]
    popup = popup[:popup.index("</section>")]
    assert "Waiting for your answer" in popup and "New booking from Test Guest" in popup
    assert 'data-booking-status="Confirmed"' in popup                       # answer right in the popup
    api.post("/api/restaurant/bookings/confirm-all")
    html = api.page("/restaurant")
    assert bell(html) == (0, True)                                           # nothing waiting, unread news
    api.post("/api/notifications/read", role="restaurant")
    assert bell(api.page("/restaurant")) == (0, False)


def test_traveller_bell_counts_unread_and_popup_lists_them(api, table_booking):
    html = api.page("/minimal")
    assert bell(html) == (1, False) and "Booking request sent to" in html
    assert "Waiting for your answer" not in html
    api.post("/api/notifications/read", role="traveller")
    assert bell(api.page("/minimal")) == (0, False)


def test_owner_popup_off_their_dashboard_links_to_it(app):
    c = app.test_client()
    c.get("/minimal")
    assert c.post("/api/auth/login", json=DEMO_OWNERS["hotel"]).get_json()["ok"]
    html = c.get("/guide").get_data(as_text=True)
    assert 'data-bell-role="hotel"' in html and 'href="/hotel"' in html and "Answer</a>" in html


def test_bell_for_an_owner_needs_that_owner(api, owner_login):
    code, body = api.post("/api/notifications/read", role="hotel")
    assert code == 403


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
    outbox = live_state(owner).outbox
    assert outbox[0]["channel"] == "email" and outbox[0]["to"] == "rida@example.com" and token in outbox[0]["body"]
    assert "share this link yourself" in body["message"]          # tests never send, so the app says so
    invite(owner, "0301-7654321")
    assert outbox[0]["channel"] == "whatsapp" and outbox[0]["to"] == "923017654321"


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


# ----- the hotel's one bell (booking alerts + notifications) ---------------------------
def test_hotel_has_one_bell_with_alerts_and_notifications(api, pending_hotel_booking):
    html = api.page("/hotel")
    assert html.count('data-bell-role=') == 1
    assert 'data-bell-role="hotel"' in html and 'data-open="hotel-alerts"' in html
    alerts = html[html.index('id="modal-hotel-alerts"'):]
    alerts = alerts[:alerts.index("</section>")]
    assert "Booking alerts" in alerts and "New booking from" in alerts        # both in the one popup


def test_hotel_bell_shows_a_dot_for_unread_notifications_without_alerts(api, state):
    for b in list(state.hotel_bookings):
        if b["status"] == "Pending":
            api.post("/api/hotel/bookings/decide", id=b["id"], accept=True)
    state.notify_owner("hotel", "Something happened")
    html = api.page("/hotel")
    assert 'class="bell-badge"' not in html and 'class="bell-dot"' in html
    api.post("/api/notifications/read", role="hotel")
    assert 'class="bell-dot"' not in api.page("/hotel")
