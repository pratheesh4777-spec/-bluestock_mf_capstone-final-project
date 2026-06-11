"""
load.py — Data Loading Module
==============================
Bluestock Mutual Fund Capstone Project

Loads the processed NAV CSV into a SQLite database (bluestock_mf.db)
with separate tables for NAV data, scheme metadata, and performance metrics.

Usage:
    python load.py
"""

import os
import logging
import sqlite3
import pandas as pd

# ── Logging setup ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/load.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────
PROCESSED_PATH = "data/processed/all_schemes_processed.csv"
DB_PATH = "data/bluestock_mf.db"


def get_connection(db_path: str = DB_PATH) -> sqlite3.Connection:
    """
    Create and return a SQLite connection.

    Parameters
    ----------
    db_path : str
        Path to the SQLite database file.

    Returns
    -------
    sqlite3.Connection
        Open database connection.
    """
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    logger.info(f"Connected to database: {db_path}")
    return conn


def create_schema(conn: sqlite3.Connection) -> None:
    """
    Create database tables if they do not exist.

    Tables created:
        - nav_data      : daily NAV and return columns
        - scheme_meta   : scheme-level metadata (category, code)
        - performance   : aggregated performance metrics per scheme

    Parameters
    ----------
    conn : sqlite3.Connection
        Active SQLite connection.
    """
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS nav_data (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            date          TEXT    NOT NULL,
            nav           REAL    NOT NULL,
            scheme_name   TEXT    NOT NULL,
            scheme_code   INTEGER,
            daily_return  REAL,
            monthly_return REAL,
            annual_return  REAL,
            rolling_vol_30 REAL,
            rolling_vol_90 REAL,
            category       TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS scheme_meta (
            scheme_name   TEXT PRIMARY KEY,
            scheme_code   INTEGER,
            category      TEXT,
            inception_date TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS performance (
            scheme_name   TEXT    PRIMARY KEY,
            cagr_1yr      REAL,
            cagr_3yr      REAL,
            cagr_5yr      REAL,
            sharpe_ratio  REAL,
            max_drawdown  REAL,
            volatility    REAL
        )
    """)

    conn.commit()
    logger.info("Schema created / verified")


def load_nav_data(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """
    Insert processed NAV records into the nav_data table.

    Replaces existing data on each run (truncate-and-reload pattern).

    Parameters
    ----------
    df : pd.DataFrame
        Processed NAV DataFrame.
    conn : sqlite3.Connection
        Active SQLite connection.
    """
    nav_cols = [
        "date", "nav", "scheme_name", "scheme_code",
        "daily_return", "monthly_return", "annual_return",
        "rolling_vol_30", "rolling_vol_90", "category",
    ]
    nav_df = df[[c for c in nav_cols if c in df.columns]].copy()
    nav_df["date"] = nav_df["date"].astype(str)

    conn.execute("DELETE FROM nav_data")
    nav_df.to_sql("nav_data", conn, if_exists="append", index=False)
    conn.commit()
    logger.info(f"Loaded {len(nav_df)} rows into nav_data")


def load_scheme_meta(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """
    Populate the scheme_meta table from the processed DataFrame.

    Parameters
    ----------
    df : pd.DataFrame
        Processed NAV DataFrame.
    conn : sqlite3.Connection
        Active SQLite connection.
    """
    meta = (
        df.groupby("scheme_name")
        .agg(
            scheme_code=("scheme_code", "first"),
            category=("category", "first"),
            inception_date=("date", "min"),
        )
        .reset_index()
    )
    meta["inception_date"] = meta["inception_date"].astype(str)

    conn.execute("DELETE FROM scheme_meta")
    meta.to_sql("scheme_meta", conn, if_exists="append", index=False)
    conn.commit()
    logger.info(f"Loaded {len(meta)} schemes into scheme_meta")


def compute_performance_metrics(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculate per-scheme performance metrics and return as DataFrame.

    Metrics computed:
        - CAGR (1-year, 3-year, 5-year)
        - Sharpe Ratio (annualised, risk-free rate = 6.5%)
        - Max Drawdown
        - Annualised Volatility

    Parameters
    ----------
    df : pd.DataFrame
        Processed NAV DataFrame with daily_return column.

    Returns
    -------
    pd.DataFrame
        One row per scheme with performance columns.
    """
    risk_free_daily = 0.065 / 252
    records = []

    for scheme, grp in df.groupby("scheme_name"):
        grp = grp.sort_values("date").dropna(subset=["nav"])
        nav = grp["nav"]
        dr = grp["daily_return"].dropna()

        def cagr(years):
            days = int(years * 252)
            if len(nav) < days + 1:
                return None
            start = nav.iloc[-days - 1]
            end = nav.iloc[-1]
            return (end / start) ** (1 / years) - 1

        excess = dr - risk_free_daily
        sharpe = (excess.mean() / dr.std()) * (252 ** 0.5) if dr.std() > 0 else None

        rolling_max = nav.cummax()
        drawdown = (nav - rolling_max) / rolling_max
        max_dd = drawdown.min()

        records.append({
            "scheme_name": scheme,
            "cagr_1yr": cagr(1),
            "cagr_3yr": cagr(3),
            "cagr_5yr": cagr(5),
            "sharpe_ratio": sharpe,
            "max_drawdown": max_dd,
            "volatility": dr.std() * (252 ** 0.5),
        })

    return pd.DataFrame(records)


def load_performance(df: pd.DataFrame, conn: sqlite3.Connection) -> None:
    """
    Compute and load performance metrics into the performance table.

    Parameters
    ----------
    df : pd.DataFrame
        Processed NAV DataFrame.
    conn : sqlite3.Connection
        Active SQLite connection.
    """
    perf = compute_performance_metrics(df)
    conn.execute("DELETE FROM performance")
    perf.to_sql("performance", conn, if_exists="append", index=False)
    conn.commit()
    logger.info(f"Loaded performance metrics for {len(perf)} schemes")


def load_all(processed_path: str = PROCESSED_PATH) -> None:
    """
    Run the full load pipeline: connect → schema → nav_data → meta → performance.

    Parameters
    ----------
    processed_path : str
        Path to the processed CSV produced by transform.py.
    """
    logger.info(f"Loading data from {processed_path}")
    df = pd.read_csv(processed_path, parse_dates=["date"])

    conn = get_connection()
    create_schema(conn)
    load_nav_data(df, conn)
    load_scheme_meta(df, conn)
    load_performance(df, conn)
    conn.close()
    logger.info(f"All data loaded into {DB_PATH}")


if __name__ == "__main__":
    logger.info("=== LOAD STARTED ===")
    load_all()
    logger.info("=== LOAD COMPLETE ===")
