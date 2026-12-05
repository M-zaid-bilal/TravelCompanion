"""
helpers.py
Request helpers shared by app.py (Customer routes) and the restaurant
blueprints in views/. Kept separate so the blueprints do not import app.py
(which would create a circular import).
"""

import functools
import uuid

from flask import g, jsonify, request, session

import db
from state import attach_trip, get_state, member_can_edit, reset_state, state_for_user


def current_user():
    """The signed-in account (dict from db.users) or None for a guest."""
    uid = session.get("uid")
    if not uid:
        return None
    if g.get("user_id") != uid:
        g.user, g.user_id = db.find_user(uid), uid
        if g.user is None:                      # account deleted / database reset
            session.pop("uid", None)
    return g.user


def current_state():
    """The TripState for this browser: the signed-in account's trip, else the guest's."""
    if "sid" not in session:
        session["sid"] = uuid.uuid4().hex
    user = current_user()
    if user:
        family = family_trip_state(user)
        if family is not None:
            return family
        state = state_for_user(user["id"])
        if state is None:                       # account without a saved trip yet
            state, _ = attach_trip(user["id"])
        return state
    return get_state(session["sid"])


def own_state():
    """This account's own trip (never a family member's trip it is editing)."""
    user = current_user()
    if user:
        return state_for_user(user["id"]) or attach_trip(user["id"])[0]
    return current_state()


def family_trip_state(user):
    """The trip of another traveller this account is editing as a family member, or None.
    Access ends as soon as the owner removes the invite or makes it view-only."""
    owner_id = session.get("trip_of")
    if not owner_id:
        return None
    state = state_for_user(owner_id) if owner_id != user["id"] else None
    if state is not None and member_can_edit(state, user["id"]):
        return state
    session.pop("trip_of", None)
    return None


def sign_in(user):
    """
    Start a signed-in session for user. A traveller's account takes over the guest's trip
    when it has none of its own (owners never do). Returns True when the trip was moved.
    """
    if "sid" not in session:
        session["sid"] = uuid.uuid4().hex
    guest = get_state(session["sid"]) if user["role"] == "traveller" else None
    _, moved = attach_trip(user["id"], guest if guest and guest.blocks else None)
    if moved:
        reset_state(session["sid"])             # signing out later shows a fresh guest session
    session["uid"] = user["id"]
    session.permanent = True
    g.pop("user_id", None)
    return moved


def sign_out():
    session.pop("uid", None)
    session.pop("trip_of", None)
    session.pop("demo_return", None)
    g.pop("user_id", None)


def payload():
    return request.get_json(silent=True) or {}


def ok(**extra):
    return jsonify({"ok": True, **extra})


def fail(message, status=400, **extra):
    return jsonify({"ok": False, "error": message, **extra}), status


def needs_network(view):
    """NFR4: when the user is offline only cached/saved data is available."""
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if current_state().offline_mode:
            return fail("You are offline. This needs an internet connection; your saved itinerary is still available.", 503)
        return view(*args, **kwargs)
    return wrapper


def owner_role_required(role):
    """None when the signed-in user may use the role's owner screens, else the reason."""
    from flask import current_app
    if not current_app.config.get("OWNER_LOGIN_REQUIRED", True):
        return None
    user = current_user()
    if user and user["role"] == role:
        return None
    return "signin" if not user else "wrong_role"


def needs_account(view):
    """FR9: guests can browse, but sharing / inviting / syncing needs sign-in."""
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if current_state().guest:
            return fail("Please sign in to use this feature. Guests can browse only.", 401, needs_signin=True)
        return view(*args, **kwargs)
    return wrapper
