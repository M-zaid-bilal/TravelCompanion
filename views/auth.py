"""
views/auth.py
Accounts: sign up, sign in (email + password, or Google), sign out, and the
prototype bar's demo switch between the traveller and the two owners.

Passwords are hashed with Werkzeug's scrypt (db.py); nothing stores them in
plain text. Google sign-in uses Authlib (OpenID Connect) and is enabled when
GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET are set (e.g. in .env).
"""

import os
import time

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

import db
import services
from helpers import current_user, fail, ok, payload, sign_in, sign_out

bp = Blueprint("auth", __name__)

ROLE_HOME = {"traveller": "minimal", "restaurant": "restaurant_dashboard.dashboard", "hotel": "hotel_dashboard.dashboard"}
DEMO_ROLES = {"customer": "traveller", "restaurant": "restaurant", "hotel": "hotel"}
MAX_FAILED = 5                   # sign-in attempts per browser before a short pause
LOCK_SECONDS = 60


def safe_next(value):
    """Only allow redirects back into this app (no //evil.example or full URLs)."""
    value = value or ""
    return value if value.startswith("/") and not value.startswith("//") and "\\" not in value else ""


def home_for(user):
    return url_for(ROLE_HOME.get(user["role"], "minimal"))


def google_configured():
    return bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET"))


# ---------------------------------------------------------------------------
# Page
# ---------------------------------------------------------------------------
@bp.route("/login")
def login():
    mode = "signup" if request.args.get("mode") == "signup" else "signin"
    role = request.args.get("role", "")
    return render_template("login.html", view="login", mode=mode, next=safe_next(request.args.get("next")),
                           role=role if role in ("restaurant", "hotel") else "", google_enabled=google_configured(),
                           error=request.args.get("error", ""), demo_accounts=db.DEMO_ACCOUNTS if demo_mode() else ())


def demo_mode():
    return current_app.config.get("DEMO_MODE", True)


# ---------------------------------------------------------------------------
# Email + password
# ---------------------------------------------------------------------------
@bp.post("/api/auth/signup")
def api_signup():
    data = payload()
    name = " ".join((data.get("name") or "").split())
    email = (data.get("email") or "").strip().lower()
    phone = (data.get("phone") or "").strip()
    errors = {}
    if len(name) < 2:
        errors["name"] = "Enter your name (at least 2 characters)."
    if services.validate_contact(email) != "email":
        errors["email"] = "Enter a valid email address."
    if phone and services.validate_contact(phone) != "phone":
        errors["phone"] = "Use a Pakistani mobile number like 0300-1234567."
    problem = services.password_problem(data.get("password"), data.get("confirm", ""))
    if problem:
        errors["password"] = problem
    if not errors and db.find_user_by_email(email):
        errors["email"] = "An account with this email already exists. Sign in instead."
    if errors:
        return fail(next(iter(errors.values())), errors=errors)
    user = db.create_user(email, name, data["password"], phone, "traveller")
    moved = sign_in(user)
    return ok(message=f"Welcome, {user['name']}! Your account is ready."
                      + (" Your trip has been saved to it." if moved else ""),
              next=safe_next(data.get("next")) or home_for(user), user=db.public_user(user))


@bp.post("/api/auth/login")
def api_login():
    data = payload()
    locked_until = session.get("login_locked_until", 0)
    if locked_until > time.time():
        return fail(f"Too many attempts. Try again in {int(locked_until - time.time()) + 1} seconds.", 429)
    user = db.find_user_by_email(data.get("email"))
    if user and not user["password_hash"] and user["google_sub"]:
        return fail("This account signs in with Google. Use “Continue with Google”.")
    if not db.check_password(user, data.get("password")):
        failed = session.get("login_failed", 0) + 1
        session["login_failed"] = failed
        if failed >= MAX_FAILED:
            session["login_failed"] = 0
            session["login_locked_until"] = time.time() + LOCK_SECONDS
        return fail("Email or password is incorrect.", 401)    # same message either way: no account probing
    session.pop("login_failed", None)
    session.pop("demo_return", None)
    moved = sign_in(user)
    message = f"Signed in as {user['name']}."
    if user["role"] == "traveller":
        message += " Your guest trip was saved to your account." if moved else " Your saved trip is loaded."
    return ok(message=message, next=safe_next(data.get("next")) or home_for(user), user=db.public_user(user))


@bp.post("/api/auth/logout")
def api_logout():
    sign_out()
    return ok(message="Signed out. You're browsing as a guest.", next=url_for("minimal"))


# ---------------------------------------------------------------------------
# Google (OpenID Connect via Authlib)
# ---------------------------------------------------------------------------
_oauth = None


def oauth_client():
    global _oauth
    if _oauth is None:
        from authlib.integrations.flask_client import OAuth
        _oauth = OAuth(current_app)
        _oauth.register(
            name="google",
            client_id=os.environ.get("GOOGLE_CLIENT_ID"),
            client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
            server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
            client_kwargs={"scope": "openid email profile"},
        )
    return _oauth.google


def google_identity():
    """Finish the Google round trip and return its verified claims (sub, email, name, ...).
    Kept separate so tests can replace it with a fake Google."""
    token = oauth_client().authorize_access_token()
    return token.get("userinfo") or oauth_client().userinfo()


@bp.route("/auth/google")
def google_start():
    if not google_configured():
        return redirect(url_for("auth.login", error="Google sign-in isn't set up on this server yet. "
                                                    "Use email and password, or ask the admin to add GOOGLE_CLIENT_ID."))
    session["after_login"] = safe_next(request.args.get("next"))
    return oauth_client().authorize_redirect(url_for("auth.google_callback", _external=True))


@bp.route("/auth/google/callback")
def google_callback():
    try:
        claims = google_identity()
    except Exception:                                   # user cancelled, bad state, network error...
        return redirect(url_for("auth.login", error="Google sign-in didn't complete. Please try again."))
    if not claims or not claims.get("sub"):
        return redirect(url_for("auth.login", error="Google didn't return an account. Please try again."))
    if not claims.get("email_verified"):
        return redirect(url_for("auth.login", error="Your Google email isn't verified, so it can't be used to sign in."))
    user = db.find_user_by_google(claims["sub"])
    if user is None:
        user = db.find_user_by_email(claims.get("email"))
        if user is not None:
            db.link_google(user["id"], claims["sub"])   # same verified email: link Google to that account
            user = db.find_user(user["id"])
        else:
            user = db.create_user(claims["email"], claims.get("name") or claims["email"].split("@")[0],
                                  None, "", "traveller", google_sub=claims["sub"])
    session.pop("demo_return", None)
    sign_in(user)
    return redirect(session.pop("after_login", "") or home_for(user))


# ---------------------------------------------------------------------------
# Prototype bar: switch between the traveller and the demo owners (demo mode only)
# ---------------------------------------------------------------------------
@bp.route("/demo/as/<role>")
def demo_as(role):
    if not demo_mode() or role not in DEMO_ROLES:
        return redirect(url_for("auth.login"))
    target = safe_next(request.args.get("next"))
    user = current_user()
    if role == "customer":
        if "demo_return" in session:                    # back to whoever the traveller was before
            back = session.pop("demo_return")
            sign_out()
            if back and db.find_user(back):
                sign_in(db.find_user(back))
            return redirect(target or url_for("minimal"))
        if user and user["role"] == "traveller":
            return redirect(target or url_for("minimal"))
        sign_out()
        sign_in(db.find_user_by_email(db.DEMO_EMAIL["traveller"]))
        return redirect(target or url_for("minimal"))
    owner = db.find_user_by_email(db.DEMO_EMAIL[role])
    if not user or user["role"] == "traveller":
        session["demo_return"] = user["id"] if user else 0      # 0 = was a guest
    keep = session.get("demo_return")
    sign_out()
    if keep is not None:
        session["demo_return"] = keep
    sign_in(owner)
    return redirect(target or home_for(owner))


def return_to_traveller():
    """Owner taps 'Preview as traveller': in demo mode, switch back to the traveller first."""
    if demo_mode() and "demo_return" in session:
        back = session.pop("demo_return")
        sign_out()
        if back and db.find_user(back):
            sign_in(db.find_user(back))
