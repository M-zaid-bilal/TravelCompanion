"""In-app User Guide (/guide, guide.py): rendered from USER_GUIDE.md, only the sections for each role."""

import re

import pytest

import guide
from app import app as flask_app
from support import DEMO_OWNERS


def titles(html):
    return re.findall(r'<h2 id="\d+-[\w-]+">([^<]+)</h2>', html)      # guide sections only (not modal titles)


def test_every_section_names_its_roles():
    sections = guide.sections(lambda name: name)
    assert [s["number"] for s in sections] == list(range(1, 12))       # the parser found all 11
    assert all(s["roles"] <= set(guide.ROLES) and s["roles"] for s in sections)


def test_traveller_sees_only_traveller_sections(api):
    html = api.page("/guide")
    shown = titles(html)
    assert "Plan a trip" in shown and "Plan together with family" in shown
    assert "Restaurant owners" not in shown and "Hotel owners" not in shown
    assert "<table>" in html and 'href="#5-cancel-a-booking"' in html     # tables + in-guide links render
    assert "README.md" not in html                                        # GitHub-only links are plain text


@pytest.mark.parametrize("role, own", [("restaurant", "Restaurant owners"), ("hotel", "Hotel owners")])
def test_owner_sees_their_chapter_then_messages(app, role, own):
    c = app.test_client()
    c.get("/minimal")
    assert c.post("/api/auth/login", json=DEMO_OWNERS[role]).get_json()["ok"]
    html = c.get("/guide").get_data(as_text=True)
    assert titles(html) == [own, "WhatsApp and email updates"]
    assert 'aria-label="Restaurant"' in html or 'aria-label="Hotel"' in html   # owner's own bottom bar


def test_role_preview_is_demo_only(api):
    assert "Hotel owners" in titles(api.page("/guide?role=hotel"))
    flask_app.config["DEMO_MODE"] = False
    try:
        html = api.page("/guide?role=hotel")
        assert "Hotel owners" not in titles(html) and "Plan a trip" in titles(html)
        assert 'class="guide-roles"' not in html
    finally:
        flask_app.config["DEMO_MODE"] = True


def test_guide_images_are_served(api):
    html = api.page("/guide")
    src = re.search(r'<img [^>]*src="(/guide/img/[\w.-]+)"', html).group(1)
    assert api.client.get(src).status_code == 200
    assert api.client.get("/guide/img/..%2Fapp.py").status_code == 404


def test_help_is_in_every_bottom_bar(api):
    for page in ("/minimal", "/restaurant", "/hotel"):
        assert 'href="/guide' in api.page(page)
