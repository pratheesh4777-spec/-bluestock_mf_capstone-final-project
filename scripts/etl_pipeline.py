# -*- coding: utf-8 -*-
"""
Bluestock MF Capstone -- ETL Pipeline
=====================================
Fetches NAV history for a curated list of Indian mutual funds from mfapi.in,
cleans the data, and loads it into a SQLite database.

Usage:
    python scripts/etl_pipeline.py          # full run (fetch + clean + load)
    python scripts/etl_pipeline.py --sample # use offline sample data (no internet needed)

Avoids common mistakes:
  - Uses pathlib for all paths (no hard-coded separators)
  - Fills forward NAV over weekends/holidays after reindexing to full date range
  - Annualises with 252 trading days (not calendar days)
  - Column names include units where relevant
"""

import argparse
import json
import logging
import sqlite3
import time
from pathlib import Path
from typing import Optional

import numpy as np
import pandas as pd
import requests

# ─────────────────────────── Paths ───────────────────────────
BASE_DIR    = Path(__file__).resolve().parent.parent
DATA_RAW    = BASE_DIR / "data" / "raw"
DATA_PROC   = BASE_DIR / "data" / "processed"
DB_DIR      = BASE_DIR / "data" / "db"
DB_PATH     = DB_DIR / "bluestock_mf.db"

for d in (DATA_RAW, DATA_PROC, DB_DIR):
    d.mkdir(parents=True, exist_ok=True)

# ─────────────────────────── Logging ─────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ─────────────────────────── Fund Universe ───────────────────
# Scheme codes from mfapi.in  (only Direct-Growth plans)
FUNDS = [
    {"schemeCode": 120503, "schemeName": "Axis Bluechip Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "Axis Mutual Fund", "benchmark": "NIFTY 50 TRI"},
    {"schemeCode": 119551, "schemeName": "Mirae Asset Large Cap Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "Mirae Asset MF", "benchmark": "NIFTY 100 TRI"},
    {"schemeCode": 122639, "schemeName": "Parag Parikh Flexi Cap Fund - Direct Plan - Growth",
     "category": "Flexi Cap", "amc": "PPFAS Mutual Fund", "benchmark": "NIFTY 500 TRI"},
    {"schemeCode": 100356, "schemeName": "SBI Blue Chip Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "SBI Mutual Fund", "benchmark": "BSE 100 TRI"},
    {"schemeCode": 118989, "schemeName": "ICICI Prudential Bluechip Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "ICICI Prudential MF", "benchmark": "NIFTY 100 TRI"},
    {"schemeCode": 120586, "schemeName": "Nippon India Large Cap Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "Nippon India MF", "benchmark": "NIFTY 100 TRI"},
    {"schemeCode": 101206, "schemeName": "HDFC Top 100 Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "HDFC Mutual Fund", "benchmark": "NIFTY 100 TRI"},
    {"schemeCode": 120465, "schemeName": "Kotak Flexicap Fund - Direct Plan - Growth",
     "category": "Flexi Cap", "amc": "Kotak Mahindra MF", "benchmark": "NIFTY 500 TRI"},
    {"schemeCode": 135781, "schemeName": "DSP Equity Fund - Direct Plan - Growth",
     "category": "Multi Cap", "amc": "DSP Mutual Fund", "benchmark": "NIFTY 500 TRI"},
    {"schemeCode": 100170, "schemeName": "Franklin India Bluechip Fund - Direct Plan - Growth",
     "category": "Large Cap", "amc": "Franklin Templeton MF", "benchmark": "BSE SENSEX TRI"},
]

# ─────────────────────────── Helpers ─────────────────────────

def fetch_fund_nav(scheme_code: int, retries: int = 3) -> Optional[dict]:
    """Download full NAV history for one fund from mfapi.in."""
    url = f"https://api.mfapi.in/mf/{scheme_code}"
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as exc:
            log.warning("Attempt %d/%d failed for %s: %s", attempt, retries, scheme_code, exc)
            if attempt < retries:
                time.sleep(2 ** attempt)
    return None


def generate_sample_nav(scheme: dict, n_days: int = 1500) -> dict:
    """
    Generate realistic synthetic NAV history so the pipeline is fully runnable
    without internet access.  Follows the exact mfapi.in response schema.
    """
    rng = np.random.default_rng(seed=scheme["schemeCode"])
    end   = pd.Timestamp("today").normalize()
    start = end - pd.Timedelta(days=n_days)
    bdays = pd.bdate_range(start, end)

    # Geometric Brownian Motion parameters  (mu~12% p.a., sigma~18% p.a.)
    mu    = 0.12 / 252
    sigma = 0.18 / np.sqrt(252)
    nav0  = rng.uniform(30, 120)
    returns = rng.normal(mu, sigma, len(bdays))
    navs  = nav0 * np.exp(np.cumsum(returns))

    data = [
        {"date": d.strftime("%d-%m-%Y"), "nav": f"{v:.4f}"}
        for d, v in zip(reversed(bdays), reversed(navs))   # mfapi returns newest first
    ]
    return {
        "meta": {
            "fund_house":       scheme["amc"],
            "scheme_type":      "Open Ended Schemes",
            "scheme_category":  scheme["category"],
            "scheme_code":      scheme["schemeCode"],
            "scheme_name":      scheme["schemeName"],
        },
        "data":   data,
        "status": "SUCCESS",
    }


def parse_nav_response(raw: dict) -> pd.DataFrame:
    """
    Convert mfapi.in response dict → tidy DataFrame.

    Columns: date (DatetimeIndex), nav_inr, scheme_code
    Correctly handles:
      - Date parsing (DD-MM-YYYY format from API)
      - String→float NAV conversion
      - Forward-fill over weekends / market holidays
    """
    meta    = raw["meta"]
    records = raw["data"]

    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
    df["nav_inr"] = df["nav"].astype(float)
    df.drop(columns=["nav"], inplace=True)
    df["scheme_code"] = meta["scheme_code"]

    df.sort_values("date", inplace=True)
    df.set_index("date", inplace=True)

    # Reindex to full calendar-day range then forward-fill (handles holidays/weekends)
    full_range = pd.date_range(df.index.min(), df.index.max(), freq="D")
    df = df.reindex(full_range)
    df["nav_inr"]    = df["nav_inr"].ffill()
    df["scheme_code"] = df["scheme_code"].ffill().astype(int)
    df.index.name = "date"

    return df.reset_index()


# ─────────────────────────── ETL Steps ───────────────────────

def extract(use_sample: bool) -> list[dict]:
    """Step 1: Extract — fetch or generate raw NAV JSON for each fund."""
    raw_list = []
    for fund in FUNDS:
        code = fund["schemeCode"]
        cache_path = DATA_RAW / f"{code}.json"

        if cache_path.exists():
            log.info("Cache hit  → %s", cache_path.name)
            with open(cache_path) as f:
                raw = json.load(f)
        elif use_sample:
            log.info("Generating sample data for scheme %s", code)
            raw = generate_sample_nav(fund)
            with open(cache_path, "w") as f:
                json.dump(raw, f)
        else:
            log.info("Fetching   → scheme %s", code)
            raw = fetch_fund_nav(code)
            if raw is None:
                log.error("Failed to fetch scheme %s — skipping", code)
                continue
            with open(cache_path, "w") as f:
                json.dump(raw, f)

        raw_list.append(raw)
        time.sleep(0.2)   # be polite to the free API

    log.info("Extracted %d fund(s)", len(raw_list))
    return raw_list


def transform(raw_list: list[dict]) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Step 2: Transform — parse, clean, merge."""
    nav_frames  = []
    fund_frames = []

    for raw in raw_list:
        meta = raw["meta"]
        fund_meta = next(
            (f for f in FUNDS if f["schemeCode"] == int(meta["scheme_code"])),
            {}
        )

        # Fund master row
        fund_frames.append({
            "scheme_code":     int(meta["scheme_code"]),
            "scheme_name":     meta["scheme_name"],
            "amc":             meta["fund_house"],
            "category":        meta.get("scheme_category", fund_meta.get("category", "")),
            "benchmark":       fund_meta.get("benchmark", ""),
            "scheme_type":     meta.get("scheme_type", "Open Ended Schemes"),
        })

        nav_df = parse_nav_response(raw)
        nav_frames.append(nav_df)

    funds_df = pd.DataFrame(fund_frames).drop_duplicates("scheme_code")
    nav_df   = pd.concat(nav_frames, ignore_index=True)

    # Daily returns (scheme-wise)
    nav_df.sort_values(["scheme_code", "date"], inplace=True)
    nav_df["daily_return"] = nav_df.groupby("scheme_code")["nav_inr"].pct_change()

    # Save processed CSV
    nav_df.to_csv(DATA_PROC / "nav_history.csv", index=False)
    funds_df.to_csv(DATA_PROC / "fund_master.csv", index=False)

    log.info(
        "Transformed: %d NAV records across %d funds",
        len(nav_df), funds_df["scheme_code"].nunique()
    )
    return funds_df, nav_df


def load(funds_df: pd.DataFrame, nav_df: pd.DataFrame) -> None:
    """Step 3: Load — upsert into SQLite."""
    con = sqlite3.connect(DB_PATH)
    cur = con.cursor()

    # Create tables (idempotent)
    # Note: WAL journal mode is not used here for broad filesystem compatibility.
    cur.executescript("""
        PRAGMA foreign_keys = ON;

        CREATE TABLE IF NOT EXISTS fund_master (
            scheme_code  INTEGER PRIMARY KEY,
            scheme_name  TEXT    NOT NULL,
            amc          TEXT,
            category     TEXT,
            benchmark    TEXT,
            scheme_type  TEXT
        );

        CREATE TABLE IF NOT EXISTS nav_history (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            scheme_code  INTEGER NOT NULL REFERENCES fund_master(scheme_code),
            date         TEXT    NOT NULL,
            nav_inr      REAL    NOT NULL,
            daily_return REAL,
            UNIQUE (scheme_code, date)
        );

        CREATE INDEX IF NOT EXISTS idx_nav_scheme_date
            ON nav_history (scheme_code, date);
    """)

    # Upsert fund master
    funds_df.to_sql("fund_master", con, if_exists="replace", index=False)

    # Upsert NAV history
    nav_df["date"] = nav_df["date"].astype(str)
    nav_df.to_sql("nav_history", con, if_exists="replace", index=False)

    con.commit()
    con.close()

    rows = nav_df.shape[0]
    log.info("Loaded %d NAV rows into %s", rows, DB_PATH)


# ─────────────────────────── Main ────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Bluestock MF ETL Pipeline")
    parser.add_argument(
        "--sample", action="store_true",
        help="Use synthetic offline data instead of live mfapi.in calls"
    )
    args = parser.parse_args()

    log.info("═" * 55)
    log.info("  Bluestock MF — ETL Pipeline  (sample=%s)", args.sample)
    log.info("═" * 55)

    raw_list          = extract(use_sample=args.sample)
    funds_df, nav_df  = transform(raw_list)
    load(funds_df, nav_df)

    log.info("Pipeline complete.")
    log.info("DB path: %s", DB_PATH)


if __name__ == "__main__":
    main()
