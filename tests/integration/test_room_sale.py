"""
Taking an occupied room off sale (hotel Room Status switch on a room with a guest today).
Bug: the owner couldn't close rooms that had a guest, so for stays starting after today
those rooms were still sold and every traveller got a different room, even when the
owner had "closed everything except one".
"""

import datetime as dt

import pytest

import hotel_service as hs
import state as state_store

pytestmark = pytest.mark.usefixtures("owner_login")
OWNER = {"email": "owner@margallaview.pk", "password": "margalla123"}


def owner(app):
    c = app.test_client()
    c.get("/minimal")
    c.post("/api/auth/login", json=OWNER)
    return c


def standard_rooms():
    return [r for r in state_store.WORLD.hotel_rooms if r["type"] == "standard"]


def prebook(app, start):
    c = app.test_client()
    c.get("/minimal")
    c.post("/api/trip", json={"from_city": "karachi", "to_city": "islamabad", "start_date": start.isoformat(),
                              "end_date": (start + dt.timedelta(days=3)).isoformat()})
    return c.post("/api/itinerary/add", json={"type": "stay", "id": "isb-margalla", "prebook": True}).get_json()


def leave_one_room_for_sale(app):
    o = owner(app)
    keep = next(r["number"] for r in standard_rooms() if r["status"] == "available")
    for r in standard_rooms():
        if r["number"] == keep:
            continue
        if r["status"] in hs.OCCUPIED:
            assert o.post("/api/hotel/rooms/sale", json={"number": r["number"], "on": False}).get_json()["ok"]
        else:
            assert o.post("/api/hotel/rooms/status", json={"number": r["number"], "status": "closed"}).get_json()["ok"]
    return o, keep


@pytest.mark.parametrize("days_ahead", [0, 10])
def test_last_room_left_for_sale_is_the_only_one_booked(app, days_ahead):
    _, keep = leave_one_room_for_sale(app)
    start = dt.date.today() + dt.timedelta(days=days_ahead)
    results = [prebook(app, start)["ok"] for _ in range(3)]
    assert results == [True, False, False]
    assert {b["room"] for b in state_store.WORLD.hotel_bookings if b.get("traveller")} == {keep}


def test_occupied_rooms_are_still_sold_for_later_dates_unless_taken_off_sale(app):
    """A guest today doesn't block a stay next week (they'll have left) - that part is right."""
    occupied = [r["number"] for r in standard_rooms() if r["status"] in hs.OCCUPIED]
    later = dt.date.today() + dt.timedelta(days=10)
    free = hs.free_rooms(state_store.TripState(), "standard", later, later + dt.timedelta(days=3))
    assert set(occupied) <= {r["number"] for r in free}


def test_stop_sale_keeps_the_guest_and_shows_on_the_card(app):
    o = owner(app)
    room = next(r for r in standard_rooms() if r["status"] == "booked")
    body = o.post("/api/hotel/rooms/sale", json={"number": room["number"], "on": False}).get_json()
    assert body["ok"] and "current guest stays" in body["message"]
    assert room["status"] == "booked" and room["stop_sale"] is True
    page = o.get("/hotel?tab=rooms").get_data(as_text=True)
    assert f'data-room-sale="{room["number"]}"' in page and "not for sale" in page


def test_resume_sale(app):
    o = owner(app)
    room = next(r for r in standard_rooms() if r["status"] == "booked")
    o.post("/api/hotel/rooms/sale", json={"number": room["number"], "on": False})
    body = o.post("/api/hotel/rooms/sale", json={"number": room["number"], "on": True}).get_json()
    assert body["ok"] and "stop_sale" not in room


def test_check_out_of_a_room_off_sale_closes_it(app):
    o = owner(app)
    room = next(r for r in standard_rooms() if r["status"] == "booked")
    o.post("/api/hotel/rooms/sale", json={"number": room["number"], "on": False})
    body = o.post("/api/hotel/rooms/status", json={"number": room["number"], "status": "available"}).get_json()
    assert "checked out and closed" in body["message"]
    assert room["status"] == "closed" and "stop_sale" not in room


def test_normal_check_out_still_frees_the_room(app):
    o = owner(app)
    room = next(r for r in standard_rooms() if r["status"] == "booked")
    body = o.post("/api/hotel/rooms/status", json={"number": room["number"], "status": "available"}).get_json()
    assert "checked out and available" in body["message"] and room["status"] == "available"


@pytest.mark.parametrize("payload, expected", [({"number": 999, "on": False}, "Unknown room"),
                                               ({"number": "x", "on": False}, "Unknown room")])
def test_sale_switch_validation(app, payload, expected):
    assert owner(app).post("/api/hotel/rooms/sale", json=payload).get_json()["error"] == expected


def test_sale_switch_is_for_occupied_rooms_only(app):
    free = next(r for r in standard_rooms() if r["status"] == "available")
    body = owner(app).post("/api/hotel/rooms/sale", json={"number": free["number"], "on": False}).get_json()
    assert not body["ok"] and "no guest today" in body["error"]


def test_only_the_hotel_owner_can_use_the_sale_switch(app):
    guest = app.test_client()
    guest.get("/minimal")
    assert guest.post("/api/hotel/rooms/sale", json={"number": 107, "on": False}).status_code == 401
