"""
Regression: 10 travellers pre-booking the last free room at the same instant must
produce exactly one booking. Before the write lock in app.py, a short pause between
"check free rooms" and "create booking" let all 10 book Rm 104.
Uses scripts/race_last_room.py against a real threaded server.
"""

import importlib.util
import os
import time

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture
def race():
    spec = importlib.util.spec_from_file_location("race_last_room", os.path.join(ROOT, "scripts", "race_last_room.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def check(result):
    assert result["server_errors"] == 0
    assert result["winners"] == 1, f"{result['winners']} travellers got the last room"
    assert result["bookings"] == 1 and result["rooms"] == [104]
    assert result["refused"] == 9


def test_ten_travellers_one_last_room(race):
    lines = []
    for result in race.run(users=10, rounds=3, log=lines.append):
        check(result)
    refusals = [line for line in lines if "refused" in line and "traveller" in line]
    assert refusals and all("HTTP 400" in line and "no Standard rooms left" in line for line in refusals)


def test_last_room_is_safe_even_when_the_check_is_slow(race, monkeypatch):
    """Widen the gap between 'check free rooms' and 'book' (an unlucky thread switch)."""
    import hotel_service
    real = hotel_service.free_rooms

    def slow(*args, **kwargs):
        rooms = real(*args, **kwargs)
        time.sleep(0.05)
        return rooms
    monkeypatch.setattr(hotel_service, "free_rooms", slow)
    for result in race.run(users=10, rounds=2, log=lambda _line: None):
        check(result)
