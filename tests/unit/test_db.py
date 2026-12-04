"""db.py: accounts, password hashing, saved trips and the shared world (SQLite)."""

import sqlite3

import pytest

import db
import state as state_store


def test_demo_accounts_exist_with_hashed_passwords():
    for account in db.DEMO_ACCOUNTS:
        user = db.find_user_by_email(account["email"])
        assert user["role"] == account["role"]
        assert user["password_hash"] != account["password"]
        assert db.check_password(user, account["password"])


def test_create_user_hashes_and_finds_by_email_case_insensitively():
    user = db.create_user("Zara@Example.com", "Zara", "safari2026", "0301-2345678")
    assert db.find_user_by_email("zara@example.com")["id"] == user["id"]
    assert db.check_password(user, "safari2026") and not db.check_password(user, "Safari2026")


def test_same_email_twice_is_refused_by_the_database():
    with pytest.raises(sqlite3.IntegrityError):
        db.create_user("ayesha.khan@example.com", "Copy", "whatever1")


def test_unknown_role_is_refused():
    with pytest.raises(ValueError):
        db.create_user("x@example.com", "X", "whatever1", role="admin")


def test_check_password_is_false_for_missing_user_or_google_only_account():
    google = db.create_user("g@gmail.com", "G", None, google_sub="g-1")
    assert not db.check_password(None, "anything1")
    assert not db.check_password(google, "")
    assert not db.check_password(google, "anything1")


def test_two_hashes_of_the_same_password_differ():
    a = db.create_user("a@example.com", "A", "samepass1")
    b = db.create_user("b@example.com", "B", "samepass1")
    assert a["password_hash"] != b["password_hash"]            # salted


def test_set_password_and_update_profile_and_link_google():
    user = db.find_user_by_email("ayesha.khan@example.com")
    db.set_password(user["id"], "newpass99")
    db.update_profile(user["id"], "Ayesha M", "0333-0000000")
    db.link_google(user["id"], "g-77")
    user = db.find_user(user["id"])
    assert db.check_password(user, "newpass99") and user["name"] == "Ayesha M"
    assert db.find_user_by_google("g-77")["id"] == user["id"]


def test_public_user_hides_secrets():
    shown = db.public_user(db.find_user_by_email("ayesha.khan@example.com"))
    assert "password_hash" not in shown and "google_sub" not in shown and shown["name"] == "Ayesha Khan"


def test_trip_round_trip_keeps_sets_and_tuples():
    trip = state_store.TripState()
    trip.helpful_votes = {"rv-1", "rv-2"}
    trip.rec_history = [("swat", "add")]
    user = db.find_user_by_email("ayesha.khan@example.com")
    db.save_trip(user["id"], state_store.trip_to_dict(trip))
    back = state_store.trip_from_dict(db.load_trip(user["id"]))
    assert back.helpful_votes == {"rv-1", "rv-2"} and back.rec_history == [("swat", "add")]
    assert back.saved_itinerary == trip.saved_itinerary


def test_world_round_trip():
    state_store.WORLD.hotel_rooms[0]["status"] = "closed"
    state_store.save_world()
    state_store.WORLD = state_store.World()
    state_store.load_world()
    assert state_store.WORLD.hotel_rooms[0]["status"] == "closed"


def test_trip_state_reads_and_writes_the_shared_world():
    a, b = state_store.TripState(), state_store.TripState()
    a.daily_rates["2030-01-01"] = {"standard": 9000}
    assert b.daily_rates["2030-01-01"] == {"standard": 9000}
    assert "hotel_bookings" not in state_store.trip_to_dict(a)  # not saved with each traveller


def test_wipe_db_keeps_only_the_demo_accounts():
    db.create_user("temp@example.com", "Temp", "whatever1")
    db.wipe_db()
    assert db.find_user_by_email("temp@example.com") is None
    assert db.find_user_by_email("ayesha.khan@example.com") is not None
