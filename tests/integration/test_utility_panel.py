"""Utility panel (INTERACTIONS 2.3-2.7, 5.3-5.4, 6.1): profile, password, invite, calendar, share, guest."""

import pytest


# Sharing, inviting, calendar sync, profile, password and writing reviews need an account.
pytestmark = pytest.mark.signed_in

# ----- Profile ---------------------------------------------------------------
def test_profile_update_is_saved_without_leaking_the_password(api, state):
    code, body = api.post("/api/profile", name="Zara Ahmed", phone="0321-7654321")
    assert body["ok"] and state.profile["name"] == "Zara Ahmed" and state.profile["phone"] == "0321-7654321"
    assert "password" not in body["profile"]


@pytest.mark.parametrize("name, phone", [("Z", "0300-1234567"), ("Zara", "12345"), ("Zara", "family@example.com")])
def test_invalid_profile_is_rejected(api, state, name, phone):
    code, body = api.post("/api/profile", name=name, phone=phone)
    assert code == 400 and state.profile["name"] == "Ayesha Khan"


# ----- Change password -------------------------------------------------------
def demo_account():
    import db
    return db.find_user_by_email("ayesha.khan@example.com")


def test_change_password_succeeds_with_the_demo_password(api):
    import db
    code, body = api.post("/api/password", current="travel123", new="newpass99", confirm="newpass99")
    assert body["ok"]
    assert db.check_password(demo_account(), "newpass99") and not db.check_password(demo_account(), "travel123")


@pytest.mark.parametrize("current, new, confirm", [
    ("wrong", "abc", "abc"),                       # wrong current password
    ("travel123", "short1", "short1"),             # under 8 characters
    ("travel123", "lettersonly", "lettersonly"),   # no number
    ("travel123", "12345678", "12345678"),         # no letter
    ("travel123", "travel123", "travel123"),       # same as current
    ("travel123", "newpass99", "newpass98"),       # confirmation mismatch
])
def test_invalid_password_change_is_rejected(api, current, new, confirm):
    import db
    code, body = api.post("/api/password", current=current, new=new, confirm=confirm)
    assert code == 400 and db.check_password(demo_account(), "travel123")


# ----- Invite ------------------------------------------------------------------
@pytest.mark.parametrize("contact, via", [("family@example.com", "email"), ("0300-7654321", "phone")])
def test_invite_by_email_or_mobile(api, state, contact, via):
    code, body = api.post("/api/invite", contact=contact, role="view")
    assert body["ok"] and body["invite"]["via"] == via
    assert body["invite"]["role"] == "Can view" and body["invite"]["status"] == "Pending"
    assert [i["id"] for i in state.invites] == [i["id"] for i in body["invites"]]
    assert "token" not in body["invite"]          # the join link is only sent to the invited person


def test_invite_with_edit_role(api):
    code, body = api.post("/api/invite", contact="family@example.com", role="edit")
    assert body["invite"]["role"] == "Can edit"


@pytest.mark.parametrize("contact", ["", "not-an-email", "12345", "family@"])
def test_invalid_invite_contact_is_rejected(api, state, contact):
    code, body = api.post("/api/invite", contact=contact)
    assert code == 400 and state.invites == []


def test_duplicate_invite_is_rejected_case_insensitively(api, state):
    api.post("/api/invite", contact="family@example.com")
    code, body = api.post("/api/invite", contact="FAMILY@example.com")
    assert code == 400 and len(state.invites) == 1


def test_remove_invite(api, state):
    code, body = api.post("/api/invite", contact="family@example.com")
    code, body = api.post("/api/invite/remove", id=body["invite"]["id"])
    assert body["invites"] == [] and state.invites == []


# ----- Calendar ------------------------------------------------------------------
def test_calendar_sync_with_consent(api, state):
    code, body = api.post("/api/calendar/sync", consent=True)
    assert body["ok"] and state.calendar_synced is True and body["synced_at"]
    assert len(body["events"]) == state.item_count()          # one event per itinerary block


def test_calendar_sync_without_consent_is_refused(api, state):
    code, body = api.post("/api/calendar/sync")
    assert code == 400 and state.calendar_synced is False


def test_calendar_disconnect(api, state):
    api.post("/api/calendar/sync", consent=True)
    api.post("/api/calendar/disconnect")
    assert state.calendar_synced is False and state.calendar_synced_at == ""


def test_calendar_events_endpoint(api, state):
    code, events = api.get_json("/api/calendar/events")
    assert code == 200 and len(events) == state.item_count()


def test_calendar_ics_download(client, state):
    resp = client.get("/api/calendar.ics")
    text = resp.get_data(as_text=True)
    assert resp.mimetype == "text/calendar" and "attachment" in resp.headers["Content-Disposition"]
    assert text.startswith("BEGIN:VCALENDAR") and text.rstrip().endswith("END:VCALENDAR")
    assert text.count("BEGIN:VEVENT") == state.item_count()


# ----- Share ---------------------------------------------------------------------
def test_share_link_opens_a_read_only_copy(api, state):
    code, body = api.post("/api/share")
    assert body["ok"] and body["url"].endswith("/share/" + body["token"])
    html = api.page("/share/" + body["token"])
    assert "Serena Hotel Islamabad" in html and '"readonly": true' in html


def test_share_token_is_stable_for_a_session(api):
    _, first = api.post("/api/share")
    _, second = api.post("/api/share")
    assert first["token"] == second["token"]


def test_shared_copy_follows_later_changes(api, state):
    _, body = api.post("/api/share")
    api.post("/api/itinerary/notes", block_id="b-lhr", notes="Try the food street")
    assert "Try the food street" in api.page("/share/" + body["token"])


# ----- Guest (signed out) ---------------------------------------------------------
GATED = [
    ("/api/share", {}),
    ("/api/invite", {"contact": "family@example.com"}),
    ("/api/calendar/sync", {"consent": True}),
    ("/api/password", {"current": "travel123", "new": "newpass99", "confirm": "newpass99"}),
    ("/api/reviews", {"kind": "stay", "id": "isb-serena", "stars": 5, "text": "Guest trying to post", "trip_type": "Solo"}),
]


@pytest.mark.parametrize("url, data", GATED, ids=[g[0] for g in GATED])
def test_guests_are_asked_to_sign_in(api, state, url, data):
    api.post("/api/auth/logout")
    code, body = api.post(url, data)
    assert code == 401 and body["needs_signin"] is True


def test_guests_can_still_browse_and_plan(api, current):
    api.post("/api/auth/logout")
    assert current().guest is True
    code, body = api.post("/api/itinerary/quick-add", id="swat")
    assert body["ok"]
    assert api.page("/reviews/stay/isb-serena") and api.page("/itinerary")


def test_sign_in_again_restores_the_features(api, current):
    api.post("/api/auth/logout")
    code, body = api.post("/api/auth/login", email="ayesha.khan@example.com", password="travel123")
    assert body["ok"] and current().guest is False
    code, body = api.post("/api/share")
    assert body["ok"]
