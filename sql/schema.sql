-- ╔═══════════════════════════════════════════════════════╗
-- ║  Bluestock MF Capstone — SQLite Schema               ║
-- ║  Run: sqlite3 data/db/bluestock_mf.db < sql/schema.sql ║
-- ╚═══════════════════════════════════════════════════════╝

PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

-- ─────────────────────── fund_master ────────────────────────
-- One row per mutual fund scheme tracked in this project.
DROP TABLE IF EXISTS fund_master;
CREATE TABLE fund_master (
    scheme_code  INTEGER  PRIMARY KEY,          -- mfapi.in scheme code
    scheme_name  TEXT     NOT NULL,
    amc          TEXT,                           -- Asset Management Company
    category     TEXT,                           -- e.g. "Large Cap", "Flexi Cap"
    benchmark    TEXT,                           -- e.g. "NIFTY 50 TRI"
    scheme_type  TEXT DEFAULT 'Open Ended Schemes'
);

-- ─────────────────────── nav_history ────────────────────────
-- Daily NAV (Net Asset Value in INR) for each scheme.
-- forward-filled over weekends/holidays after ingestion.
DROP TABLE IF EXISTS nav_history;
CREATE TABLE nav_history (
    id           INTEGER  PRIMARY KEY AUTOINCREMENT,
    scheme_code  INTEGER  NOT NULL REFERENCES fund_master(scheme_code),
    date         TEXT     NOT NULL,             -- ISO-8601: YYYY-MM-DD
    nav_inr      REAL     NOT NULL,             -- NAV in Indian Rupees
    daily_return REAL,                          -- (nav_t / nav_{t-1}) - 1
    UNIQUE (scheme_code, date)
);
CREATE INDEX IF NOT EXISTS idx_nav_scheme_date ON nav_history (scheme_code, date);

-- ─────────────────────── performance_metrics ────────────────
-- Pre-computed metrics written by compute_metrics.py / D4 notebook.
-- Units are documented in column names (e.g. _pct = percentage).
DROP TABLE IF EXISTS performance_metrics;
CREATE TABLE performance_metrics (
    scheme_code         INTEGER  PRIMARY KEY REFERENCES fund_master(scheme_code),
    cagr_1y_pct         REAL,
    cagr_3y_pct         REAL,
    cagr_5y_pct         REAL,
    sharpe              REAL,
    sortino             REAL,
    beta                REAL,
    alpha_annual_pct    REAL,
    max_drawdown_pct    REAL,
    var_95_pct          REAL,
    var_99_pct          REAL,
    cvar_95_pct         REAL,
    calmar_ratio        REAL,
    computed_at         TEXT DEFAULT (datetime('now'))
);
