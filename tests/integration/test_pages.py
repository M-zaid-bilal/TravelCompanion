"""Every page renders (check_app: 'Pages load'), plus the redirects and 404s around them."""

import pytest

PAGES = ["/mega", "/minimal", "/results", "/itinerary", "/flows",
         "/restaurant", "/restaurant/menu", "/hotel", "/hotel?tab=rooms", "/hotel?tab=calendar",
         "/results?tab=fares", "/results?tab=stays", "/results?tab=dining", "/results?tab=sights"]


@pytest.mark.parametrize("url", PAGES)
def test_page_loads(api, url):
    assert api.page(url)


@pytest.mark.parametrize("url", ["/results?tab=stays", "/results?tab=dining", "/results?tab=fares"])
def test_results_tabs_load_with_a_destination(api, url):
    api.post("/api/trip", to_city="islamabad")
    assert api.page(url)


def test_root_redirects_to_last_home_view(client):
    client.get("/mega")
    resp = client.get("/")
    assert resp.status_code == 302 and resp.headers["Location"].endswith("/mega")


@pytest.mark.parametrize("owner_page, target", [("/restaurant", "/restaurant"), ("/hotel", "/hotel")])
def test_root_redirects_to_the_owner_dashboard_last_viewed(client, owner_page, target):
    client.get(owner_page)
    resp = client.get("/")
    assert resp.status_code == 302 and resp.headers["Location"].endswith(target)


@pytest.mark.signed_in
def test_share_page_renders_read_only_copy(api):
    code, body = api.post("/api/share")
    html = api.page("/share/" + body["token"])
    assert "Only the trip owner and family members they invited to edit can change it" in html


def test_unknown_share_token_is_404(client):
    assert client.get("/share/not-a-token").status_code == 404


@pytest.mark.parametrize("url", ["/reviews/stay/nope", "/reviews/hotel/isb-serena", "/reviews/dining/isb-serena"])
def test_unknown_review_listing_is_404(client, url):
    assert client.get(url).status_code == 404


def test_flows_page_renders_the_mermaid_diagrams_from_interactions_md(api):
    html = api.page("/flows")
    assert "App overview" in html and "Hotel room states" in html
    for title in ("Home and trip inputs", "Ticking and unticking a destination", "Search results",
                  "Sign-in and access", "Cancelling a booking", "Booking statuses", "Trip budget"):
        assert f"{title}</h2>" in html                           # every diagram has its own card
    assert html.count('<pre class="mermaid">') == 19


def test_results_offline_shows_the_offline_empty_state(api, set_offline):
    api.post("/api/trip", to_city="islamabad")
    set_offline()
    html = api.page("/results?tab=stays")
    assert "Search needs internet" in html
    assert 'id="ttlPicks"' not in html          # no live stay results offline
