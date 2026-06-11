"""
Bluestock MF Capstone — Fund Recommender  (D6)
===============================================
Content-based recommender that scores funds by:
  - Risk bucket match      (Low / Medium / High, derived from std of returns)
  - Return preference      (CAGR-weighted score)
  - Category match         (user preference e.g. Large Cap / Flexi Cap)

Usage:
    python scripts/recommender.py --risk medium --category "Large Cap" --top 3
"""

import argparse
import sqlite3
from pathlib import Path

import logging

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

BASE_DIR   = Path(__file__).resolve().parent.parent
DB_PATH    = BASE_DIR / "data" / "db" / "bluestock_mf.db"
PROC_DIR   = BASE_DIR / "data" / "processed"
METRICS_CSV = PROC_DIR / "performance_metrics.csv"

TRADING_DAYS = 252


def risk_bucket(annualised_vol: float) -> str:
    if annualised_vol < 0.12:
        return "Low"
    elif annualised_vol < 0.20:
        return "Medium"
    else:
        return "High"


def load_fund_stats() -> pd.DataFrame:
    """Load or compute per-fund statistics."""
    if METRICS_CSV.exists():
        df = pd.read_csv(METRICS_CSV)
    else:
        raise FileNotFoundError(
            f"Run compute_metrics.py first (or the D4 notebook) to generate {METRICS_CSV}"
        )

    # Compute annualised volatility from daily nav_history if not present
    con = sqlite3.connect(DB_PATH)
    vol_df = pd.read_sql(
        """
        SELECT scheme_code,
               STDEV(daily_return) AS daily_vol
          FROM nav_history
         WHERE daily_return IS NOT NULL
         GROUP BY scheme_code
        """,
        con,
    )
    con.close()

    # SQLite has no STDEV built-in — compute in pandas
    con = sqlite3.connect(DB_PATH)
    rets_df = pd.read_sql(
        "SELECT scheme_code, daily_return FROM nav_history WHERE daily_return IS NOT NULL", con
    )
    con.close()

    vol_map = (
        rets_df.groupby("scheme_code")["daily_return"]
        .std()
        .rename("daily_vol")
        .reset_index()
    )
    vol_map["annual_vol"]  = vol_map["daily_vol"] * np.sqrt(TRADING_DAYS)
    vol_map["risk_bucket"] = vol_map["annual_vol"].apply(risk_bucket)

    df = df.merge(vol_map[["scheme_code", "annual_vol", "risk_bucket"]], on="scheme_code", how="left")
    return df


def score_fund(row: pd.Series, risk_pref: str, category_pref: str) -> float:
    score = 0.0

    # Risk match (40 pts)
    if row.get("risk_bucket", "").lower() == risk_pref.lower():
        score += 40

    # Category match (20 pts)
    if category_pref and category_pref.lower() in str(row.get("category", "")).lower():
        score += 20

    # Return score (30 pts) — normalise CAGR 3Y
    cagr3 = row.get("cagr_3y")
    if cagr3 is not None and not np.isnan(float(cagr3)):
        score += min(float(cagr3) / 20 * 30, 30)   # cap at 30 pts

    # Sharpe bonus (10 pts)
    sharpe = row.get("sharpe")
    if sharpe is not None and not np.isnan(float(sharpe)):
        score += min(float(sharpe) / 2 * 10, 10)

    return round(score, 2)


def recommend(
    risk_pref: str = "Medium",
    category_pref: str = "",
    top_n: int = 3,
) -> pd.DataFrame:
    df = load_fund_stats()
    df["score"] = df.apply(
        lambda r: score_fund(r, risk_pref, category_pref), axis=1
    )
    result = (
        df[["scheme_code", "scheme_name", "amc", "category",
            "cagr_3y", "sharpe", "max_drawdown_pct", "risk_bucket", "score"]]
        .sort_values("score", ascending=False)
        .head(top_n)
        .reset_index(drop=True)
    )
    return result


def main():
    parser = argparse.ArgumentParser(description="MF Recommender")
    parser.add_argument("--risk",     default="Medium", help="Low / Medium / High")
    parser.add_argument("--category", default="",       help="e.g. 'Large Cap'")
    parser.add_argument("--top",      type=int, default=3, help="Number of recommendations")
    args = parser.parse_args()

    recs = recommend(args.risk, args.category, args.top)
    log.info("Top %d recommendations  (risk=%s, category='%s'):\n%s",
             args.top, args.risk, args.category, recs.to_string(index=False))


if __name__ == "__main__":
    main()
