"""
Accounts and access (views/auth.py, db.py, helpers.py): sign up, sign in, hashed
passwords, owner-only dashboards, trips saved to the account, the shared world
across browsers, the demo switch, and Google sign-in (with a fake Google).
"""

import pytest

import db
import state as state_store
from support import DEMO_OWNERS, DEMO_TRAVELLER, live_state

NEW = {"name": "Zara Ahmed", "email": "zara@example.com", "phone": "0301-2345678",
       "password": "safari2026", "confirm": "safari2026"}


def browser(app):
    c = app.test_client()
    c.get("/minimal")
    return c


def post(client, url, **data):
    resp = client.post(url, json=data)
    return resp.status_code, resp.get_json() or {}


def uid_of(client):
    with client.session_transaction() as sess:
        return sess.get("uid")


# ----- Sign up -----------------------------------------------------------------
def test_sign_up_creates_a_hashed_account_and_signs_in(app):
    c = browser(app)
    code, body = post(c, "/api/auth/signup", **NEW)
    assert code == 200 and body["ok"] and body["next"] == "/minimal"
    user = db.find_user_by_email("zara@example.com")
    assert user["role"] == "traveller" and user["name"] == "Zara Ahmed"
    assert user["password_hash"] and "safari2026" not in user["password_hash"]     # never plain text
    assert db.check_password(user, "safari2026") and not db.check_password(user, "safari2027")
    assert uid_of(c) == user["id"] and live_state(c).guest is False
    assert "password_hash" not in body["user"]


@pytest.mark.parametrize("change, field", [
    ({"name": "Z"}, "name"),
    ({"email": "not-an-email"}, "email"),
    ({"phone": "12345"}, "phone"),
    ({"password": "short1", "confirm": "short1"}, "password"),
    ({"password": "lettersonly", "confirm": "lettersonly"}, "password"),
    ({"password": "12345678", "confirm": "12345678"}, "password"),
    ({"confirm": "safari2027"}, "password"),
    ({"email": "AYESHA.KHAN@example.com"}, "email"),           # already exists (case-insensitive)
])
def test_invalid_sign_up_is_rejected(app, change, field):
    c = browser(app)
    code, body = post(c, "/api/auth/signup", **{**NEW, **change})
    assert code == 400 and field in body["errors"]
    assert uid_of(c) is None


def test_sign_up_without_a_phone_is_fine(app):
    code, body = post(browser(app), "/api/auth/signup", **{**NEW, "phone": ""})
    assert body["ok"]


# ----- Sign in / out ---------------------------------------------------------------
def test_sign_in_with_the_demo_traveller(app):
    c = browser(app)
    code, body = post(c, "/api/auth/login", **DEMO_TRAVELLER)
    assert body["ok"] and "Signed in as Ayesha Khan" in body["message"]
    assert live_state(c).profile["email"] == "ayesha.khan@example.com"


@pytest.mark.parametrize("email, password", [
    ("ayesha.khan@example.com", "wrong-pass1"),
    ("nobody@example.com", "travel123"),
    ("ayesha.khan@example.com", ""),
    ("", ""),
])
def test_wrong_credentials_give_one_generic_message(app, email, password):
    code, body = post(browser(app), "/api/auth/login", email=email, password=password)
    assert code == 401 and body["error"] == "Email or password is incorrect."


def test_email_is_case_insensitive(app):
    code, body = post(browser(app), "/api/auth/login", email="Ayesha.Khan@Example.com", password="travel123")
    assert body["ok"]


def test_five_wrong_attempts_pause_sign_in(app):
    c = browser(app)
    for _ in range(5):
        post(c, "/api/auth/login", email="ayesha.khan@example.com", password="nope-nope1")
    code, body = post(c, "/api/auth/login", **DEMO_TRAVELLER)        # even the right password waits
    assert code == 429 and "Too many attempts" in body["error"]


def test_sign_out_returns_to_a_guest(app):
    c = browser(app)
    post(c, "/api/auth/login", **DEMO_TRAVELLER)
    code, body = post(c, "/api/auth/logout")
    assert body["ok"] and uid_of(c) is None and live_state(c).guest is True


@pytest.mark.parametrize("target, expected", [
    ("/itinerary", "/itinerary"),
    ("https://evil.example/steal", "/minimal"),
    ("//evil.example", "/minimal"),
    ("/\\evil.example", "/minimal"),
])
def test_next_only_redirects_inside_the_app(app, target, expected):
    code, body = post(browser(app), "/api/auth/login", **DEMO_TRAVELLER, next=target)
    assert body["next"] == expected


def test_login_and_signup_pages_render(api):
    assert 'data-form="login"' in api.page("/login")
    assert 'data-form="signup"' in api.page("/login?mode=signup")
    assert "The hotel dashboard is for Margalla View Hotel" in api.page("/login?role=hotel&next=/hotel")


def test_demo_accounts_are_listed_only_in_demo_mode(app, api):
    assert "ali@aliskitchen.pk" in api.page("/login")
    app.config["DEMO_MODE"] = False
    assert "ali@aliskitchen.pk" not in api.page("/login")


# ----- Password change against the hash ----------------------------------------------
@pytest.mark.signed_in
def test_password_change_checks_and_replaces_the_hash(api):
    code, body = api.post("/api/password", current="travel123", new="newpass99", confirm="newpass99")
    assert body["ok"]
    api.post("/api/auth/logout")
    assert api.post("/api/auth/login", **DEMO_TRAVELLER)[0] == 401
    assert api.post("/api/auth/login", email=DEMO_TRAVELLER["email"], password="newpass99")[1]["ok"]


@pytest.mark.signed_in
def test_profile_is_saved_to_the_account(api):
    api.post("/api/profile", name="Ayesha K. Malik", phone="0333-1112223")
    user = db.find_user_by_email(DEMO_TRAVELLER["email"])
    assert user["name"] == "Ayesha K. Malik" and user["phone"] == "0333-1112223"


def test_guests_cannot_change_profile_or_password(api, state):
    assert api.post("/api/profile", name="Hacker", phone="")[0] == 401
    assert api.post("/api/password", current="x", new="newpass99", confirm="newpass99")[0] == 401


# ----- Owner dashboards ---------------------------------------------------------------
@pytest.mark.usefixtures("owner_login")
@pytest.mark.parametrize("page, role", [("/hotel", "hotel"), ("/hotel?tab=rooms", "hotel"),
                                        ("/restaurant", "restaurant"), ("/restaurant/menu", "restaurant")])
def test_owner_pages_send_guests_to_sign_in(client, page, role):
    resp = client.get(page)
    assert resp.status_code == 302 and "/login" in resp.headers["Location"] and f"role={role}" in resp.headers["Location"]


@pytest.mark.usefixtures("owner_login")
@pytest.mark.parametrize("url, data", [
    ("/api/hotel/rates", {}), ("/api/hotel/bookings/decide", {"id": "hb-1", "accept": True}),
    ("/api/restaurant/hours", {}), ("/api/restaurant/bookings/confirm-all", {}),
])
def test_owner_apis_need_the_owner(app, url, data):
    guest = browser(app)
    assert post(guest, url, **data)[0] == 401
    traveller = browser(app)
    post(traveller, "/api/auth/login", **DEMO_TRAVELLER)
    assert post(traveller, url, **data)[0] == 403


@pytest.mark.usefixtures("owner_login")
def test_each_owner_only_gets_their_own_dashboard(app):
    hotel = browser(app)
    post(hotel, "/api/auth/login", **DEMO_OWNERS["hotel"])
    assert hotel.get("/hotel").status_code == 200
    assert hotel.get("/restaurant").status_code == 302
    code, _ = post(hotel, "/api/reviews/reply", kind="dining", id="khi-alis", review_id="x", text="Thanks a lot!")
    assert code == 403


@pytest.mark.usefixtures("owner_login")
def test_booking_a_table_stays_open_to_travellers(app):
    guest = browser(app)
    code, body = post(guest, "/api/restaurant/book", name="Test Guest", phone="0300-1234567", party=2,
                      date=live_state(guest).start_date, time="14:00")
    assert body["ok"]


@pytest.mark.usefixtures("owner_login")
def test_owner_sign_in_lands_on_their_dashboard(app):
    code, body = post(browser(app), "/api/auth/login", **DEMO_OWNERS["restaurant"])
    assert body["next"] == "/restaurant"


# ----- Shared world: traveller and owner in different browsers ------------------------
@pytest.mark.usefixtures("owner_login")
def test_owner_in_another_browser_answers_the_travellers_booking(app):
    traveller, owner = browser(app), browser(app)
    post(traveller, "/api/auth/signup", **NEW)
    post(traveller, "/api/hotel/view-as-traveller")          # 403 for a traveller: set the trip directly
    post(traveller, "/api/trip", from_city="karachi", to_city="islamabad")
    code, body = post(traveller, "/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    assert body["ok"], body
    booking = state_store.WORLD.hotel_bookings[0]
    assert booking["guest"] == "Zara Ahmed" and booking["traveller"] == f"u:{uid_of(traveller)}"

    post(owner, "/api/auth/login", **DEMO_OWNERS["hotel"])
    assert f'data-hotel-decide="{booking["id"]}"' in owner.get("/hotel").get_data(as_text=True)
    code, body = post(owner, "/api/hotel/bookings/decide", id=booking["id"], accept=True)
    assert body["ok"]

    page = traveller.get("/itinerary").get_data(as_text=True)
    assert "Confirmed by hotel" in page and "confirmed your stay" in page


@pytest.mark.usefixtures("owner_login")
def test_cancellation_fee_reaches_the_travellers_payments(app):
    traveller, owner = browser(app), browser(app)
    post(traveller, "/api/auth/signup", **NEW)
    post(traveller, "/api/trip", from_city="karachi", to_city="islamabad")
    post(traveller, "/api/itinerary/quick-add", id="islamabad")
    post(traveller, "/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)
    booking = state_store.WORLD.hotel_bookings[0]
    post(owner, "/api/auth/login", **DEMO_OWNERS["hotel"])
    post(owner, "/api/hotel/bookings/decide", id=booking["id"], accept=True)
    post(traveller, "/api/itinerary/quick-remove", id="islamabad", confirm=True)
    post(owner, "/api/hotel/bookings/cancellation", id=booking["id"], approve=True, charge="custom", fee=2500)

    trav = live_state(traveller)
    assert trav.payments and trav.payments[0]["amount"] == 2500
    assert live_state(owner).payments == []                   # not the owner's
    code, body = post(traveller, "/api/payments/pay", id=trav.payments[0]["id"], method="card")
    assert body["ok"] and booking["fee_paid"] is True
    assert "Fee PKR 2,500 · paid" in owner.get("/hotel").get_data(as_text=True)


def test_reviews_are_shared_but_only_the_author_can_delete(app):
    a, b = browser(app), browser(app)
    post(a, "/api/auth/signup", **NEW)
    post(b, "/api/auth/login", **DEMO_TRAVELLER)
    code, body = post(a, "/api/reviews", kind="stay", id="isb-serena", stars=5, text="Lovely staff and views", trip_type="Solo")
    review_id = body["review"]["id"]
    assert "Lovely staff and views" in b.get("/reviews/stay/isb-serena").get_data(as_text=True)
    assert post(b, "/api/reviews/remove", id="isb-serena", review_id=review_id)[0] == 400
    assert post(b, "/api/reviews", kind="stay", id="isb-serena", stars=4, text="Also nice for me",
                trip_type="Solo")[1]["ok"]                    # one review per traveller, not per place
    assert post(a, "/api/reviews/remove", id="isb-serena", review_id=review_id)[1]["ok"]


# ----- Trip saved to the account -------------------------------------------------------
def test_guest_trip_moves_into_a_new_account(app):
    c = browser(app)
    post(c, "/api/reset", empty=True)
    post(c, "/api/itinerary/quick-add", id="swat")
    code, body = post(c, "/api/auth/signup", **NEW)
    assert "saved to it" in body["message"]
    assert "swat" in live_state(c).quick_added_ids()
    post(c, "/api/auth/logout")
    assert "swat" not in live_state(c).quick_added_ids()      # signing out shows a fresh guest


def test_account_keeps_its_own_trip_when_it_has_one(app):
    first = browser(app)
    post(first, "/api/auth/login", **DEMO_TRAVELLER)
    post(first, "/api/reset", empty=True)
    post(first, "/api/itinerary/quick-add", id="gilgit")
    second = browser(app)                                     # another device, guest with its own plan
    post(second, "/api/reset", empty=True)
    post(second, "/api/itinerary/quick-add", id="swat")
    code, body = post(second, "/api/auth/login", **DEMO_TRAVELLER)
    assert "saved trip is loaded" in body["message"]
    assert live_state(second).quick_added_ids() == {"gilgit"}


def test_trip_survives_a_server_restart(app):
    c = browser(app)
    post(c, "/api/auth/signup", **NEW)
    post(c, "/api/reset", empty=True)
    post(c, "/api/itinerary/quick-add", id="naran")
    state_store.forget_all()                                  # "restart": nothing left in memory
    state_store.load_world()
    other = browser(app)
    post(other, "/api/auth/login", email=NEW["email"], password=NEW["password"])
    assert "naran" in live_state(other).quick_added_ids()


def test_shared_world_survives_a_server_restart(app):
    owner = browser(app)
    post(owner, "/api/auth/login", **DEMO_OWNERS["hotel"])
    post(owner, "/api/hotel/rooms/status", number=101, status="closed")
    state_store.forget_all()
    state_store.load_world()
    room = next(r for r in state_store.WORLD.hotel_rooms if r["number"] == 101)
    assert room["status"] == "closed"


@pytest.mark.signed_in
def test_share_link_still_works_after_a_restart(api):
    token = api.post("/api/share")[1]["token"]
    state_store.forget_all()
    assert api.client.get("/share/" + token).status_code == 200
    assert api.client.get("/share/not-a-token").status_code == 404


# ----- Demo switch (prototype bar) -------------------------------------------------------
@pytest.mark.usefixtures("owner_login")
def test_demo_switch_goes_to_the_owner_and_back_to_the_guest_trip(app):
    c = browser(app)
    post(c, "/api/reset", empty=True)
    post(c, "/api/itinerary/quick-add", id="swat")
    resp = c.get("/demo/as/hotel?next=/hotel")
    assert resp.headers["Location"] == "/hotel" and c.get("/hotel").status_code == 200
    resp = c.get("/demo/as/customer?next=/itinerary")
    assert resp.headers["Location"] == "/itinerary" and uid_of(c) is None
    assert "swat" in live_state(c).quick_added_ids()           # the same guest trip, untouched


@pytest.mark.usefixtures("owner_login")
def test_demo_switch_keeps_a_signed_in_traveller(app):
    c = browser(app)
    post(c, "/api/auth/signup", **NEW)
    me = uid_of(c)
    c.get("/demo/as/restaurant")
    assert db.find_user(uid_of(c))["role"] == "restaurant"
    c.get("/demo/as/customer")
    assert uid_of(c) == me


def test_preview_as_traveller_switches_back_from_the_owner(app):
    c = browser(app)
    c.get("/demo/as/hotel")
    code, body = post(c, "/api/hotel/view-as-traveller")
    assert body["ok"] and uid_of(c) is None and live_state(c).to_city == "islamabad"


def test_demo_switch_is_off_outside_demo_mode(app):
    app.config["DEMO_MODE"] = False
    c = browser(app)
    resp = c.get("/demo/as/hotel")
    assert "/login" in resp.headers["Location"] and uid_of(c) is None


# ----- Google sign-in (fake Google) ------------------------------------------------------
@pytest.fixture
def fake_google(monkeypatch):
    """Google configured, and the round trip returns whatever claims the test sets."""
    import views.auth as auth
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "test-client")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "test-secret")
    claims = {}
    monkeypatch.setattr(auth, "google_identity", lambda: dict(claims) if claims else None)
    return claims


def test_google_button_says_when_it_is_not_set_up(app, api, monkeypatch):
    monkeypatch.delenv("GOOGLE_CLIENT_ID", raising=False)
    assert "isn't set up on this server" in api.page("/login")
    resp = api.client.get("/auth/google")
    assert "/login" in resp.headers["Location"] and "error=" in resp.headers["Location"]


def test_google_creates_a_traveller_account(app, fake_google):
    fake_google.update(sub="g-123", email="sana@gmail.com", email_verified=True, name="Sana G")
    c = browser(app)
    resp = c.get("/auth/google/callback")
    assert resp.status_code == 302 and resp.headers["Location"] == "/minimal"
    user = db.find_user_by_google("g-123")
    assert user["email"] == "sana@gmail.com" and user["password_hash"] is None and uid_of(c) == user["id"]
    code, body = post(browser(app), "/api/auth/login", email="sana@gmail.com", password="anything1")
    assert "signs in with Google" in body["error"]


def test_google_links_to_an_existing_account_with_the_same_verified_email(app, fake_google):
    fake_google.update(sub="g-ayesha", email="ayesha.khan@example.com", email_verified=True, name="Ayesha")
    c = browser(app)
    c.get("/auth/google/callback")
    ayesha = db.find_user_by_email("ayesha.khan@example.com")
    assert ayesha["google_sub"] == "g-ayesha" and uid_of(c) == ayesha["id"]
    assert db.check_password(ayesha, "travel123")              # the password still works too


def test_google_unverified_email_is_refused(app, fake_google):
    fake_google.update(sub="g-x", email="ayesha.khan@example.com", email_verified=False)
    c = browser(app)
    resp = c.get("/auth/google/callback")
    assert "error=" in resp.headers["Location"] and uid_of(c) is None
    assert db.find_user_by_email("ayesha.khan@example.com")["google_sub"] is None


def test_google_failure_returns_to_sign_in(app, fake_google, monkeypatch):
    import views.auth as auth
    def boom():
        raise RuntimeError("state mismatch")
    monkeypatch.setattr(auth, "google_identity", boom)
    c = browser(app)
    resp = c.get("/auth/google/callback")
    assert "didn" in resp.headers["Location"] and uid_of(c) is None


@pytest.mark.signed_in
def test_google_only_account_can_set_a_password(app, fake_google):
    fake_google.update(sub="g-9", email="new@gmail.com", email_verified=True, name="New Person")
    c = browser(app)
    c.get("/auth/google/callback")
    code, body = post(c, "/api/password", new="mypass123", confirm="mypass123")
    assert body["ok"] and "Password set" in body["message"]
    assert db.check_password(db.find_user_by_email("new@gmail.com"), "mypass123")


def test_google_start_redirects_to_google(app, fake_google, monkeypatch):
    import views.auth as auth
    from flask import redirect

    class FakeClient:
        def authorize_redirect(self, redirect_uri):
            return redirect("https://accounts.google.com/o/oauth2/auth?redirect_uri=" + redirect_uri)
    monkeypatch.setattr(auth, "oauth_client", lambda: FakeClient())
    resp = browser(app).get("/auth/google?next=/itinerary")
    assert resp.headers["Location"].startswith("https://accounts.google.com/")
    assert "/auth/google/callback" in resp.headers["Location"]
