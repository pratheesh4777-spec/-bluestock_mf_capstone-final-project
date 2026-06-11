"""
Bluestock MF Capstone — Compute Performance Metrics
=====================================================
Reads NAV history from the SQLite DB and outputs a clean metrics CSV.
Called from the D4 performance notebook, but can also run standalone.

Metrics computed:
  - CAGR (1Y, 3Y, 5Y)   → annualised using trading days (252)
  - Sharpe Ratio         → (mean_daily_return - rf) / std_daily_return * sqrt(252)
  - Sortino Ratio        → uses downside deviation only
  - Beta                 → against synthetic Nifty 50 proxy
  - Alpha                → Jensen's alpha
  - Max Drawdown         → peak-to-trough in pct
  - VaR 95%/99%          → historical simulation
  - CVaR 95%             → conditional VaR (Expected Shortfall)
  - Calmar Ratio         → CAGR / |Max Drawdown|
"""

import logging
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

BASE_DIR    = Path(__file__).resolve().parent.parent
DB_PATH     = BASE_DIR / "data" / "db" / "bluestock_mf.db"
PROC_DIR    = BASE_DIR / "data" / "processed"
PROC_DIR.mkdir(parents=True, exist_ok=True)

TRADING_DAYS = 252
RISK_FREE_ANNUAL = 0.065          # 6.5% p.a. (approximate Indian T-bill rate)
RISK_FREE_DAILY  = (1 + RISK_FREE_ANNUAL) ** (1 / TRADING_DAYS) - 1


def load_nav(con: sqlite3.Connection) -> pd.DataFrame:
    query = """
        SELECT n.scheme_code, f.scheme_name, f.amc, f.category,
               n.date, n.nav_inr
          FROM nav_history n
          JOIN fund_master f USING (scheme_code)
         ORDER BY scheme_code, date
    """
    df = pd.read_sql(query, con, parse_dates=["date"])
    return df


def cagr(nav_series: pd.Series, years: float) -> float:
    """CAGR over the last `years` calendar years using trading-day count."""
    n_days = int(years * TRADING_DAYS)
    if len(nav_series) < n_days:
        return np.nan
    start  = nav_series.iloc[-n_days]
    end    = nav_series.iloc[-1]
    return (end / start) ** (TRADING_DAYS / n_days) - 1


def max_drawdown(nav_series: pd.Series) -> float:
    roll_max = nav_series.cummax()
    dd       = (nav_series - roll_max) / roll_max
    return float(dd.min())


def compute_fund_metrics(grp: pd.DataFrame, nifty_returns: pd.Series) -> dict:
    nav    = grp.set_index("date")["nav_inr"].sort_index()
    rets   = nav.pct_change().dropna()
    if rets.empty:
        return {}

    excess  = rets - RISK_FREE_DAILY
    std     = rets.std()
    downside_std = rets[rets < RISK_FREE_DAILY].std()

    sharpe  = excess.mean() / std * np.sqrt(TRADING_DAYS) if std > 0 else np.nan
    sortino = excess.mean() / downside_std * np.sqrt(TRADING_DAYS) if downside_std > 0 else np.nan

    # Align with Nifty proxy for Beta/Alpha
    aligned = pd.concat([rets, nifty_returns], axis=1, join="inner")
    aligned.columns = ["fund", "market"]
    if len(aligned) > 30:
        cov   = aligned.cov().iloc[0, 1]
        var_m = aligned["market"].var()
        beta  = cov / var_m if var_m > 0 else np.nan
        alpha = (rets.mean() - RISK_FREE_DAILY) - beta * (nifty_returns.mean() - RISK_FREE_DAILY)
        alpha_annual = alpha * TRADING_DAYS
    else:
        beta = alpha_annual = np.nan

    mdd     = max_drawdown(nav)
    c1y     = cagr(nav, 1)
    c3y     = cagr(nav, 3)
    c5y     = cagr(nav, 5)

    var95   = float(np.percentile(rets, 5))
    var99   = float(np.percentile(rets, 1))
    cvar95  = float(rets[rets <= var95].mean())
    calmar  = c3y / abs(mdd) if mdd != 0 and not np.isnan(c3y) else np.nan

    return {
        "cagr_1y":        round(c1y  * 100, 2) if not np.isnan(c1y)  else None,
        "cagr_3y":        round(c3y  * 100, 2) if not np.isnan(c3y)  else None,
        "cagr_5y":        round(c5y  * 100, 2) if not np.isnan(c5y)  else None,
        "sharpe":         round(sharpe, 4)        if not np.isnan(sharpe) else None,
        "sortino":        round(sortino, 4)       if not np.isnan(sortino) else None,
        "beta":           round(beta, 4)          if not np.isnan(beta) else None,
        "alpha_annual_pct": round(alpha_annual * 100, 4) if not np.isnan(alpha_annual) else None,
        "max_drawdown_pct": round(mdd * 100, 2),
        "var_95_pct":     round(var95 * 100, 4),
        "var_99_pct":     round(var99 * 100, 4),
        "cvar_95_pct":    round(cvar95 * 100, 4),
        "calmar_ratio":   round(calmar, 4)        if not np.isnan(calmar) else None,
        "total_records":  len(nav),
    }


def build_nifty_proxy(nav_df: pd.DataFrame) -> pd.Series:
    """
    Create a synthetic 'market index' by equal-weighting all fund NAVs.
    In a live scenario replace with actual Nifty 50 TRI data.
    """
    pivot   = nav_df.pivot_table(index="date", columns="scheme_code", values="nav_inr")
    pivot   = pivot.ffill()
    norm    = pivot / pivot.iloc[0]
    proxy   = norm.mean(axis=1)
    return proxy.pct_change().dropna()


def main():
    con    = sqlite3.connect(DB_PATH)
    nav_df = load_nav(con)
    con.close()

    nifty_proxy = build_nifty_proxy(nav_df)
    nav_df["date"] = pd.to_datetime(nav_df["date"])

    rows = []
    for (code, name, amc, cat), grp in nav_df.groupby(
        ["scheme_code", "scheme_name", "amc", "category"]
    ):
        metrics = compute_fund_metrics(grp, nifty_proxy)
        if metrics:
            rows.append({
                "scheme_code": code,
                "scheme_name": name,
                "amc":         amc,
                "category":    cat,
                **metrics
            })

    metrics_df = pd.DataFrame(rows)
    out_path   = PROC_DIR / "performance_metrics.csv"
    metrics_df.to_csv(out_path, index=False)
    log.info("Saved metrics → %s", out_path)
    log.info("Performance summary:\n%s", metrics_df.to_string(index=False))
    return metrics_df


if __name__ == "__main__":
    main()
