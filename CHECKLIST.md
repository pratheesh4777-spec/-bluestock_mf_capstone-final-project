# Bluestock MF Capstone — Self-Review Checklist
**v1.0 | June 2026 | Pratheesh M**

---

## 7 Deliverables Status

| # | Deliverable | File | Status |
|---|---|---|---|
| D1 | ETL pipeline script | `bluestock_mf_capstone/scripts/etl_pipeline.py` | ✅ |
| D1b | Live NAV cron job | `bluestock_mf_capstone/scripts/live_nav_fetch.py` | ✅ |
| D2 | SQLite database | `bluestock_mf_capstone/data/db/bluestock_mf.db` | ✅ 15,000 rows |
| D3 | EDA notebook | `bluestock_mf_capstone/notebooks/03_eda_analysis.ipynb` | ✅ |
| D4 | Performance metrics | `bluestock_mf_capstone/data/processed/performance_metrics.csv` | ✅ 10 funds × 12 metrics |
| D5 | Dashboard | `capstone project Day 1/bluestock_mf_dashboard.pbix` + `scripts/app.py` | ✅ Power BI + Streamlit |
| D6 | Capstone report | `reports/Bluestock_MF_Capstone_Report.pdf` | ✅ 13 pages |
| D7 | Presentation | `Bluestock_MF_Capstone_Presentation.pptx` | ✅ 12 slides |

---

## 8 Objectives Verification

| # | Objective | Evidence | ✓ |
|---|---|---|---|
| 1 | Real-world data problem documented | PDF Section 1–2; Slide 2 | ✅ |
| 2 | Data sourced from real API | mfapi.in → 15K records; `data/raw/*.json` | ✅ |
| 3 | ETL pipeline built & documented | `etl_pipeline.py` + README ETL section | ✅ |
| 4 | Structured database created | `bluestock_mf.db` — 2 tables, FK relationship | ✅ |
| 5 | EDA with visualisations | `notebooks/03_eda_analysis.ipynb` | ✅ |
| 6 | Performance metrics computed | `compute_metrics.py` — 12 metrics, CSV output | ✅ |
| 7 | Interactive dashboard built | Power BI .pbix (4 pages) + Streamlit app.py (5 pages) | ✅ |
| 8 | Professional written deliverables | 13-page PDF report + 12-slide PPTX | ✅ |

---

## Code Quality

| Check | Status |
|---|---|
| All functions have docstrings | ✅ |
| No bare `print()` debug statements | ✅ (converted to `logging` in compute_metrics.py, recommender.py) |
| Error handling in ETL | ✅ (per-scheme try/except; --sample fallback) |
| `run_pipeline.py` orchestrates all steps | ✅ (with --sample, --skip-etl, --recommend flags) |
| `requirements.txt` present | ✅ |
| Logs timestamped per run | ✅ (bluestock_mf_capstone/logs/) |

---

## Pre-Submission Manual Steps

```bash
# 1. Run the pipeline end-to-end
cd bluestock_mf_capstone
python run_pipeline.py --sample        # offline test
python run_pipeline.py                 # live fetch

# 2. Verify outputs
ls data/raw/          # 10 JSON files
ls data/processed/    # performance_metrics.csv, nav CSVs
ls data/db/           # bluestock_mf.db

# 3. Launch Streamlit dashboard and confirm all 5 pages load
streamlit run scripts/app.py

# 4. Open Power BI .pbix and refresh data

# 5. GitHub push + tag
git add .
git commit -m "Final: Complete Bluestock MF Capstone"
git tag v1.0
git push
git push --tags
```

---

## Real Performance Numbers (from performance_metrics.csv)

| Scheme | 1Y CAGR | 3Y CAGR | Sharpe | Max DD |
|---|---|---|---|---|
| Kotak Flexicap | 36.2% | 5.2% | 0.44 | -29.2% |
| HDFC Top 100 | 33.6% | 19.0% | 0.65 | -14.3% |
| Axis Bluechip | 32.3% | **24.6%** | **0.68** | -26.5% |
| Franklin Bluechip | 31.6% | 20.5% | 0.42 | -26.4% |
| Nippon Large Cap | 20.2% | 18.7% | -0.08 | -35.1% |
| Parag Parikh Flexi | 17.1% | 8.6% | **0.80** | **-16.9%** |
| Mirae Asset LC | 11.6% | 18.3% | 0.40 | -22.0% |
| SBI Bluechip | 10.1% | 1.9% | 0.12 | -34.9% |
| DSP Equity | 6.5% | -4.0% | 0.10 | -29.6% |
| ICICI Pru Bluechip | 4.2% | 12.8% | -0.02 | -24.9% |

*Source: bluestock_mf_capstone/data/processed/performance_metrics.csv*
