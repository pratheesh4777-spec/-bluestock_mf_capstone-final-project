"""
Bluestock MF Capstone — Live NAV Fetch  (B1 – Bonus)
=====================================================
Fetches today's NAV for all tracked funds from mfapi.in and appends the
records to the SQLite database.  Intended to run as a scheduled cron job
every weekday at 20:00 IST.

Cron setup (Linux / macOS):
    crontab -e
    # Add the following line (adjust paths):
    0 20 * * 1-5 /usr/bin/python3 /path/to/bluestock_mf_capstone/scripts/live_nav_fetch.py

Windows Task Scheduler equivalent:
    Trigger  : Daily, Mon–Fri at 20:00
    Action   : python "C:\\path\\to\\scripts\\live_nav_fetch.py"
"""

import logging
import sqlite3
import time
from pathlib import Path

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH  = BASE_DIR / "data" / "db" / "bluestock_mf.db"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

BASE_URL = "https://api.mfapi.in/mf"


def get_tracked_funds(con: sqlite3.Connection) -> list[int]:
    rows = con.execute("SELECT scheme_code FROM fund_master").fetchall()
    return [r[0] for r in rows]


def fetch_latest_nav(scheme_code: int) -> dict | None:
    """Fetch today's NAV (first record = latest in mfapi.in response)."""
    try:
        resp = requests.get(f"{BASE_URL}/{scheme_code}", timeout=15)
        resp.raise_for_status()
        payload = resp.json()
        if payload.get("status") != "SUCCESS" or not payload.get("data"):
            return None
        latest = payload["data"][0]   # newest entry
        return {"scheme_code": scheme_code, **latest}
    except requests.RequestException as exc:
        log.warning("Fetch failed for %s: %s", scheme_code, exc)
        return None


def upsert_nav(con: sqlite3.Connection, record: dict) -> bool:
    """Insert or ignore duplicate (scheme_code, date) pairs."""
    from datetime import datetime
    date_str = datetime.strptime(record["date"], "%d-%m-%Y").strftime("%Y-%m-%d")
    nav_val  = float(record["nav"])
    try:
        con.execute(
            """
            INSERT OR IGNORE INTO nav_history (scheme_code, date, nav_inr)
            VALUES (?, ?, ?)
            """,
            (record["scheme_code"], date_str, nav_val),
        )
        return con.total_changes > 0
    except sqlite3.Error as exc:
        log.error("DB error for %s on %s: %s", record["scheme_code"], date_str, exc)
        return False


def main():
    if not DB_PATH.exists():
        log.error("Database not found at %s — run etl_pipeline.py first", DB_PATH)
        raise SystemExit(1)

    con = sqlite3.connect(DB_PATH)
    funds = get_tracked_funds(con)
    log.info("Live NAV fetch for %d funds", len(funds))

    inserted = 0
    for code in funds:
        record = fetch_latest_nav(code)
        if record and upsert_nav(con, record):
            inserted += 1
            log.info("  ✓ scheme %s  NAV=%s  date=%s", code, record["nav"], record["date"])
        time.sleep(0.3)

    con.commit()
    con.close()
    log.info("Done — inserted %d new NAV record(s)", inserted)


if __name__ == "__main__":
    main()
