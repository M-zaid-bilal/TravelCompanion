"""
End-to-end flows in a real (headless) Chromium. Opt-in:  pytest -m e2e
They click through what a person does; quick setup steps use the JSON API.
"""

import re

import pytest

pytestmark = pytest.mark.e2e


def tick(s, dest):
    btn = s.page.locator(f'[data-quick-add="{dest}"]')
    btn.click()
    s.page.wait_for_timeout(500)
    return btn


def is_ticked(btn):
    return "added" in (btn.get_attribute("class") or "")


def prebook_and_confirm(s):
    """Islamabad trip, Margalla View pre-booked and accepted by the hotel. Returns the booking id."""
    s.post("/api/trip", from_city="karachi", to_city="islamabad")
    s.go("/results?tab=stays")
    s.page.locator('[data-add="stay"][data-id="isb-margalla"][data-prebook]').click()
    s.page.wait_for_timeout(600)
    html = s.go("/hotel").content()
    booking_id = re.findall(r'data-hotel-decide="(hb-[0-9a-f]{6})" data-accept="1"', html)[0]
    s.page.locator(f'[data-hotel-decide="{booking_id}"][data-accept="1"]').first.click()
    s.after_reload()
    return booking_id


@pytest.mark.parametrize("view", ["/minimal", "/mega"])
def test_plain_untick_asks_and_keep_or_remove(s, view):
    s.go(view)
    card = s.page.locator(".dest-card:not(.extra) [data-quick-add]").first
    dest = card.get_attribute("data-quick-add")
    btn = tick(s, dest)
    assert is_ticked(btn)

    btn.click()
    sheet = s.page.locator("#modal-remove-dest")
    sheet.wait_for(state="visible")
    assert "Nothing else is planned" in sheet.inner_text()
    # the safest choice gets focus (the app moves it there just after the sheet opens)
    s.page.wait_for_function("document.activeElement && document.activeElement.id === 'rdKeep'", timeout=2000)

    s.page.locator("#rdKeep").click()
    assert not sheet.is_visible() and is_ticked(btn)

    btn.click()
    sheet.wait_for(state="visible")
    s.page.locator("[data-remove-dest-confirm]").click()
    s.page.wait_for_timeout(600)
    assert not is_ticked(btn) and not sheet.is_visible()


def test_untick_with_booking_lists_it_and_edit_booking_opens_the_itinerary(s):
    s.go("/mega")
    tick(s, "islamabad")
    prebook_and_confirm(s)
    s.go("/mega")
    s.page.locator('[data-quick-add="islamabad"]').click()
    sheet = s.page.locator("#modal-remove-dest")
    sheet.wait_for(state="visible")
    text = sheet.inner_text()
    assert "Remove Islamabad from your trip?" in text
    assert "Margalla View Hotel: stay in Rm" in text
    for label in ("Remove & request cancellation", "Edit booking instead", "Keep Islamabad"):
        assert label in text

    s.page.locator("[data-remove-dest-edit]").click()
    s.page.wait_for_url(re.compile(r"/itinerary#block-"))
    assert s.page.locator(".edit-banner").count() == 1
    assert is_ticked(s.go("/mega").locator('[data-quick-add="islamabad"]'))


def test_trash_icon_requests_cancellation_and_hotel_charges_a_custom_fee_that_gets_paid(s):
    s.go("/mega")
    tick(s, "islamabad")
    booking_id = prebook_and_confirm(s)
    s.go("/itinerary")                                       # back to the traveller first
    s.post("/api/ui", key="edit_mode", value=True)
    page = s.go("/itinerary")
    page.locator("[data-block-remove]").first.click()
    sheet = page.locator("#modal-remove-dest")
    sheet.wait_for(state="visible")
    assert not page.locator("[data-remove-dest-edit]").is_visible()
    page.locator("[data-remove-dest-confirm]").click()
    s.after_reload()
    assert "Cancellation request sent to Margalla View Hotel" in s.phone_text()
    assert "Cancellation requested" in s.phone_text()

    # hotel owner: Approve cancellation… with a custom fee
    page = s.go("/hotel")
    page.locator(f'[data-hotel-cancel-open="{booking_id}"]').first.click()
    page.locator("#modal-hotel-cancel").wait_for(state="visible")
    page.locator('#modal-hotel-cancel input[value="custom"]').check()
    fee = page.locator('#modal-hotel-cancel input[name="fee"]')
    assert fee.is_visible()
    fee.fill("2500")
    assert fee.evaluate("e => e.checkValidity()")
    page.locator('#modal-hotel-cancel button[type="submit"]').click()
    s.after_reload()
    assert "Fee PKR 2,500 sent to the guest" in s.phone_text()

    # traveller pays (mock)
    page = s.go("/itinerary")
    assert "cancellation fee of PKR 2,500" in s.phone_text()
    page.locator("[data-pay]").first.click()
    page.locator("#modal-pay").wait_for(state="visible")
    page.locator('#modal-pay button[type="submit"]').click()
    s.after_reload()
    assert "receipt RC-" in s.phone_text() and "non-refundable" in s.phone_text()
    assert page.locator("[data-pay]").count() == 0

    page = s.go("/hotel")
    page.locator('[data-open="hotel-alerts"]').first.click()
    assert "Fee PKR 2,500 · paid" in page.locator("#modal-hotel-alerts").inner_text()


def test_fee_above_the_stay_is_refused_in_the_sheet(s):
    s.go("/mega")
    tick(s, "islamabad")
    booking_id = prebook_and_confirm(s)
    s.go("/mega")                                            # back to the traveller first
    s.post("/api/itinerary/quick-remove", id="islamabad", confirm=True)
    page = s.go("/hotel")
    page.locator(f'[data-hotel-cancel-open="{booking_id}"]').first.click()
    page.locator('#modal-hotel-cancel input[value="custom"]').check()
    fee = page.locator('#modal-hotel-cancel input[name="fee"]')
    fee.fill("99999999")
    page.locator('#modal-hotel-cancel button[type="submit"]').click()
    page.wait_for_timeout(400)
    message = page.locator("#modal-hotel-cancel .form-error").inner_text() or fee.evaluate("e => e.validationMessage")
    assert message
    assert page.locator("#modal-hotel-cancel").is_visible()            # nothing submitted


def test_removing_a_booked_table_asks_the_restaurant(s):
    s.post("/api/trip", from_city="lahore", to_city="karachi")
    s.go("/mega")
    tick(s, "karachi")
    start = re.search(r'name="start_date"[^>]*value="([0-9-]+)"', s.page.content()).group(1)
    assert s.post("/api/restaurant/book", name="Test Guest", phone="0300-1234567", party=2,
                  date=start, time="14:00")["ok"]
    s.post("/api/ui", key="edit_mode", value=True)
    page = s.go("/itinerary")
    page.locator("li.ev", has_text="Table for 2 at Ali").locator("[data-event-remove]").click()
    s.after_reload()
    assert "Cancellation request sent to the restaurant" in s.phone_text()

    page = s.go("/restaurant")
    page.locator('#bookings [data-booking-cancel][data-approve="1"]').click()
    s.after_reload()
    assert "Table for 2 at Ali" not in s.go("/itinerary").locator("#phone").inner_text()


def test_walk_in_pays_at_the_desk_and_check_out_reports_it(s):
    page = s.go("/hotel?tab=rooms")
    room = page.locator(".room-card.st-available [data-room-open]").first
    number = room.get_attribute("data-room-open")
    room.click()
    page.locator('#roomActions [data-room-set="booked"]').click()
    s.after_reload()
    page.locator(f'[data-room-open="{number}"]').click()
    assert "Not paid yet" in page.locator("#modal-hotel-room").inner_text()
    page.locator("[data-room-paid]").click()
    s.after_reload()
    page.locator(f'[data-room-open="{number}"]').click()
    page.locator("#roomActions [data-checkout]").click()
    s.after_reload()
    assert "Paid at the desk" in s.phone_text()


def test_saving_another_stay_asks_before_replacing_a_live_booking(s):
    s.go("/mega")
    tick(s, "islamabad")
    booking_id = prebook_and_confirm(s)
    page = s.go("/results?tab=stays")
    save = page.locator('[data-add="stay"][data-id="isb-serena"]:not([data-prebook])')

    save.click()
    sheet = page.locator("#modal-replace-stay")
    sheet.wait_for(state="visible")
    text = sheet.inner_text()
    assert "Replace your Margalla View Hotel booking?" in text
    assert "Margalla View Hotel: stay in Rm" in text and "(confirmed)" in text
    assert "Replace & request cancellation" in text and "Keep Margalla View Hotel" in text
    page.wait_for_function("document.activeElement && document.activeElement.id === 'rsKeep'", timeout=2000)

    page.locator("#rsKeep").click()                                     # Keep: nothing changes
    assert not sheet.is_visible() and not save.is_disabled()
    assert s.post("/api/itinerary/add", type="stay", id="isb-margalla", prebook=True)["ok"] is False  # bug 6

    save.click()
    sheet.wait_for(state="visible")
    page.locator("[data-replace-stay-confirm]").click()
    page.wait_for_timeout(600)
    assert not sheet.is_visible() and save.is_disabled()
    assert "Cancellation request sent to Margalla View Hotel" in s.phone_text()

    itinerary = s.go("/itinerary").locator("#phone").inner_text()
    assert "Serena Hotel Islamabad" in itinerary
    assert "Replaced · Margalla View Hotel" in itinerary and "Cancellation requested" in itinerary
    assert f'data-hotel-cancel-open="{booking_id}"' in s.go("/hotel").content()


def test_owner_pages_ask_a_guest_to_sign_in_and_the_owner_gets_in(s):
    page = s.page
    page.goto(s.base + "/hotel")                            # straight there, no demo switch
    page.wait_for_url(re.compile(r"/login\?"))
    assert "The hotel dashboard is for Margalla View Hotel" in s.phone_text()
    page.fill('[data-form="login"] input[name="email"]', "owner@margallaview.pk")
    page.fill('[data-form="login"] input[name="password"]', "wrong-pass1")
    page.click('[data-form="login"] button[type="submit"]')
    page.wait_for_timeout(400)
    assert "Email or password is incorrect" in page.locator('[data-form="login"] .form-error').inner_text()
    page.fill('[data-form="login"] input[name="password"]', "margalla123")
    page.click('[data-form="login"] button[type="submit"]')
    page.wait_for_url(re.compile(r"/hotel$"))
    s.after_reload()
    assert "Hotel Owner Dashboard" in s.phone_text() and "Signed in as Sana Mir" in s.phone_text()


def test_sign_up_saves_the_trip_and_sign_out_returns_to_guest(s):
    page = s.go("/mega")
    tick(s, "swat")
    page.locator('.util-btn[data-open="profile"]').click()
    page.locator("#modal-profile a", has_text="Create an account").click()
    page.wait_for_url(re.compile(r"/login\?mode=signup"))
    form = '[data-form="signup"]'
    page.fill(f"{form} input[name=name]", "Zara Ahmed")
    page.fill(f"{form} input[name=email]", "zara@example.com")
    page.fill(f"{form} input[name=password]", "safari2026")
    page.fill(f"{form} input[name=confirm]", "safari2026")
    page.click(f"{form} button[type=submit]")
    page.wait_for_url(re.compile(r"/mega$"))
    s.after_reload()
    assert "Welcome, Zara Ahmed" in s.phone_text() and "saved to it" in s.phone_text()
    assert "Zara Ahmed" in page.locator("#protoAccount").inner_text()
    assert is_ticked(page.locator('[data-quick-add="swat"]'))

    page.locator("#protoAccount [data-logout]").click()
    page.wait_for_url(re.compile(r"/minimal$"))
    s.after_reload()
    assert "Guest (not signed in)" in page.locator("#protoAccount").inner_text()
    assert not is_ticked(s.go("/mega").locator('[data-quick-add="swat"]'))
