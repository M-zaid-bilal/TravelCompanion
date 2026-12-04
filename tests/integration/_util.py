"""Small helpers shared by the integration tests (dates, HTML slicing)."""

import datetime as dt
import re

TODAY = dt.date.today()
TABLE_TIME = "14:00"          # Ali's Kitchen is open at 2pm every day of the week (mock_data.OPERATING_HOURS)
GUEST = {"name": "Test Guest", "phone": "0300-1234567", "party": 2}


def day(offset=0):
    """ISO date `offset` days from today."""
    return (TODAY + dt.timedelta(days=offset)).isoformat()


def section(html, element_id):
    """The <section id="element_id"> ... </section> part of a page ('' if absent)."""
    m = re.search(r'<section[^>]*id="%s".*?</section>' % re.escape(element_id), html, re.S)
    return m.group(0) if m else ""


def updates_banner(html):
    """The traveller's 'Booking updates' banner (owner answers), or '' when it isn't rendered."""
    return section(html, "travellerUpdates")


def bell_count(html):
    """Number on the hotel owner's bell (0 when the badge is hidden)."""
    m = re.search(r'<b class="bell-badge">(\d+)</b>', html)
    return int(m.group(1)) if m else 0


def next_month_day(month, day_of_month=10):
    """The next date (strictly after today) that falls on the given month/day."""
    year = TODAY.year if (TODAY.month, TODAY.day) < (month, day_of_month) else TODAY.year + 1
    return dt.date(year, month, day_of_month)
