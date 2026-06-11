"""
eda.py — Exploratory Data Analysis Module
==========================================
Bluestock Mutual Fund Capstone Project

Generates EDA charts and summary statistics from processed NAV data:
  - NAV trend lines per scheme
  - Return distribution histograms
  - Correlation heatmap
  - Category-level box plots
  - Rolling volatility comparison

All charts saved to reports/figures/.

Usage:
    python eda.py
"""

import os
import logging
import sqlite3
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import seaborn as sns

# ── Logging setup ──────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler("logs/eda.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────
DB_PATH = "data/bluestock_mf.db"
FIGURES_DIR = "reports/figures"

PALETTE = sns.color_palette("tab10", 8)
sns.set_theme(style="whitegrid", palette=PALETTE)
plt.rcParams["figure.dpi"] = 150


def load_data(db_path: str = DB_PATH) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Load nav_data and performance tables from the SQLite database.

    Parameters
    ----------
    db_path : str
        Path to the SQLite database file.

    Returns
    -------
    tuple[pd.DataFrame, pd.DataFrame]
        (nav_df, perf_df) where nav_df contains daily records
        and perf_df contains per-scheme performance metrics.
    """
    conn = sqlite3.connect(db_path)
    nav_df = pd.read_sql("SELECT * FROM nav_data", conn, parse_dates=["date"])
    perf_df = pd.read_sql("SELECT * FROM performance", conn)
    conn.close()
    logger.info(f"Loaded {len(nav_df)} NAV rows and {len(perf_df)} performance rows")
    return nav_df, perf_df


def plot_nav_trends(nav_df: pd.DataFrame, out_dir: str) -> str:
    """
    Line chart of NAV over time for all schemes (last 5 years, indexed to 100).

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame from the database.
    out_dir : str
        Directory to save the figure.

    Returns
    -------
    str
        File path of the saved figure.
    """
    cutoff = nav_df["date"].max() - pd.DateOffset(years=5)
    df = nav_df[nav_df["date"] >= cutoff].copy()

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, (scheme, grp) in enumerate(df.groupby("scheme_name")):
        base = grp.sort_values("date")["nav"].iloc[0]
        ax.plot(grp["date"], grp["nav"] / base * 100,
                label=scheme.replace("_", " "), color=PALETTE[i % len(PALETTE)])

    ax.set_title("NAV Growth (5-Year, Indexed to 100)", fontsize=14, fontweight="bold")
    ax.set_xlabel("Date")
    ax.set_ylabel("Indexed NAV")
    ax.legend(fontsize=8, loc="upper left")
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.0f"))
    plt.tight_layout()

    path = os.path.join(out_dir, "nav_trends.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved NAV trend chart → {path}")
    return path


def plot_return_distribution(nav_df: pd.DataFrame, out_dir: str) -> str:
    """
    Histogram of daily returns for each scheme, displayed on a shared figure.

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame (must have daily_return column).
    out_dir : str
        Directory to save the figure.

    Returns
    -------
    str
        File path of the saved figure.
    """
    fig, axes = plt.subplots(2, 4, figsize=(16, 8), sharey=False)
    axes = axes.flatten()

    for i, (scheme, grp) in enumerate(nav_df.groupby("scheme_name")):
        returns = grp["daily_return"].dropna() * 100
        axes[i].hist(returns, bins=80, color=PALETTE[i % len(PALETTE)], alpha=0.75, edgecolor="none")
        axes[i].axvline(returns.mean(), color="red", linestyle="--", linewidth=1, label="Mean")
        axes[i].set_title(scheme.replace("_", " "), fontsize=9)
        axes[i].set_xlabel("Daily Return (%)", fontsize=8)

    fig.suptitle("Daily Return Distribution by Scheme", fontsize=14, fontweight="bold")
    plt.tight_layout()
    path = os.path.join(out_dir, "return_distributions.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved return distribution chart → {path}")
    return path


def plot_correlation_heatmap(nav_df: pd.DataFrame, out_dir: str) -> str:
    """
    Heatmap of daily return correlations across schemes.

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame.
    out_dir : str
        Directory to save the figure.

    Returns
    -------
    str
        File path of the saved figure.
    """
    pivot = nav_df.pivot_table(index="date", columns="scheme_name", values="daily_return")
    corr = pivot.corr()
    labels = [c.replace("_", " ") for c in corr.columns]

    fig, ax = plt.subplots(figsize=(10, 8))
    mask = np.triu(np.ones_like(corr, dtype=bool))
    sns.heatmap(
        corr, mask=mask, annot=True, fmt=".2f", cmap="coolwarm",
        center=0, ax=ax, xticklabels=labels, yticklabels=labels,
        linewidths=0.5, annot_kws={"size": 8},
    )
    ax.set_title("Daily Return Correlation Matrix", fontsize=14, fontweight="bold")
    ax.set_xticklabels(ax.get_xticklabels(), rotation=45, ha="right", fontsize=8)
    ax.set_yticklabels(ax.get_yticklabels(), fontsize=8)
    plt.tight_layout()

    path = os.path.join(out_dir, "correlation_heatmap.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved correlation heatmap → {path}")
    return path


def plot_category_returns(nav_df: pd.DataFrame, out_dir: str) -> str:
    """
    Box plot of monthly returns grouped by fund category.

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame (must have category and monthly_return columns).
    out_dir : str
        Directory to save the figure.

    Returns
    -------
    str
        File path of the saved figure.
    """
    df = nav_df.dropna(subset=["monthly_return", "category"]).copy()
    df["monthly_return_pct"] = df["monthly_return"] * 100

    fig, ax = plt.subplots(figsize=(10, 6))
    order = df.groupby("category")["monthly_return_pct"].median().sort_values(ascending=False).index
    sns.boxplot(data=df, x="category", y="monthly_return_pct", order=order, palette="Set2", ax=ax)
    ax.axhline(0, color="red", linestyle="--", linewidth=0.8)
    ax.set_title("Monthly Returns by Fund Category", fontsize=14, fontweight="bold")
    ax.set_xlabel("Fund Category")
    ax.set_ylabel("Monthly Return (%)")
    plt.tight_layout()

    path = os.path.join(out_dir, "category_returns.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved category return box plot → {path}")
    return path


def plot_rolling_volatility(nav_df: pd.DataFrame, out_dir: str) -> str:
    """
    Line chart of 90-day rolling annualised volatility per scheme.

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame (must have rolling_vol_90 column).
    out_dir : str
        Directory to save the figure.

    Returns
    -------
    str
        File path of the saved figure.
    """
    cutoff = nav_df["date"].max() - pd.DateOffset(years=3)
    df = nav_df[nav_df["date"] >= cutoff].dropna(subset=["rolling_vol_90"])

    fig, ax = plt.subplots(figsize=(12, 6))
    for i, (scheme, grp) in enumerate(df.groupby("scheme_name")):
        ax.plot(
            grp["date"], grp["rolling_vol_90"] * np.sqrt(252) * 100,
            label=scheme.replace("_", " "), color=PALETTE[i % len(PALETTE)], alpha=0.85,
        )
    ax.set_title("90-Day Rolling Annualised Volatility (3-Year)", fontsize=14, fontweight="bold")
    ax.set_xlabel("Date")
    ax.set_ylabel("Volatility (%)")
    ax.legend(fontsize=8)
    plt.tight_layout()

    path = os.path.join(out_dir, "rolling_volatility.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved rolling volatility chart → {path}")
    return path


def print_summary_stats(nav_df: pd.DataFrame, perf_df: pd.DataFrame) -> None:
    """
    Print scheme-level summary statistics to the console and log.

    Parameters
    ----------
    nav_df : pd.DataFrame
        Full NAV DataFrame.
    perf_df : pd.DataFrame
        Performance metrics DataFrame.
    """
    logger.info("\n=== SUMMARY STATISTICS ===")
    stats = (
        nav_df.groupby("scheme_name")["daily_return"]
        .agg(["count", "mean", "std", "min", "max"])
        .rename(columns={"count": "days", "mean": "avg_daily_ret", "std": "daily_vol"})
    )
    stats["avg_daily_ret"] = (stats["avg_daily_ret"] * 100).round(4)
    stats["daily_vol"] = (stats["daily_vol"] * 100).round(4)
    logger.info(f"\n{stats.to_string()}")
    logger.info(f"\nPerformance Metrics:\n{perf_df.to_string(index=False)}")


def run_eda(db_path: str = DB_PATH) -> None:
    """
    Execute the full EDA pipeline: load data, generate all charts, print summary.

    Parameters
    ----------
    db_path : str
        Path to the SQLite database.
    """
    os.makedirs(FIGURES_DIR, exist_ok=True)
    nav_df, perf_df = load_data(db_path)

    plot_nav_trends(nav_df, FIGURES_DIR)
    plot_return_distribution(nav_df, FIGURES_DIR)
    plot_correlation_heatmap(nav_df, FIGURES_DIR)
    plot_category_returns(nav_df, FIGURES_DIR)
    plot_rolling_volatility(nav_df, FIGURES_DIR)
    print_summary_stats(nav_df, perf_df)


if __name__ == "__main__":
    logger.info("=== EDA STARTED ===")
    run_eda()
    logger.info("=== EDA COMPLETE ===")
