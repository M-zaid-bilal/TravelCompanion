"""reviews.py: live rating blending, review rules, owner replies, helpful votes."""

import pytest

import reviews
from mock_data import all_stays

MARGALLA = "isb-margalla"
TEXT = "Clean rooms and friendly staff."


def seed_review_id(listing_id=MARGALLA, kind="stay"):
    return reviews.seed_reviews(kind, listing_id)[0]["id"]


@pytest.mark.parametrize("mean", [1.5, 3.0, 4.4, 4.9])
def test_star_distribution_is_a_distribution_with_that_mean(mean):
    dist = reviews.star_distribution(mean)
    assert sum(dist.values()) == pytest.approx(1.0)
    assert sum(s * p for s, p in dist.items()) == pytest.approx(mean, abs=1e-6)


def test_summary_without_session_reviews_is_the_platform_rating(trip):
    item = all_stays()[MARGALLA]
    s = reviews.summary(trip, "stay", MARGALLA)
    assert s["count"] == item["reviews"]
    assert s["rating"] == pytest.approx(item["rating"], abs=0.005)


def test_new_review_is_blended_into_the_live_rating(trip):
    item = all_stays()[MARGALLA]
    review, error = reviews.add_review(trip, "stay", MARGALLA, 1, TEXT, "Family")
    assert error is None
    s = reviews.summary(trip, "stay", MARGALLA)
    n = item["reviews"] + 1
    assert s["count"] == n
    assert s["rating"] == round((item["rating"] * item["reviews"] + 1) / n, 2)
    assert reviews.live_fields(trip, "stay", MARGALLA)["rating"] == round(s["rating"], 1)


def test_star_bars_count_the_new_review(trip):
    before = {b["stars"]: b["count"] for b in reviews.summary(trip, "stay", MARGALLA)["bars"]}
    reviews.add_review(trip, "stay", MARGALLA, 2, TEXT, "Solo")
    after = {b["stars"]: b["count"] for b in reviews.summary(trip, "stay", MARGALLA)["bars"]}
    assert after[2] == before[2] + 1


def test_unknown_listing_has_no_summary(trip):
    assert reviews.summary(trip, "stay", "nope") is None
    assert reviews.live_fields(trip, "stay", "nope") == {"rating": 0.0, "reviews": 0, "teaser": None, "trip_avg": None}
    assert reviews.listing("hotel", MARGALLA) is None          # only "stay" and "dining" kinds


@pytest.mark.parametrize("stars, text, trip_type, error_start", [
    (0, TEXT, "Family", "Tap 1 to 5 stars"),
    (6, TEXT, "Family", "Tap 1 to 5 stars"),
    ("five", TEXT, "Family", "Tap 1 to 5 stars"),
    (4, "too short", "Family", "Please write at least 10 characters"),
    (4, "  so     so      ok   ", "Family", "Please write at least 10 characters"),   # whitespace is collapsed first
    (4, "x" * 501, "Family", "Reviews can be up to 500 characters."),
    (4, TEXT, "Aliens", "Choose who you travelled with."),
])
def test_add_review_validation(trip, stars, text, trip_type, error_start):
    review, error = reviews.add_review(trip, "stay", MARGALLA, stars, text, trip_type)
    assert review is None and error.startswith(error_start)
    assert not trip.user_reviews.get(MARGALLA)


def test_add_review_cleans_text_and_uses_short_display_name(trip):
    trip.profile["name"] = "Ayesha Khan"                 # the signed-in account's name
    review, _ = reviews.add_review(trip, "dining", "khi-alis", "5", "  Great   biryani,  will return ", "Couple")
    assert review["text"] == "Great biryani, will return"
    assert review["stars"] == 5
    assert review["user"] == "Ayesha K."


def test_only_one_review_per_listing(trip):
    reviews.add_review(trip, "stay", MARGALLA, 4, TEXT, "Family")
    review, error = reviews.add_review(trip, "stay", MARGALLA, 5, TEXT, "Family")
    assert review is None and "already reviewed" in error


def test_add_review_to_unknown_place(trip):
    assert reviews.add_review(trip, "stay", "nope", 4, TEXT, "Family") == (None, "Unknown place")


def test_remove_own_review_and_its_reply(trip):
    review, _ = reviews.add_review(trip, "stay", MARGALLA, 3, TEXT, "Family")
    assert reviews.set_reply(trip, "stay", MARGALLA, review["id"], "Thanks for staying") is None
    assert reviews.remove_review(trip, MARGALLA, review["id"]) is None
    assert trip.user_reviews[MARGALLA] == []
    assert review["id"] not in trip.review_replies


def test_cannot_remove_someone_elses_review(trip):
    assert reviews.remove_review(trip, MARGALLA, seed_review_id()) == "That review is not yours to delete."


@pytest.mark.parametrize("display, expected", [("Ayesha Khan", "Ayesha K."), ("Cher", "Cher"),
                                               ("Mir Ali Shah", "Mir S."), ("", "Traveller"), (None, "Traveller")])
def test_display_name(display, expected):
    assert reviews.display_name(display) == expected


# ---------------------------------------------------------------------------
# Owner replies
# ---------------------------------------------------------------------------
def test_owner_can_reply_to_own_listing_and_clear_it(trip):
    rid = seed_review_id()
    assert reviews.set_reply(trip, "stay", MARGALLA, rid, "  Thank   you!  ") is None
    assert trip.review_replies[rid]["text"] == "Thank you!"
    assert reviews.set_reply(trip, "stay", MARGALLA, rid, "   ") is None
    assert rid not in trip.review_replies


@pytest.mark.parametrize("kind, listing_id, review_id, text, error", [
    ("stay", "isb-serena", "rv-isb-serena-0", "Thanks", "You can only reply to reviews of your own listing."),
    ("dining", MARGALLA, None, "Thanks", "You can only reply to reviews of your own listing."),
    ("stay", MARGALLA, "rv-missing", "Thanks", "Review not found."),
    ("stay", MARGALLA, None, "k", "Replies must be 2–400 characters."),
    ("stay", MARGALLA, None, "x" * 401, "Replies must be 2–400 characters."),
])
def test_reply_rules(trip, kind, listing_id, review_id, text, error):
    assert reviews.set_reply(trip, kind, listing_id, review_id or seed_review_id(), text) == error


# ---------------------------------------------------------------------------
# Helpful votes, lists, party
# ---------------------------------------------------------------------------
def test_helpful_vote_toggles_and_counts(trip):
    rid = seed_review_id()
    before = next(r for r in reviews.all_reviews(trip, "stay", MARGALLA) if r["id"] == rid)["helpful"]
    assert reviews.toggle_helpful(trip, "stay", MARGALLA, rid) == (True, None)
    assert next(r for r in reviews.all_reviews(trip, "stay", MARGALLA) if r["id"] == rid)["helpful"] == before + 1
    assert reviews.toggle_helpful(trip, "stay", MARGALLA, rid) == (False, None)
    assert rid not in trip.helpful_votes


def test_cannot_vote_on_own_review(trip):
    review, _ = reviews.add_review(trip, "stay", MARGALLA, 4, TEXT, "Family")
    assert reviews.toggle_helpful(trip, "stay", MARGALLA, review["id"]) == (None, "You can't vote on this review.")


def test_review_list_sorts_and_filters(trip):
    items = reviews.review_list(trip, "stay", "isb-serena", sort="highest")
    assert [r["stars"] for r in items] == sorted((r["stars"] for r in items), reverse=True)
    stars = items[0]["stars"]
    assert all(r["stars"] == stars for r in reviews.review_list(trip, "stay", "isb-serena", stars=stars))


def test_seed_reviews_are_deterministic():
    first = [r["text"] for r in reviews.seed_reviews("stay", "lhr-pc")]
    reviews.seed_reviews.cache_clear()
    assert [r["text"] for r in reviews.seed_reviews("stay", "lhr-pc")] == first


@pytest.mark.parametrize("adults, children, party", [(2, 1, "Family"), (1, 0, "Solo"), (2, 0, "Couple"),
                                                     (4, 0, "Friends")])
def test_party_trip_type(trip, adults, children, party):
    trip.adults, trip.children_under_10 = adults, children
    assert reviews.party_trip_type(trip) == party
