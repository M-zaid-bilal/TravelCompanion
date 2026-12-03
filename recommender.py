"""
recommender.py
Context-Aware Hybrid Recommender for the Trending Destinations cards.

Each destination d gets a relevance score for user u in trip context c:

    S(u, d, c) = w1 * Trend(d, t) + w2 * ContextMatch(d, c) + w3 * UserSim(u, d)

  * Trend      platform activity (views, searches, itinerary adds, bookings)
               with exponential time decay, so this week's surge beats stale
               all-time favourites. Works for brand-new users (cold start).
  * Context    season of the travel date, party (children under 10 or not),
               two-way fare from the From city, and the optional budget.
  * UserSim    content-based cosine similarity between the destination's
               feature vector and the user's history, blended with
               item-to-item collaborative filtering ("travellers who added
               Islamabad also added Naran").

Cold start: with no user history, w3 = 0 and the weights become (0.5, 0.5, 0).
Only numpy is needed.
"""

import datetime as dt
import math
import random

import numpy as np

import services
from mock_data import CITIES, DESTINATION_FEATURES, PAST_ITINERARIES, TRENDING

ACTION_WEIGHTS = {"view": 1.0, "search": 1.0, "add": 3.0, "booking": 5.0}
DECAY_PER_DAY = 0.08            # half-life of about 8.7 days
WEIGHTS_WITH_HISTORY = (0.35, 0.35, 0.30)
WEIGHTS_COLD_START = (0.50, 0.50, 0.00)


# ---------------------------------------------------------------------------
# Platform-wide event log (shared by every session, like an analytics table)
# ---------------------------------------------------------------------------
class EventLog:
    def __init__(self):
        self.events = []        # (destination_id, action, datetime)

    def log(self, destination_id, action, when=None):
        if destination_id in DESTINATION_FEATURES and action in ACTION_WEIGHTS:
            self.events.append((destination_id, action, when or dt.datetime.now()))

    def seed(self, now=None):
        """Synthetic history for the last 45 days so Trend has data from the first visit.
        Activity follows the season of *today*: in-season destinations get more events,
        and Lahore and Dubai get an extra surge this week when they are in season."""
        now = now or dt.datetime.now()
        rng = random.Random(42)
        surging = {"lahore": 5, "dubai": 4}
        for dest, feats in DESTINATION_FEATURES.items():
            in_season = now.month in feats["peak_months"]
            rate = 3 if in_season else 1
            for day in range(45):
                count = rate + (surging.get(dest, 0) if day < 7 and in_season else 0)
                for _ in range(rng.randint(0, count)):
                    action = rng.choices(["view", "search", "add", "booking"], weights=[5, 3, 2, 1])[0]
                    self.events.append((dest, action, now - dt.timedelta(days=day, hours=rng.randint(0, 23))))

    def trend_raw(self, now=None):
        now = now or dt.datetime.now()
        raw = {d: 0.0 for d in DESTINATION_FEATURES}
        for dest, action, when in self.events:
            age_days = max(0.0, (now - when).total_seconds() / 86400)
            raw[dest] += ACTION_WEIGHTS[action] * math.exp(-DECAY_PER_DAY * age_days)
        return raw

    def count_last_7_days(self, now=None):
        now = now or dt.datetime.now()
        counts = {d: 0 for d in DESTINATION_FEATURES}
        for dest, _, when in self.events:
            if (now - when).days < 7:
                counts[dest] += 1
        return counts


# ---------------------------------------------------------------------------
# The hybrid recommender
# ---------------------------------------------------------------------------
class DestinationRecommender:
    def __init__(self, event_log):
        self.event_log = event_log
        self.destinations = []
        for scope, items in TRENDING.items():
            for card in items:
                feats = DESTINATION_FEATURES[card["id"]]
                self.destinations.append({**card, **feats, "scope": scope})
        self.ids = [d["id"] for d in self.destinations]
        self.index = {d_id: i for i, d_id in enumerate(self.ids)}
        self.vocab = sorted({t for d in self.destinations for t in d["tags"]})
        self.item_vectors = np.array([self.vectorize(d) for d in self.destinations])
        self.cf_similarity = self.build_cf(PAST_ITINERARIES)

    def vectorize(self, dest):
        """[tag one-hot ..., family_score, is_international, cost (0..1)]"""
        max_cost = max(d["avg_daily_cost"] for d in DESTINATION_FEATURES.values())
        tags = [1.0 if t in dest["tags"] else 0.0 for t in self.vocab]
        return np.array(tags + [dest["family_score"], 1.0 if dest["scope"] == "international" else 0.0,
                                dest["avg_daily_cost"] / max_cost], dtype=float)

    def build_cf(self, baskets):
        """Item-item cosine similarity over the 'which itineraries contain it' matrix."""
        matrix = np.zeros((len(self.ids), len(baskets)))
        for j, basket in enumerate(baskets):
            for d_id in basket:
                if d_id in self.index:
                    matrix[self.index[d_id], j] = 1.0
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        norms[norms == 0] = 1.0
        unit = matrix / norms
        sim = unit @ unit.T
        np.fill_diagonal(sim, 0.0)
        return sim

    @staticmethod
    def cosine(a, b):
        denom = np.linalg.norm(a) * np.linalg.norm(b)
        return float(a @ b / denom) if denom else 0.0

    # ----- the three signals ----------------------------------------------
    def trend_scores(self):
        raw = self.event_log.trend_raw()
        top = math.log1p(max(raw.values()))
        # log1p compresses big counts so one viral destination cannot swamp the others
        return {d: (math.log1p(raw[d]) / top if top else 0.0) for d in raw}

    def context_scores(self, month, adults, children, from_city, budget):
        fares = {}
        for d in self.destinations:
            options = services.estimate_fares(from_city, d["city"], adults, children) if from_city else []
            fares[d["id"]] = options[0]["total"] if options else None
        known = [f for f in fares.values() if f]
        max_fare = max(known) if known else 1
        out = {}
        for d in self.destinations:
            fare = fares[d["id"]]
            home = from_city == d["city"]
            season = 1.0 if month in d["peak_months"] else 0.35
            party = d["family_score"] if children > 0 else 1.0 - 0.3 * d["family_score"]
            over_budget = bool(budget and fare and fare > budget)
            budget_fit = 0.4 if over_budget else 1.0
            origin_fit = 0.0 if home or fare is None else 1.0 - 0.6 * fare / max_fare
            score = 0.40 * season + 0.30 * party + 0.15 * budget_fit + 0.15 * origin_fit
            out[d["id"]] = {"score": score, "season": season, "party": party, "budget_fit": budget_fit,
                            "origin_fit": origin_fit, "fare": fare, "home": home, "over_budget": over_budget}
        return out

    def user_scores(self, history):
        """history: {destination_id: weight}. Returns ({id: score}, {id: (partner, sim)})."""
        if not history:
            return {d: 0.0 for d in self.ids}, {}
        weights = np.array([history.get(d, 0.0) for d in self.ids])
        user_vec = (weights[:, None] * self.item_vectors).sum(axis=0) / weights.sum()
        scores, partners = {}, {}
        for i, d_id in enumerate(self.ids):
            content = self.cosine(user_vec, self.item_vectors[i])
            contrib = [(h, self.cf_similarity[self.index[h], i] * w) for h, w in history.items() if h != d_id]
            total_w = sum(w for h, w in history.items() if h != d_id)
            cf = sum(c for _, c in contrib) / total_w if total_w else 0.0
            if contrib:
                best = max(contrib, key=lambda x: x[1])
                partners[d_id] = (best[0], float(self.cf_similarity[self.index[best[0]], i]))
            scores[d_id] = float(0.6 * content + 0.4 * min(1.0, cf * 2))   # CF is sparse, so it is scaled up
        return scores, partners

    # ----- ranking ------------------------------------------------------------
    def recommend(self, start_date, adults=2, children=1, from_city="", budget=None, history=None):
        try:
            month = dt.date.fromisoformat(start_date).month
        except (TypeError, ValueError):
            month = dt.date.today().month
        history = {k: v for k, v in (history or {}).items() if k in self.index and v > 0}
        cold_start = not history
        w_trend, w_context, w_user = WEIGHTS_COLD_START if cold_start else WEIGHTS_WITH_HISTORY

        trend = self.trend_scores()
        trend_rank = {d: r for r, d in enumerate(sorted(trend, key=trend.get, reverse=True))}
        context = self.context_scores(month, adults, children, from_city, budget)
        user, partners = self.user_scores(history)
        recent = self.event_log.count_last_7_days()

        ranked = []
        for d in self.destinations:
            d_id = d["id"]
            score = w_trend * trend[d_id] + w_context * context[d_id]["score"] + w_user * user[d_id]
            if context[d_id]["home"]:
                score *= 0.3            # you are already there
            ranked.append({
                "id": d_id, "label": d["label"], "scope": d["scope"], "score": round(float(score), 4),
                "trend": round(float(trend[d_id]), 3), "context": round(float(context[d_id]["score"]), 3),
                "user": round(float(user[d_id]), 3),
                "fare": context[d_id]["fare"], "over_budget": context[d_id]["over_budget"], "recent_7d": recent[d_id],
                "reason": self.explain(d, month, children, context[d_id], user[d_id], partners.get(d_id),
                                       trend_rank[d_id], history, from_city),
            })
        ranked.sort(key=lambda x: x["score"], reverse=True)
        return {
            "international": [r for r in ranked if r["scope"] == "international"],
            "local": [r for r in ranked if r["scope"] == "local"],
            "weights": {"trend": w_trend, "context": w_context, "user": w_user},
            "cold_start": cold_start,
            "month": month,
        }

    def explain(self, dest, month, children, ctx, user_score, partner, trend_rank, history, from_city):
        """One short, honest pill per card (the first rule that applies)."""
        if ctx["home"]:
            return "Your departure city"
        if ctx["over_budget"]:
            return "Above your budget"
        if dest["id"] in history and history[dest["id"]] >= 3:
            return "In your plans"
        if user_score > 0.65:
            return "Matches your trip style"
        if partner and partner[1] >= 0.5:
            return f"Often paired with {next(d['label'] for d in self.destinations if d['id'] == partner[0])}"
        if month in dest["peak_months"]:
            return "Peak season pick"
        if children > 0 and dest["family_score"] >= 0.8:
            return "Top-rated for families"
        if trend_rank < 3:
            return "Trending this week"
        if month not in dest["peak_months"]:
            return "Off-peak, fewer crowds"
        return f"Easy reach from {CITIES[from_city]['name']}" if from_city else "Worth a look"


# ---------------------------------------------------------------------------
# Module-level engine used by the Flask routes
# ---------------------------------------------------------------------------
EVENTS = EventLog()
EVENTS.seed()
ENGINE = DestinationRecommender(EVENTS)

CITY_TO_DEST = {d["city"]: d["id"] for items in TRENDING.values() for d in items}


def user_history(state):
    """Weights from this session: saved itinerary cities (+2 each) and logged interactions."""
    history = {}
    for block in state.blocks:
        dest = CITY_TO_DEST.get(block["city"])
        if dest and block["kind"] != "transit":
            history[dest] = history.get(dest, 0.0) + 2.0
    for dest, action in state.rec_history:
        history[dest] = history.get(dest, 0.0) + ACTION_WEIGHTS.get(action, 0.0)
    return history


def recommend_for(state):
    return ENGINE.recommend(state.start_date, state.adults, state.children_under_10, state.from_city,
                            state.max_budget_pkr, user_history(state))


def log_interaction(state, destination_id, action):
    """Writes to the platform log (Trend) and this user's history (UserSim)."""
    if destination_id in DESTINATION_FEATURES:
        EVENTS.log(destination_id, action)
        state.rec_history.append((destination_id, action))


def log_city(state, city_id, action):
    dest = CITY_TO_DEST.get(city_id)
    if dest:
        log_interaction(state, dest, action)
