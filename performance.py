"""
performance.py — Performance Analysis Module
=============================================
Bluestock Mutual Fund Capstone Project

Computes and visualises advanced performance metrics:
  - CAGR (1Y, 3Y, 5Y) bar chart
  - Sharpe Ratio comparison
  - Max Drawdown analysis
  - Risk-Return scatter plot
  - Benchmark comparison (Nifty 50, assumed index proxy)

Charts saved to reports/figures/.

Usage:
    python performance.py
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
        logging.FileHandler("logs/performance.log"),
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


def load_performance(db_path: str = DB_PATH) -> pd.DataFrame:
    """
    Load the performance metrics table from SQLite.

    Parameters
    ----------
    db_path : str
        Path to the SQLite database.

    Returns
    -------
    pd.DataFrame
        Performance metrics with columns: scheme_name, cagr_1yr,
        cagr_3yr, cagr_5yr, sharpe_ratio, max_drawdown, volatility.
    """
    conn = sqlite3.connect(db_path)
    df = pd.read_sql("SELECT * FROM performance", conn)
    conn.close()
    df["label"] = df["scheme_name"].str.replace("_", " ")
    logger.info(f"Loaded performance for {len(df)} schemes")
    return df


def plot_cagr_bars(perf: pd.DataFrame, out_dir: str) -> str:
    """
    Grouped bar chart comparing 1Y, 3Y, and 5Y CAGR per scheme.

    Parameters
    ----------
    perf : pd.DataFrame
        Performance metrics DataFrame.
    out_dir : str
        Output directory for the saved figure.

    Returns
    -------
    str
        File path of saved figure.
    """
    df = perf.dropna(subset=["cagr_1yr"]).sort_values("cagr_1yr", ascending=False)
    x = np.arange(len(df))
    width = 0.25

    fig, ax = plt.subplots(figsize=(13, 6))
    ax.bar(x - width, df["cagr_1yr"] * 100, width, label="1Y CAGR", color=PALETTE[0])
    ax.bar(x, df["cagr_3yr"] * 100, width, label="3Y CAGR", color=PALETTE[1])
    ax.bar(x + width, df["cagr_5yr"] * 100, width, label="5Y CAGR", color=PALETTE[2])

    ax.set_xticks(x)
    ax.set_xticklabels(df["label"], rotation=30, ha="right", fontsize=9)
    ax.set_title("CAGR Comparison (1Y / 3Y / 5Y)", fontsize=14, fontweight="bold")
    ax.set_ylabel("CAGR (%)")
    ax.legend()
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
    ax.axhline(0, color="black", linewidth=0.5)
    plt.tight_layout()

    path = os.path.join(out_dir, "cagr_comparison.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved CAGR chart → {path}")
    return path


def plot_sharpe(perf: pd.DataFrame, out_dir: str) -> str:
    """
    Horizontal bar chart of Sharpe Ratios sorted descending.

    Parameters
    ----------
    perf : pd.DataFrame
        Performance metrics DataFrame.
    out_dir : str
        Output directory for the saved figure.

    Returns
    -------
    str
        File path of saved figure.
    """
    df = perf.dropna(subset=["sharpe_ratio"]).sort_values("sharpe_ratio")
    colors = [PALETTE[2] if v >= 1.0 else PALETTE[7] for v in df["sharpe_ratio"]]

    fig, ax = plt.subplots(figsize=(9, 6))
    bars = ax.barh(df["label"], df["sharpe_ratio"], color=colors, edgecolor="none")
    ax.axvline(1.0, color="green", linestyle="--", linewidth=1, label="Sharpe = 1.0")
    ax.axvline(0.0, color="red", linestyle="--", linewidth=0.8, label="Sharpe = 0")
    ax.set_title("Sharpe Ratio by Scheme (Annualised)", fontsize=14, fontweight="bold")
    ax.set_xlabel("Sharpe Ratio")
    ax.legend(fontsize=9)
    for bar, val in zip(bars, df["sharpe_ratio"]):
        ax.text(bar.get_width() + 0.02, bar.get_y() + bar.get_height() / 2,
                f"{val:.2f}", va="center", fontsize=9)
    plt.tight_layout()

    path = os.path.join(out_dir, "sharpe_ratios.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved Sharpe ratio chart → {path}")
    return path


def plot_max_drawdown(perf: pd.DataFrame, out_dir: str) -> str:
    """
    Bar chart of maximum drawdown (negative = loss from peak).

    Parameters
    ----------
    perf : pd.DataFrame
        Performance metrics DataFrame.
    out_dir : str
        Output directory for the saved figure.

    Returns
    -------
    str
        File path of saved figure.
    """
    df = perf.dropna(subset=["max_drawdown"]).sort_values("max_drawdown")

    fig, ax = plt.subplots(figsize=(11, 6))
    ax.bar(df["label"], df["max_drawdown"] * 100, color=PALETTE[3], edgecolor="none")
    ax.set_title("Maximum Drawdown by Scheme", fontsize=14, fontweight="bold")
    ax.set_ylabel("Max Drawdown (%)")
    ax.set_xticklabels(df["label"], rotation=30, ha="right", fontsize=9)
    ax.axhline(0, color="black", linewidth=0.5)
    ax.yaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f%%"))
    plt.tight_layout()

    path = os.path.join(out_dir, "max_drawdown.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved max drawdown chart → {path}")
    return path


def plot_risk_return(perf: pd.DataFrame, out_dir: str) -> str:
    """
    Scatter plot of annualised volatility (risk) vs 3Y CAGR (return).

    Parameters
    ----------
    perf : pd.DataFrame
        Performance metrics DataFrame.
    out_dir : str
        Output directory for the saved figure.

    Returns
    -------
    str
        File path of saved figure.
    """
    df = perf.dropna(subset=["volatility", "cagr_3yr"])

    fig, ax = plt.subplots(figsize=(9, 7))
    scatter = ax.scatter(
        df["volatility"] * 100,
        df["cagr_3yr"] * 100,
        c=range(len(df)),
        cmap="tab10",
        s=120,
        edgecolors="white",
        linewidths=0.8,
        zorder=3,
    )
    for _, row in df.iterrows():
        ax.annotate(
            row["label"],
            (row["volatility"] * 100, row["cagr_3yr"] * 100),
            textcoords="offset points", xytext=(8, 4), fontsize=8,
        )
    ax.set_title("Risk-Return Scatter (3Y CAGR vs Volatility)", fontsize=14, fontweight="bold")
    ax.set_xlabel("Annualised Volatility (%)")
    ax.set_ylabel("3Y CAGR (%)")
    ax.axhline(0, color="gray", linewidth=0.5, linestyle="--")
    plt.tight_layout()

    path = os.path.join(out_dir, "risk_return_scatter.png")
    fig.savefig(path)
    plt.close(fig)
    logger.info(f"Saved risk-return scatter → {path}")
    return path


def run_performance_analysis(db_path: str = DB_PATH) -> None:
    """
    Execute the full performance analysis pipeline.

    Loads metrics, generates all four charts (CAGR, Sharpe, Max Drawdown,
    Risk-Return), and prints a formatted performance table.

    Parameters
    ----------
    db_path : str
        Path to the SQLite database.
    """
    os.makedirs(FIGURES_DIR, exist_ok=True)
    perf = load_performance(db_path)

    plot_cagr_bars(perf, FIGURES_DIR)
    plot_sharpe(perf, FIGURES_DIR)
    plot_max_drawdown(perf, FIGURES_DIR)
    plot_risk_return(perf, FIGURES_DIR)

    display = perf[["label", "cagr_1yr", "cagr_3yr", "cagr_5yr", "sharpe_ratio", "max_drawdown", "volatility"]].copy()
    for col in ["cagr_1yr", "cagr_3yr", "cagr_5yr", "volatility"]:
        display[col] = (display[col] * 100).round(2).astype(str) + "%"
    display["max_drawdown"] = (display["max_drawdown"] * 100).round(2).astype(str) + "%"
    display["sharpe_ratio"] = display["sharpe_ratio"].round(2)
    logger.info(f"\n{display.to_string(index=False)}")


if __name__ == "__main__":
    logger.info("=== PERFORMANCE ANALYSIS STARTED ===")
    run_performance_analysis()
    logger.info("=== PERFORMANCE ANALYSIS COMPLETE ===")
