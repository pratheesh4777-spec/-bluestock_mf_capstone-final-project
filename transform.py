"""
transform.py — Data Transformation Module
==========================================
Bluestock Mutual Fund Capstone Project

Cleans and enriches raw NAV data:
  - Removes duplicates and nulls
  - Fills missing dates (forward-fill)
  - Computes daily, monthly, and annual returns
  - Tags fund category (Large Cap, Mid Cap, etc.)
  - Outputs cleaned CSV to data/processed/

Usage:
    python transform.py
"""

import os
import logging
import numpy as np
import pandas as pd

# ── Logging setup ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/transform.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────
RAW_PATH = "data/raw/all_schemes_raw.csv"
PROCESSED_DIR = "data/processed"

CATEGORY_MAP = {
    "HDFC_Top_100": "Large Cap",
    "SBI_Bluechip": "Large Cap",
    "Axis_Midcap": "Mid Cap",
    "Mirae_Large_Cap": "Large Cap",
    "Parag_Parikh_Flexi": "Flexi Cap",
    "ICICI_Balanced_Adv": "Hybrid",
    "Nippon_Small_Cap": "Small Cap",
    "Kotak_Emerging_Equity": "Mid Cap",
}


def load_raw(path: str = RAW_PATH) -> pd.DataFrame:
    """
    Load raw NAV CSV into a DataFrame.

    Parameters
    ----------
    path : str
        Path to the raw combined CSV file.

    Returns
    -------
    pd.DataFrame
        Loaded DataFrame with date parsed as datetime.
    """
    logger.info(f"Loading raw data from {path}")
    df = pd.read_csv(path, parse_dates=["date"])
    logger.info(f"  → {len(df)} rows, {df['scheme_name'].nunique()} schemes")
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    """
    Remove duplicates, handle nulls, and fill missing trading dates.

    Parameters
    ----------
    df : pd.DataFrame
        Raw NAV DataFrame.

    Returns
    -------
    pd.DataFrame
        Cleaned DataFrame with no duplicate (date, scheme_name) pairs.
    """
    initial = len(df)
    df.drop_duplicates(subset=["date", "scheme_name"], inplace=True)
    df.dropna(subset=["nav", "date"], inplace=True)
    logger.info(f"Cleaned: {initial} → {len(df)} rows (removed {initial - len(df)} bad rows)")
    return df


def fill_missing_dates(df: pd.DataFrame) -> pd.DataFrame:
    """
    Forward-fill NAV values for weekends/holidays using a continuous date index.

    Parameters
    ----------
    df : pd.DataFrame
        Cleaned NAV DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with a complete daily date range per scheme, NAV forward-filled.
    """
    logger.info("Forward-filling missing dates per scheme")
    filled_parts = []

    for scheme, grp in df.groupby("scheme_name"):
        grp = grp.set_index("date").sort_index()
        full_range = pd.date_range(grp.index.min(), grp.index.max(), freq="D")
        grp = grp.reindex(full_range)
        grp["nav"] = grp["nav"].ffill()
        grp["scheme_name"] = scheme
        grp.index.name = "date"
        grp.reset_index(inplace=True)
        filled_parts.append(grp)

    result = pd.concat(filled_parts, ignore_index=True)
    logger.info(f"After date-fill: {len(result)} rows")
    return result


def add_returns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute daily, monthly (22-day), and annual (252-day) percentage returns.

    Parameters
    ----------
    df : pd.DataFrame
        Date-filled NAV DataFrame.

    Returns
    -------
    pd.DataFrame
        DataFrame with added columns: daily_return, monthly_return, annual_return.
    """
    logger.info("Computing returns")
    df.sort_values(["scheme_name", "date"], inplace=True)

    df["daily_return"] = df.groupby("scheme_name")["nav"].pct_change()
    df["monthly_return"] = df.groupby("scheme_name")["nav"].pct_change(periods=22)
    df["annual_return"] = df.groupby("scheme_name")["nav"].pct_change(periods=252)
    return df


def add_category(df: pd.DataFrame) -> pd.DataFrame:
    """
    Map each scheme to its fund category (Large Cap, Mid Cap, etc.).

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame with scheme_name column.

    Returns
    -------
    pd.DataFrame
        DataFrame with added 'category' column.
    """
    df["category"] = df["scheme_name"].map(CATEGORY_MAP).fillna("Other")
    return df


def add_rolling_stats(df: pd.DataFrame) -> pd.DataFrame:
    """
    Add 30-day and 90-day rolling volatility (std of daily returns).

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame with daily_return column.

    Returns
    -------
    pd.DataFrame
        DataFrame with rolling_vol_30 and rolling_vol_90 columns.
    """
    logger.info("Computing rolling volatility")
    df["rolling_vol_30"] = (
        df.groupby("scheme_name")["daily_return"]
        .transform(lambda x: x.rolling(30).std())
    )
    df["rolling_vol_90"] = (
        df.groupby("scheme_name")["daily_return"]
        .transform(lambda x: x.rolling(90).std())
    )
    return df


def transform_all(raw_path: str = RAW_PATH) -> pd.DataFrame:
    """
    Run the full transformation pipeline.

    Steps: load → clean → fill dates → add returns → add category → rolling stats → save.

    Parameters
    ----------
    raw_path : str
        Path to raw CSV (default: data/raw/all_schemes_raw.csv).

    Returns
    -------
    pd.DataFrame
        Fully processed DataFrame saved to data/processed/all_schemes_processed.csv.
    """
    df = load_raw(raw_path)
    df = clean(df)
    df = fill_missing_dates(df)
    df = add_returns(df)
    df = add_category(df)
    df = add_rolling_stats(df)

    os.makedirs(PROCESSED_DIR, exist_ok=True)
    out_path = os.path.join(PROCESSED_DIR, "all_schemes_processed.csv")
    df.to_csv(out_path, index=False)
    logger.info(f"Processed data saved → {out_path} ({len(df)} rows)")
    return df


if __name__ == "__main__":
    logger.info("=== TRANSFORMATION STARTED ===")
    result = transform_all()
    logger.info(f"=== TRANSFORMATION COMPLETE: {len(result)} rows ===")
