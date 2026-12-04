"""Reviews for stays and restaurants (INTERACTIONS 13.x, 7.8, 9.14)."""

import re

import pytest

import reviews

REVIEW = {"kind": "stay", "id": "isb-margalla", "stars": 1, "trip_type": "Family",
          "text": "Room was not ready at check-in <script>x</script>"}


# Sharing, inviting, calendar sync, profile, password and writing reviews need an account.
pytestmark = pytest.mark.signed_in

@pytest.fixture
def my_review(api, state):
    """This traveller's review of Margalla View Hotel; returns its id."""
    code, body = api.post("/api/reviews", REVIEW)
    assert body["ok"], body
    return body["review"]["id"]


def test_stay_reviews_sheet_loads_with_stay_aspects(api):
    assert "Cleanliness" in api.page("/reviews/stay/isb-serena")


def test_restaurant_reviews_sheet_loads_with_dining_aspects(api):
    assert "Ambience" in api.page("/reviews/dining/khi-alis")


def test_filter_reviews_by_trip_type(api):
    html = api.page("/reviews/dining/khi-alis?trip=Family")
    assert "Mehwish D." in html and "Daniyal Q." not in html


def test_filter_reviews_by_stars(api):
    html = api.page("/reviews/stay/isb-margalla?stars=3")
    assert "Rabia J." in html and "Hira T." not in html


@pytest.mark.parametrize("sort", ["recent", "highest", "lowest", "helpful", "bogus"])
def test_review_sorts_render(api, sort):
    assert api.page(f"/reviews/stay/isb-margalla?sort={sort}")


@pytest.mark.parametrize("change, fragment", [
    ({"stars": 0}, "1 to 5 stars"),
    ({"stars": 6}, "1 to 5 stars"),
    ({"text": "ok"}, "at least 10"),
    ({"text": "x" * 501}, "up to 500"),
    ({"trip_type": "Aliens"}, "who you travelled with"),
    ({"id": "nope"}, "Unknown place"),
])
def test_invalid_review_is_rejected(api, state, change, fragment):
    code, body = api.post("/api/reviews", {**REVIEW, **change})
    assert code == 400 and fragment in body["error"]
    assert not any(state.user_reviews.values())


def test_write_a_stay_review_updates_the_count(api, state):
    before = reviews.summary(state, "stay", "isb-margalla")["count"]
    code, body = api.post("/api/reviews", REVIEW)
    assert body["ok"] and body["count"] == before + 1
    assert body["review"]["user"] == "Ayesha K." and body["review"]["stars"] == 1


def test_new_review_is_listed_and_html_escaped(api, my_review):
    html = api.page("/reviews/stay/isb-margalla")
    assert "Room was not ready" in html and "<script>x" not in html and "&lt;script&gt;x" in html
    assert f'data-rv-remove="{my_review}"' in html


def test_only_one_review_per_place(api, my_review):
    code, body = api.post("/api/reviews", {**REVIEW, "stars": 4, "text": "Second review attempt"})
    assert code == 400 and "already reviewed" in body["error"]


def test_hotel_owner_sees_the_new_review(api, my_review):
    assert "Room was not ready" in api.page("/hotel")


def test_hotel_owner_replies_and_travellers_see_it(api, my_review):
    code, body = api.post("/api/reviews/reply", kind="stay", id="isb-margalla", review_id=my_review,
                          text="Sorry! We have retrained the front desk.")
    assert body["ok"], body
    assert "retrained the front desk" in api.page("/reviews/stay/isb-margalla")


def test_empty_reply_removes_it(api, state, my_review):
    api.post("/api/reviews/reply", kind="stay", id="isb-margalla", review_id=my_review, text="Thanks for staying")
    code, body = api.post("/api/reviews/reply", kind="stay", id="isb-margalla", review_id=my_review, text="  ")
    assert body["message"] == "Reply removed" and my_review not in state.review_replies


@pytest.mark.parametrize("data", [
    {"kind": "stay", "id": "isb-serena", "review_id": "rv-isb-serena-0", "text": "Not my hotel"},   # another hotel
    {"kind": "stay", "id": "isb-margalla", "review_id": "rv-nope", "text": "Who is this?"},
    {"kind": "stay", "id": "isb-margalla", "review_id": "rv-mv-1", "text": "x"},                     # too short
    {"kind": "stay", "id": "isb-margalla", "review_id": "rv-mv-1", "text": "x" * 401},
])
def test_invalid_owner_reply_is_rejected(api, data):
    assert api.post("/api/reviews/reply", data)[0] == 400


def test_restaurant_owner_replies_to_a_dining_review(api, state):
    code, body = api.post("/api/reviews/reply", kind="dining", id="khi-alis", review_id="rv-ak-1", text="Thank you!")
    assert body["ok"] and state.review_replies["rv-ak-1"]["text"] == "Thank you!"


def test_mark_a_review_helpful_toggles(api, state):
    code, body = api.post("/api/reviews/helpful", kind="dining", id="khi-alis", review_id="rv-ak-1")
    assert body["ok"] and body["voted"] is True and "rv-ak-1" in state.helpful_votes
    code, body = api.post("/api/reviews/helpful", kind="dining", id="khi-alis", review_id="rv-ak-1")
    assert body["voted"] is False and "rv-ak-1" not in state.helpful_votes


def test_cannot_vote_on_your_own_review(api, my_review):
    code, body = api.post("/api/reviews/helpful", kind="stay", id="isb-margalla", review_id=my_review)
    assert code == 400


def test_write_a_restaurant_review_updates_the_live_rating(api, state):
    before = reviews.summary(state, "dining", "khi-alis")["rating"]
    code, body = api.post("/api/reviews", kind="dining", id="khi-alis", stars=5, trip_type="Family",
                          text="Biryani was perfect for the kids")
    assert body["ok"] and body["rating"] > round(before, 2) - 0.001 and body["rating"] > 4.4
    assert "Biryani was perfect" in api.page("/restaurant")


def test_delete_own_review(api, state, my_review):
    code, body = api.post("/api/reviews/remove", id="isb-margalla", review_id=my_review)
    assert body["ok"] and state.user_reviews["isb-margalla"] == []
    assert "Room was not ready" not in api.page("/reviews/stay/isb-margalla")


def test_cannot_delete_someone_elses_review(api):
    code, body = api.post("/api/reviews/remove", id="isb-margalla", review_id="rv-mv-1")
    assert code == 400


def test_deleting_a_review_also_drops_its_owner_reply(api, state, my_review):
    api.post("/api/reviews/reply", kind="stay", id="isb-margalla", review_id=my_review, text="Sorry about that")
    api.post("/api/reviews/remove", id="isb-margalla", review_id=my_review)
    assert my_review not in state.review_replies


def test_guests_can_read_but_not_write_reviews(api, state):
    api.post("/api/auth/logout")
    code, body = api.post("/api/reviews", {**REVIEW, "id": "isb-serena", "text": "Guest trying to post"})
    assert code == 401
    assert api.page("/reviews/stay/isb-serena")
