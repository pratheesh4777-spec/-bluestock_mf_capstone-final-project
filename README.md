# Bluestock Mutual Fund Performance Analytics
### Data Engineering & Analytics Capstone Project

---

## Project Overview

End-to-end data pipeline and analytics platform for 10 Indian Mutual Fund schemes — covering ETL, performance metrics, EDA, and interactive dashboards.

| Item | Detail |
|---|---|
| **Funds** | 10 Direct-Growth schemes (7 Large Cap, 2 Flexi Cap, 1 Multi Cap) |
| **Data** | 15,000 NAV records — May 2022 to June 2026 |
| **Source** | AMFI India via [mfapi.in](https://www.mfapi.in/) |
| **Database** | SQLite (`fund_master` + `nav_history` tables) |
| **Metrics** | 12 per fund: CAGR 1Y/3Y, Sharpe, Sortino, Beta, Alpha, MDD, VaR 95/99, CVaR, Calmar |
| **Dashboards** | Power BI (4 pages) + Streamlit (5 pages) |

---

## Repository Structure

```
bluestock_mf_capstone/
├── run_pipeline.py              # ← Master script (run this first)
├── scripts/
│   ├── etl_pipeline.py          # Fetch → clean → load SQLite
│   ├── compute_metrics.py       # 12 performance metrics per fund
│   ├── live_nav_fetch.py        # Daily cron: upsert today's NAV
│   ├── recommender.py           # Content-based fund recommender
│   └── app.py                   # Streamlit 5-page dashboard
├── notebooks/
│   ├── 01_data_ingestion.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_eda_analysis.ipynb
│   ├── 04_performance_analytics.ipynb
│   └── 05_advanced_analytics.ipynb
├── data/
│   ├── raw/           ← cached JSON from mfapi.in (10 files)
│   ├── processed/     ← performance_metrics.csv + nav CSVs
│   └── db/            ← bluestock_mf.db (SQLite)
└── sql/
    ├── schema.sql
    └── queries.sql

Bluestock_MF_Capstone_Presentation.pptx   ← 12-slide deck
reports/
└── Bluestock_MF_Capstone_Report.pdf       ← 13-page capstone report
CHECKLIST.md                               ← submission checklist
```

---

## Setup

### 1. Prerequisites

- Python 3.10+
- Power BI Desktop (free) — for the .pbix dashboard

### 2. Install Dependencies

```bash
pip install pandas numpy requests matplotlib seaborn plotly streamlit scipy jupyter
```

### 3. Clone

```bash
git clone https://github.com/<your-username>/bluestock-mf-capstone.git
cd bluestock-mf-capstone/bluestock_mf_capstone
```

---

## How to Run the ETL Pipeline

### Full pipeline (live API fetch + metrics)
```bash
python run_pipeline.py
```

### Offline mode (uses cached JSON in data/raw/, no internet needed)
```bash
python run_pipeline.py --sample
```

### Skip ETL, recompute metrics only
```bash
python run_pipeline.py --skip-etl
```

### With fund recommender
```bash
python run_pipeline.py --recommend --risk Medium --category "Large Cap" --top 3
```

### Run steps individually
```bash
python scripts/etl_pipeline.py          # Step 1: fetch + load
python scripts/compute_metrics.py       # Step 2: 12 metrics
python scripts/recommender.py --risk High --top 5   # Step 3: recommend
```

**Expected runtime:** ~2 minutes (live fetch) | ~10 seconds (--sample)

---

## How to Open the Dashboard

### Streamlit (browser-based, no install needed beyond Python)
```bash
streamlit run scripts/app.py
# Opens at http://localhost:8501
```

### Power BI Desktop
1. Open `capstone project Day 1/bluestock_mf_dashboard.pbix`
2. On connection prompt, point to `bluestock_mf_capstone/data/db/bluestock_mf.db`
3. Click **Refresh** — all 4 pages load automatically

**Dashboard pages:**
- Page 1 — Industry Overview (NAV trends, KPI cards)
- Page 2 — Fund Performance (CAGR, rankings)
- Page 3 — Investor Analytics (risk-return scatter, drawdown)
- Page 4 — SIP & Market Trends (SIP simulation, monthly heatmap)

---

## Dataset Descriptions

### `data/raw/{scheme_code}.json`
Raw JSON cached from mfapi.in. One file per scheme. Structure:
```json
{"meta": {"scheme_name": "...", ...}, "data": [{"date": "DD-MM-YYYY", "nav": "123.45"}, ...]}
```

### `data/db/bluestock_mf.db` — SQLite Database

**Table: `fund_master`** (10 rows)

| Column | Description |
|---|---|
| `scheme_code` | AMFI scheme code (Primary Key) |
| `scheme_name` | Full fund name |
| `amc` | Asset Management Company |
| `category` | Large Cap / Flexi Cap / Multi Cap |
| `benchmark` | Benchmark index (e.g. NIFTY 50 TRI) |

**Table: `nav_history`** (15,000 rows)

| Column | Description |
|---|---|
| `scheme_code` | FK to fund_master |
| `date` | YYYY-MM-DD |
| `nav_inr` | Net Asset Value in INR |
| `daily_return` | Day-over-day pct change |

### `data/processed/performance_metrics.csv`
12 metrics per fund (output of compute_metrics.py):
CAGR 1Y/3Y, Sharpe, Sortino, Beta, Alpha, Max Drawdown, VaR 95/99, CVaR 95, Calmar Ratio, total_records

---

## Funds Analysed

| Scheme | Category | Code | AMC |
|---|---|---|---|
| Axis Bluechip Fund | Large Cap | 120503 | Axis MF |
| Mirae Asset Large Cap | Large Cap | 119551 | Mirae Asset |
| Parag Parikh Flexi Cap | Flexi Cap | 122639 | PPFAS MF |
| SBI Blue Chip Fund | Large Cap | 100356 | SBI MF |
| ICICI Pru Bluechip | Large Cap | 118989 | ICICI Prudential |
| Nippon India Large Cap | Large Cap | 120586 | Nippon India |
| HDFC Top 100 Fund | Large Cap | 101206 | HDFC MF |
| Kotak Flexicap Fund | Flexi Cap | 120465 | Kotak MF |
| DSP Equity Fund | Multi Cap | 135781 | DSP MF |
| Franklin India Bluechip | Large Cap | 100170 | Franklin Templeton |

---

## Key Findings

- **Best 3Y CAGR:** Axis Bluechip (24.6%), HDFC Top 100 (19.0%)
- **Best Sharpe:** Parag Parikh Flexi Cap (0.80) — lowest drawdown (-16.9%)
- **Best Calmar:** HDFC Top 100 (1.33) — returns well-supported vs peak loss
- **Worst performer:** DSP Equity — only negative 3Y CAGR (-4.0%)
- **Correlation warning:** Large Cap fund correlations 0.85–0.95 — holding multiples adds no diversification

---

## GitHub Tag

```bash
git add .
git commit -m "Final: Complete Bluestock MF Capstone"
git tag v1.0
git push && git push --tags
```

---

## Author

**Pratheesh M** | pratheesh4777@gmail.com | June 2026
