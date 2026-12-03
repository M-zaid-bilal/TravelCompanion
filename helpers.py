"""
helpers.py
Request helpers shared by app.py (Customer routes) and the restaurant
blueprints in views/. Kept separate so the blueprints do not import app.py
(which would create a circular import).
"""

import functools
import uuid

from flask import jsonify, request, session

from state import get_state


def current_state():
    """Return the TripState for this browser session, creating it if needed."""
    if "sid" not in session:
        session["sid"] = uuid.uuid4().hex
    return get_state(session["sid"])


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


def needs_account(view):
    """FR9: guests can browse, but sharing / inviting / syncing needs sign-in."""
    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if current_state().guest:
            return fail("Please sign in to use this feature. Guests can browse only.", 401, needs_signin=True)
        return view(*args, **kwargs)
    return wrapper
