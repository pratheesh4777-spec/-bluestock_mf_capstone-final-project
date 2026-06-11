"""
extract.py — Data Extraction Module
=====================================
Bluestock Mutual Fund Capstone Project

Fetches historical Mutual Fund NAV data from the AMFI India API
and saves raw JSON/CSV files to the data/raw/ directory.

Usage:
    python extract.py
"""

import os
import time
import logging
import requests
import pandas as pd
from datetime import datetime, timedelta

# ── Logging setup ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/extract.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────
AMFI_NAV_URL = "https://api.mfapi.in/mf/{scheme_code}"
RAW_DIR = "data/raw"

SCHEME_CODES = {
    "HDFC_Top_100": 119598,
    "SBI_Bluechip": 119533,
    "Axis_Midcap": 120843,
    "Mirae_Large_Cap": 118834,
    "Parag_Parikh_Flexi": 122639,
    "ICICI_Balanced_Adv": 120251,
    "Nippon_Small_Cap": 118778,
    "Kotak_Emerging_Equity": 120177,
}


def fetch_nav(scheme_name: str, scheme_code: int) -> pd.DataFrame:
    """
    Fetch historical NAV data for a single mutual fund scheme.

    Parameters
    ----------
    scheme_name : str
        Human-readable name for the scheme (used as file label).
    scheme_code : int
        AMFI scheme code used in the mfapi.in endpoint.

    Returns
    -------
    pd.DataFrame
        DataFrame with columns [date, nav, scheme_name].
        Returns empty DataFrame on failure.
    """
    url = AMFI_NAV_URL.format(scheme_code=scheme_code)
    logger.info(f"Fetching NAV for {scheme_name} (code={scheme_code})")

    try:
        response = requests.get(url, timeout=15)
        response.raise_for_status()
        data = response.json()

        records = data.get("data", [])
        df = pd.DataFrame(records)
        df.columns = ["date", "nav"]
        df["scheme_name"] = scheme_name
        df["scheme_code"] = scheme_code
        df["date"] = pd.to_datetime(df["date"], format="%d-%m-%Y")
        df["nav"] = pd.to_numeric(df["nav"], errors="coerce")
        df.sort_values("date", inplace=True)
        df.reset_index(drop=True, inplace=True)
        logger.info(f"  → {len(df)} records fetched")
        return df

    except requests.exceptions.RequestException as exc:
        logger.error(f"Request failed for {scheme_name}: {exc}")
        return pd.DataFrame()
    except (KeyError, ValueError) as exc:
        logger.error(f"Parse error for {scheme_name}: {exc}")
        return pd.DataFrame()


def save_raw(df: pd.DataFrame, scheme_name: str) -> str:
    """
    Persist a raw NAV DataFrame to CSV in the data/raw/ directory.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame returned by fetch_nav().
    scheme_name : str
        Used to construct the output filename.

    Returns
    -------
    str
        Absolute path to the saved file.
    """
    os.makedirs(RAW_DIR, exist_ok=True)
    filename = f"{scheme_name.replace(' ', '_')}_raw.csv"
    filepath = os.path.join(RAW_DIR, filename)
    df.to_csv(filepath, index=False)
    logger.info(f"Saved raw data → {filepath}")
    return filepath


def extract_all() -> pd.DataFrame:
    """
    Extract NAV data for all configured scheme codes.

    Iterates over SCHEME_CODES, calls fetch_nav() for each,
    saves individual CSVs, then concatenates into a single
    combined DataFrame saved as data/raw/all_schemes_raw.csv.

    Returns
    -------
    pd.DataFrame
        Combined DataFrame with all schemes.
    """
    all_dfs = []
    for name, code in SCHEME_CODES.items():
        df = fetch_nav(name, code)
        if not df.empty:
            save_raw(df, name)
            all_dfs.append(df)
        time.sleep(0.5)  # polite rate-limiting

    if not all_dfs:
        logger.error("No data extracted. Check network or scheme codes.")
        return pd.DataFrame()

    combined = pd.concat(all_dfs, ignore_index=True)
    combined_path = os.path.join(RAW_DIR, "all_schemes_raw.csv")
    combined.to_csv(combined_path, index=False)
    logger.info(f"Combined raw data saved → {combined_path} ({len(combined)} rows)")
    return combined


if __name__ == "__main__":
    logger.info("=== EXTRACTION STARTED ===")
    result = extract_all()
    logger.info(f"=== EXTRACTION COMPLETE: {len(result)} total rows ===")
