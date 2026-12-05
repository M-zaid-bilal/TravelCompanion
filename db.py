"""
db.py
SQLite storage (Python's built-in sqlite3, no extra dependency):

  users  - accounts: email, name, phone, password hash (scrypt via Werkzeug),
           Google account id, role (traveller / restaurant / hotel)
  trips  - each signed-in traveller's TripState, saved as JSON
  world  - the one shared restaurant + hotel (+ reviews), saved as JSON

The file defaults to instance/travel.db; set OTC_DB to use another path
(the tests use a temporary file). Passwords are never stored in plain text.
"""

import datetime as dt
import json
import os
import sqlite3

from werkzeug.security import check_password_hash, generate_password_hash

ROLES = ("traveller", "restaurant", "hotel")

# scrypt (Werkzeug's default) in real use. The test suite sets OTC_HASH_METHOD to a cheap
# method only so hundreds of sign-ins run fast; never set it in a deployment.
HASH_METHOD = os.environ.get("OTC_HASH_METHOD", "scrypt")


def hash_password(password):
    return generate_password_hash(password, method=HASH_METHOD)

# Demo accounts, created on first start. Their passwords are listed in the README.
DEMO_ACCOUNTS = (
    {"email": "ayesha.khan@example.com", "name": "Ayesha Khan", "phone": "0300-1234567",
     "password": "travel123", "role": "traveller"},
    {"email": "ali@aliskitchen.pk", "name": "Ali Raza", "phone": "0321-1112233",
     "password": "kitchen123", "role": "restaurant"},
    {"email": "owner@margallaview.pk", "name": "Sana Mir", "phone": "0333-5550101",
     "password": "margalla123", "role": "hotel"},
)
DEMO_EMAIL = {a["role"]: a["email"] for a in DEMO_ACCOUNTS}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name          TEXT NOT NULL,
    phone         TEXT NOT NULL DEFAULT '',
    password_hash TEXT,                       -- NULL for Google-only accounts
    google_sub    TEXT UNIQUE,                -- Google's stable account id
    role          TEXT NOT NULL DEFAULT 'traveller' CHECK (role IN ('traveller', 'restaurant', 'hotel')),
    created_at    TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS trips (
    user_id    INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS world (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""


def db_path():
    return os.environ.get("OTC_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "instance", "travel.db")


def connect():
    path = db_path()
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    if os.environ.get("OTC_DB_FAST") == "1":      # tests only: skip the disk flush on every save
        conn.execute("PRAGMA synchronous = OFF")
        conn.execute("PRAGMA journal_mode = MEMORY")
    return conn


def _now():
    return dt.datetime.now().isoformat(timespec="seconds")


_DEMO_HASHES = {}   # scrypt is slow on purpose: hash each demo password once per process


def init_db():
    """Create the tables and the demo accounts (idempotent)."""
    with connect() as conn:
        conn.executescript(SCHEMA)
    for account in DEMO_ACCOUNTS:
        if not find_user_by_email(account["email"]):
            if account["email"] not in _DEMO_HASHES:
                _DEMO_HASHES[account["email"]] = hash_password(account["password"])
            create_user(account["email"], account["name"], None, account["phone"], account["role"],
                        password_hash=_DEMO_HASHES[account["email"]])


def wipe_db():
    """Tests / demo reset: drop everything and start again with only the demo accounts."""
    with connect() as conn:
        conn.executescript("DROP TABLE IF EXISTS trips; DROP TABLE IF EXISTS world; DROP TABLE IF EXISTS users;")
    init_db()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------
def _user(row):
    return dict(row) if row else None


def public_user(user):
    """A user without secrets, safe to put in templates / JSON."""
    return {k: v for k, v in user.items() if k not in ("password_hash", "google_sub")} if user else None


def create_user(email, name, password=None, phone="", role="traveller", google_sub=None, password_hash=None):
    """password is hashed here; password_hash is only for re-creating the demo accounts."""
    if role not in ROLES:
        raise ValueError(f"unknown role {role!r}")
    if password:
        password_hash = hash_password(password)
    with connect() as conn:
        cur = conn.execute(
            "INSERT INTO users (email, name, phone, password_hash, google_sub, role, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (email.strip(), name.strip(), phone.strip(), password_hash, google_sub, role, _now()))
        user_id = cur.lastrowid
    return find_user(user_id)                     # after the commit, so the new row is visible


def find_user(user_id):
    with connect() as conn:
        return _user(conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone())


def find_user_by_email(email):
    with connect() as conn:
        return _user(conn.execute("SELECT * FROM users WHERE email = ?", ((email or "").strip(),)).fetchone())


def find_user_by_google(sub):
    with connect() as conn:
        return _user(conn.execute("SELECT * FROM users WHERE google_sub = ?", (sub,)).fetchone())


def check_password(user, password):
    """True when password matches the stored hash (always False for Google-only accounts)."""
    return bool(user and user["password_hash"] and password and check_password_hash(user["password_hash"], password))


def set_password(user_id, password):
    with connect() as conn:
        conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (hash_password(password), user_id))


def update_profile(user_id, name, phone):
    with connect() as conn:
        conn.execute("UPDATE users SET name = ?, phone = ? WHERE id = ?", (name.strip(), phone.strip(), user_id))


def link_google(user_id, sub):
    with connect() as conn:
        conn.execute("UPDATE users SET google_sub = ? WHERE id = ?", (sub, user_id))


# ---------------------------------------------------------------------------
# Saved trips and the shared world (JSON documents)
# ---------------------------------------------------------------------------
def load_trip(user_id):
    with connect() as conn:
        row = conn.execute("SELECT data FROM trips WHERE user_id = ?", (user_id,)).fetchone()
    return json.loads(row["data"]) if row else None


def save_trip(user_id, data):
    with connect() as conn:
        conn.execute("INSERT INTO trips (user_id, data, updated_at) VALUES (?, ?, ?) "
                     "ON CONFLICT(user_id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                     (user_id, json.dumps(data), _now()))


def load_world():
    with connect() as conn:
        row = conn.execute("SELECT data FROM world WHERE id = 1").fetchone()
    return json.loads(row["data"]) if row else None


def save_world(data):
    with connect() as conn:
        conn.execute("INSERT INTO world (id, data, updated_at) VALUES (1, ?, ?) "
                     "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                     (json.dumps(data), _now()))


def users_with_share_token(token):
    """User ids whose saved trip has this share token (used after a restart)."""
    with connect() as conn:
        rows = conn.execute("SELECT user_id, data FROM trips WHERE data LIKE ?", (f'%"share_token": "{token}"%',)).fetchall()
    return [row["user_id"] for row in rows if json.loads(row["data"]).get("share_token") == token]


def users_with_invite_token(token):
    """User ids whose saved trip has an invite with this token (used after a restart)."""
    with connect() as conn:
        rows = conn.execute("SELECT user_id, data FROM trips WHERE data LIKE ?", (f'%"token": "{token}"%',)).fetchall()
    return [row["user_id"] for row in rows
            if any(i.get("token") == token for i in json.loads(row["data"]).get("invites", []))]


def users_with_member(member_id):
    """User ids whose saved trip lists this account as an accepted family member."""
    with connect() as conn:
        rows = conn.execute("SELECT user_id, data FROM trips WHERE data LIKE ?", ('%"member_id": %',)).fetchall()
    return [row["user_id"] for row in rows
            if any(i.get("member_id") == member_id for i in json.loads(row["data"]).get("invites", []))]
