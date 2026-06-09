-- ╔═══════════════════════════════════════════════════════╗
-- ║  Bluestock MF Capstone — Analytical SQL Queries      ║
-- ╚═══════════════════════════════════════════════════════╝

-- ── Q1: Latest NAV for every fund ──────────────────────────
SELECT f.scheme_name,
       f.amc,
       f.category,
       n.date        AS latest_date,
       n.nav_inr     AS latest_nav_inr
  FROM fund_master f
  JOIN nav_history  n ON n.scheme_code = f.scheme_code
 WHERE n.date = (
       SELECT MAX(date) FROM nav_history WHERE scheme_code = f.scheme_code
 )
 ORDER BY f.amc, f.scheme_name;

-- ── Q2: Best 1-year return by fund ─────────────────────────
WITH ranked AS (
    SELECT scheme_code,
           date,
           nav_inr,
           LAG(nav_inr, 252) OVER (PARTITION BY scheme_code ORDER BY date) AS nav_1y_ago
      FROM nav_history
)
SELECT f.scheme_name,
       f.category,
       r.date,
       ROUND((r.nav_inr / r.nav_1y_ago - 1) * 100, 2) AS return_1y_pct
  FROM ranked r
  JOIN fund_master f USING (scheme_code)
 WHERE r.nav_1y_ago IS NOT NULL
   AND r.date = (SELECT MAX(date) FROM nav_history WHERE scheme_code = r.scheme_code)
 ORDER BY return_1y_pct DESC;

-- ── Q3: Monthly average NAV (time-series aggregation) ──────
SELECT f.scheme_name,
       STRFTIME('%Y-%m', n.date) AS year_month,
       ROUND(AVG(n.nav_inr), 4)  AS avg_nav_inr
  FROM nav_history n
  JOIN fund_master f USING (scheme_code)
 GROUP BY f.scheme_name, year_month
 ORDER BY f.scheme_name, year_month;

-- ── Q4: Funds with worst max drawdown ──────────────────────
SELECT f.scheme_name,
       f.category,
       pm.max_drawdown_pct
  FROM performance_metrics pm
  JOIN fund_master f USING (scheme_code)
 ORDER BY pm.max_drawdown_pct ASC
 LIMIT 5;

-- ── Q5: Sharpe league table ─────────────────────────────────
SELECT f.scheme_name,
       f.amc,
       f.category,
       pm.sharpe,
       pm.cagr_3y_pct,
       pm.max_drawdown_pct
  FROM performance_metrics pm
  JOIN fund_master f USING (scheme_code)
 ORDER BY pm.sharpe DESC;

-- ── Q6: Category-level summary stats ───────────────────────
SELECT f.category,
       COUNT(*)                        AS num_funds,
       ROUND(AVG(pm.cagr_3y_pct), 2)  AS avg_cagr_3y_pct,
       ROUND(AVG(pm.sharpe), 3)        AS avg_sharpe,
       ROUND(AVG(pm.max_drawdown_pct), 2) AS avg_max_dd_pct
  FROM performance_metrics pm
  JOIN fund_master f USING (scheme_code)
 GROUP BY f.category
 ORDER BY avg_cagr_3y_pct DESC;

-- ── Q7: Count of NAV records per fund ──────────────────────
SELECT f.scheme_name,
       COUNT(*) AS nav_records,
       MIN(n.date) AS first_date,
       MAX(n.date) AS last_date
  FROM nav_history n
  JOIN fund_master f USING (scheme_code)
 GROUP BY f.scheme_code
 ORDER BY nav_records DESC;

-- ── Q8: Rolling 30-day volatility (annualised) ─────────────
-- Note: SQLite window functions require SQLite ≥ 3.25
SELECT f.scheme_name,
       n.date,
       ROUND(
           SQRT(AVG(n.daily_return * n.daily_return)
                OVER (PARTITION BY n.scheme_code
                      ORDER BY n.date
                      ROWS BETWEEN 29 PRECEDING AND CURRENT ROW))
           * SQRT(252) * 100,
           2
       ) AS rolling_30d_vol_ann_pct
  FROM nav_history n
  JOIN fund_master f USING (scheme_code)
 WHERE n.daily_return IS NOT NULL
 ORDER BY f.scheme_name, n.date;
