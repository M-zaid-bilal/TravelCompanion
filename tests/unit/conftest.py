"""Fixtures for unit tests (pure TripState, no Flask). Helpers live in builders.py."""

import pytest

from .builders import book_table, prebook_margalla


@pytest.fixture
def hotel_trip(empty_trip):
    """Islamabad ticked with +, Margalla View pre-booked (Pending). Returns (trip, block, booking)."""
    empty_trip.quick_add("islamabad")
    block, booking = prebook_margalla(empty_trip)
    return empty_trip, block, booking


@pytest.fixture
def confirmed_hotel_trip(hotel_trip):
    trip, block, booking = hotel_trip
    trip.decide_hotel_booking(booking["id"], True)
    assert booking["status"] == "Confirmed"
    return trip, block, booking


@pytest.fixture
def cancel_requested_hotel_trip(confirmed_hotel_trip):
    trip, block, booking = confirmed_hotel_trip
    result, error = trip.quick_remove("islamabad", confirm=True)
    assert error is None and booking["status"] == "Cancel requested"
    return trip, block, booking


@pytest.fixture
def table_trip(empty_trip):
    """Karachi ticked with +, a table at Ali's Kitchen booked by the traveller. Returns (trip, block, event, booking)."""
    empty_trip.quick_add("karachi")
    block, event, booking = book_table(empty_trip)
    return empty_trip, block, event, booking
