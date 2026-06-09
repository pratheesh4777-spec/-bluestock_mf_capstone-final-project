# Bluestock MF Capstone 💹

> End-to-end mutual fund analytics project — ETL → SQLite → EDA → Performance Metrics → Streamlit Dashboard

## Quick Start

```bash
# 1. Install dependencies
pip install pandas numpy requests matplotlib seaborn plotly streamlit scipy jupyter

# 2. Run ETL (offline sample data — no internet needed)
python scripts/etl_pipeline.py --sample

# 3. Run ETL with live data from mfapi.in
python scripts/etl_pipeline.py

# 4. Launch Streamlit dashboard (B2)
streamlit run scripts/app.py

# 5. Open notebooks in order
jupyter notebook notebooks/
```

## Deliverables

| ID | File | Description |
|----|------|-------------|
| D1 | `scripts/etl_pipeline.py` | Full ETL: fetch → clean → load |
| D1 | `scripts/live_nav_fetch.py` | B1: live NAV cron job |
| D2 | `data/db/bluestock_mf.db` | SQLite database (generated) |
| D2 | `sql/schema.sql` + `sql/queries.sql` | Schema + 8 analytical queries |
| D3 | `notebooks/03_eda_analysis.ipynb` | EDA: trends, distributions, correlation |
| D4 | `notebooks/04_performance_analytics.ipynb` | CAGR, Sharpe, VaR, Drawdown |
| D4 | `data/processed/performance_metrics.csv` | Metrics CSV (generated) |
| D6 | `notebooks/05_advanced_analytics.ipynb` | VaR deep-dive, cohort, recommender |
| B2 | `scripts/app.py` | 5-page Streamlit dashboard |
| B3 | `notebooks/05_advanced_analytics.ipynb` §4 | Monte Carlo 5-year projection |
| B4 | `notebooks/05_advanced_analytics.ipynb` §5 | Markowitz Efficient Frontier |

## Folder Structure

```
bluestock_mf_capstone/
├── data/
│   ├── raw/           ← cached JSON from mfapi.in
│   ├── processed/     ← CSVs + chart PNGs
│   └── db/            ← bluestock_mf.db  ← add *.db to .gitignore!
├── notebooks/
│   ├── 01_data_ingestion.ipynb
│   ├── 02_data_cleaning.ipynb
│   ├── 03_eda_analysis.ipynb
│   ├── 04_performance_analytics.ipynb
│   └── 05_advanced_analytics.ipynb
├── scripts/
│   ├── etl_pipeline.py        ← D1
│   ├── live_nav_fetch.py      ← B1
│   ├── compute_metrics.py     ← D4 standalone
│   ├── recommender.py         ← D6
│   └── app.py                 ← B2 Streamlit
├── sql/
│   ├── schema.sql
│   └── queries.sql
├── reports/
│   ├── Final_Report.pdf
│   └── Presentation.pptx
└── README.md
```

## B1 — Cron Job Setup

Edit crontab with `crontab -e` and add:

```
# Every weekday at 20:00 IST (UTC+5:30 = 14:30 UTC)
30 14 * * 1-5 /usr/bin/python3 /full/path/to/scripts/live_nav_fetch.py >> /tmp/nav_fetch.log 2>&1
```

## Fund Universe

10 Direct-Growth plans across Large Cap, Flexi Cap, and Multi Cap categories:

| Scheme Code | Fund | Category |
|-------------|------|----------|
| 120503 | Axis Bluechip Fund | Large Cap |
| 119551 | Mirae Asset Large Cap | Large Cap |
| 122639 | Parag Parikh Flexi Cap | Flexi Cap |
| 100356 | SBI Blue Chip | Large Cap |
| 118989 | ICICI Pru Bluechip | Large Cap |
| 120586 | Nippon India Large Cap | Large Cap |
| 101206 | HDFC Top 100 | Large Cap |
| 120465 | Kotak Flexicap | Flexi Cap |
| 135781 | DSP Equity | Multi Cap |
| 100170 | Franklin India Bluechip | Large Cap |

## .gitignore

```
*.db
data/raw/
data/processed/
__pycache__/
.ipynb_checkpoints/
```
