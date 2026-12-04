"""
scripts/race_last_room.py
Concurrency check: N travellers try to pre-book the LAST free Standard room at
Margalla View Hotel at the same instant. Exactly one must get it; the others
must get a clean "no rooms left" answer, and the hotel must hold one booking.

Self-contained: starts the app in a background thread on a free port, with a
throwaway database, so it never touches instance/travel.db or a running server.

    python scripts/race_last_room.py            # 10 travellers
    python scripts/race_last_room.py --users 25 --rounds 5
"""

import argparse
import datetime as dt
import os
import sys
import tempfile
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("OTC_DB", os.path.join(tempfile.mkdtemp(prefix="otc-race-"), "race.db"))
os.environ.setdefault("OTC_DEMO", "1")

import requests  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

import state as state_store  # noqa: E402
from app import app  # noqa: E402

LAST_ROOM = 104
START = (dt.date.today() + dt.timedelta(days=30)).isoformat()
END = (dt.date.today() + dt.timedelta(days=33)).isoformat()


def start_server():
    import logging
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    server = make_server("127.0.0.1", 0, app, threaded=True)      # one thread per request, like `python app.py`
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_port}"


def leave_one_room():
    """Fresh sample hotel, then close every Standard room except LAST_ROOM (dates are a month
    ahead, so today's guests don't matter)."""
    state_store.reset_world()
    for room in state_store.WORLD.hotel_rooms:
        if room["type"] == "standard" and room["number"] != LAST_ROOM:
            room["status"] = "closed"
    state_store.save_world()


def one_round(base, users, log):
    leave_one_room()
    sessions = []
    for i in range(users):                                         # every traveller is a separate browser
        s = requests.Session()
        s.get(f"{base}/minimal")
        s.post(f"{base}/api/trip", json={"from_city": "karachi", "to_city": "islamabad",
                                         "start_date": START, "end_date": END})
        sessions.append(s)

    gate = threading.Barrier(users)
    results = [None] * users

    def book(i):
        gate.wait()                                                # all fire at the same instant
        t0 = time.perf_counter()
        r = sessions[i].post(f"{base}/api/itinerary/add", json={"type": "stay", "id": "isb-margalla", "prebook": True})
        body = r.json() if r.headers.get("content-type", "").startswith("application/json") else {}
        results[i] = (r.status_code, body.get("ok"), body.get("message") or body.get("error") or r.text[:80],
                      (time.perf_counter() - t0) * 1000)

    threads = [threading.Thread(target=book, args=(i,)) for i in range(users)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    for i, (code, ok, text, ms) in enumerate(results):
        log(f"  traveller {i + 1:>2}: HTTP {code} {'BOOKED ' if ok else 'refused'} {ms:6.1f} ms  {text}")
    new = [b for b in state_store.WORLD.hotel_bookings if b.get("traveller")
           and b["start"] == START and b["status"] in ("Pending", "Confirmed")]
    winners = sum(1 for code, ok, *_ in results if ok)
    errors = sum(1 for code, *_ in results if code >= 500)
    return {"winners": winners, "bookings": len(new), "rooms": sorted({b["room"] for b in new}),
            "server_errors": errors, "refused": sum(1 for code, ok, *_ in results if not ok and code < 500)}


def run(users=10, rounds=1, log=print):
    server, base = start_server()
    try:
        summary = []
        for n in range(rounds):
            log(f"Round {n + 1}: {users} travellers pre-book the last Standard room (Rm {LAST_ROOM}) at once")
            result = one_round(base, users, log)
            verdict = "OK" if (result["winners"] == 1 and result["bookings"] == 1
                               and result["server_errors"] == 0) else "DOUBLE-BOOKED OR ERROR"
            log(f"  -> {result['winners']} succeeded, {result['refused']} refused cleanly, "
                f"{result['server_errors']} server errors; hotel now holds {result['bookings']} booking(s) "
                f"for rooms {result['rooms']}: {verdict}")
            summary.append(result)
        return summary
    finally:
        server.shutdown()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--users", type=int, default=10)
    parser.add_argument("--rounds", type=int, default=1)
    args = parser.parse_args()
    results = run(args.users, args.rounds)
    bad = [r for r in results if not (r["winners"] == 1 and r["bookings"] == 1 and r["server_errors"] == 0)]
    print(f"\n{len(results) - len(bad)} of {len(results)} rounds correct.")
    sys.exit(1 if bad else 0)
