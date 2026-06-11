"""
Bluestock MF Capstone — Streamlit Dashboard  (B2)
===================================================
Multi-page interactive web app as an alternative to Power BI.

Pages:
  1. 🏠 Home            — dataset summary + key stats
  2. 📈 NAV Explorer    — per-fund NAV + normalised growth charts
  3. ⚖  Performance     — Sharpe, CAGR, Drawdown league tables
  4. 🔮 Monte Carlo     — 5-year NAV projection (GBM)
  5. 📊 Efficient Frontier — Markowitz portfolio optimisation

Run:
    pip install streamlit plotly pandas scipy numpy
    cd bluestock_mf_capstone
    streamlit run scripts/app.py
"""

import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scipy.stats import norm

# ── Config ──────────────────────────────────────────────────
BASE         = Path(__file__).resolve().parent.parent
DB_PATH      = BASE / "data" / "db" / "bluestock_mf.db"
METRICS_CSV  = BASE / "data" / "processed" / "performance_metrics.csv"
TRADING_DAYS = 252
RF_ANNUAL    = 0.065

st.set_page_config(
    page_title="Bluestock MF Dashboard",
    page_icon="💹",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Data loading (cached) ────────────────────────────────────
@st.cache_data(ttl=3600)
def load_data():
    if not DB_PATH.exists():
        return None, None, None
    con    = sqlite3.connect(DB_PATH)
    funds  = pd.read_sql("SELECT * FROM fund_master", con)
    nav    = pd.read_sql(
        """SELECT n.scheme_code, n.date, n.nav_inr, n.daily_return,
                  f.scheme_name, f.amc, f.category
             FROM nav_history n JOIN fund_master f USING (scheme_code)
            ORDER BY scheme_code, date""",
        con, parse_dates=["date"],
    )
    metrics = None
    if METRICS_CSV.exists():
        metrics = pd.read_csv(METRICS_CSV)
    con.close()
    return funds, nav, metrics


# ── Sidebar navigation ────────────────────────────────────────
st.sidebar.title("💹 Bluestock MF")
page = st.sidebar.radio(
    "Navigate to",
    ["🏠 Home", "📈 NAV Explorer", "⚖ Performance", "🔮 Monte Carlo", "📊 Efficient Frontier"],
)

funds, nav, metrics = load_data()

if funds is None:
    st.error("Database not found. Run `python scripts/etl_pipeline.py --sample` first.")
    st.stop()

# ── Sidebar slicers ───────────────────────────────────────────
st.sidebar.markdown("---")
all_funds    = sorted(nav["scheme_name"].unique())
all_cats     = ["All"] + sorted(nav["category"].dropna().unique())
sel_category = st.sidebar.selectbox("Category", all_cats, key="cat_slicer")
sel_funds    = st.sidebar.multiselect(
    "Select Funds", all_funds,
    default=all_funds[:5],
    key="fund_slicer",
)
date_range   = st.sidebar.date_input(
    "Date Range",
    value=(nav["date"].min().date(), nav["date"].max().date()),
    min_value=nav["date"].min().date(),
    max_value=nav["date"].max().date(),
    key="date_slicer",
)

# Filter
nav_f = nav.copy()
if sel_category != "All":
    nav_f = nav_f[nav_f["category"] == sel_category]
if sel_funds:
    nav_f = nav_f[nav_f["scheme_name"].isin(sel_funds)]
if len(date_range) == 2:
    nav_f = nav_f[(nav_f["date"] >= pd.Timestamp(date_range[0])) &
                  (nav_f["date"] <= pd.Timestamp(date_range[1]))]


# ╔═══════════════════════════════════════════╗
# ║  PAGE 1 — HOME                           ║
# ╚═══════════════════════════════════════════╝
if page == "🏠 Home":
    st.title("🏠 Bluestock MF — Mutual Fund Analytics")
    st.markdown("> *Data sourced from [mfapi.in](https://www.mfapi.in)*")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Funds",     funds["scheme_code"].nunique())
    c2.metric("NAV Records",     f"{len(nav):,}")
    c3.metric("Date Range",      f"{nav['date'].min().date()} → {nav['date'].max().date()}")
    c4.metric("Categories",      nav["category"].nunique())

    st.subheader("Fund Master")
    st.dataframe(
        funds[["scheme_code","scheme_name","amc","category","benchmark"]],
        width='stretch', hide_index=True,
    )

    st.subheader("Latest NAV")
    latest = nav.sort_values("date").groupby("scheme_name").last().reset_index()
    st.dataframe(
        latest[["scheme_name","amc","category","date","nav_inr"]].rename(
            columns={"nav_inr":"Latest NAV (₹)", "date":"Date"}
        ),
        width='stretch', hide_index=True,
    )


# ╔═══════════════════════════════════════════╗
# ║  PAGE 2 — NAV EXPLORER                   ║
# ╚═══════════════════════════════════════════╝
elif page == "📈 NAV Explorer":
    st.title("📈 NAV Explorer")

    tab1, tab2, tab3 = st.tabs(["Absolute NAV", "Normalised Growth", "Daily Returns"])

    with tab1:
        fig = px.line(nav_f, x="date", y="nav_inr", color="scheme_name",
                      labels={"nav_inr":"NAV (₹)","date":"Date","scheme_name":"Fund"},
                      title="Absolute NAV over Time")
        st.plotly_chart(fig, width='stretch')

    with tab2:
        pivot = nav_f.pivot_table(index="date", columns="scheme_name", values="nav_inr")
        norm_p = (pivot / pivot.iloc[0] * 100).reset_index().melt(id_vars="date")
        fig2 = px.line(norm_p, x="date", y="value", color="scheme_name",
                       labels={"value":"Indexed NAV (Base=100)","date":"Date"},
                       title="Normalised NAV Growth (base = 100)")
        st.plotly_chart(fig2, width='stretch')

    with tab3:
        rets_m = nav_f.dropna(subset=["daily_return"])
        fig3 = px.histogram(rets_m, x=rets_m["daily_return"]*100, color="scheme_name",
                            nbins=80, barmode="overlay", opacity=0.6,
                            labels={"x":"Daily Return (%)"},
                            title="Daily Return Distribution")
        st.plotly_chart(fig3, width='stretch')


# ╔═══════════════════════════════════════════╗
# ║  PAGE 3 — PERFORMANCE                    ║
# ╚═══════════════════════════════════════════╝
elif page == "⚖ Performance":
    st.title("⚖ Performance Metrics")
    if metrics is None:
        st.warning("Run 04_performance_analytics.ipynb first to generate metrics.")
        st.stop()

    m = metrics.copy()
    if sel_funds:
        m = m[m["scheme_name"].isin(sel_funds)]

    st.subheader("League Table")
    display_cols = ["scheme_name","category","cagr_1y","cagr_3y","cagr_5y",
                    "sharpe","sortino","beta","max_drawdown_pct","calmar_ratio"]
    st.dataframe(
        m[[c for c in display_cols if c in m.columns]].sort_values("sharpe", ascending=False),
        width='stretch', hide_index=True,
    )

    col1, col2 = st.columns(2)
    with col1:
        fig = px.scatter(m.dropna(subset=["sharpe","cagr_3y"]),
                         x="cagr_3y", y="sharpe", color="category",
                         size=m.dropna(subset=["sharpe","cagr_3y"])["max_drawdown_pct"].abs(),
                         hover_name="scheme_name",
                         labels={"cagr_3y":"CAGR 3Y (%)","sharpe":"Sharpe Ratio"},
                         title="Sharpe vs CAGR 3Y")
        st.plotly_chart(fig, width='stretch')

    with col2:
        fig2 = px.bar(m.sort_values("max_drawdown_pct"),
                      x="max_drawdown_pct", y="scheme_name",
                      orientation="h", color="category",
                      title="Max Drawdown (%)")
        st.plotly_chart(fig2, width='stretch')

    st.subheader("VaR Comparison")
    if "var_95_pct" in m.columns:
        var_m = m[["scheme_name","var_95_pct","var_99_pct","cvar_95_pct"]].dropna()
        fig3 = go.Figure()
        for col, nm in [("var_95_pct","VaR 95%"),("var_99_pct","VaR 99%"),("cvar_95_pct","CVaR 95%")]:
            fig3.add_bar(x=var_m["scheme_name"].str[:22], y=var_m[col], name=nm)
        fig3.update_layout(barmode="group", title="Value at Risk (Daily %)")
        st.plotly_chart(fig3, width='stretch')


# ╔═══════════════════════════════════════════╗
# ║  PAGE 4 — MONTE CARLO                    ║
# ╚═══════════════════════════════════════════╝
elif page == "🔮 Monte Carlo":
    st.title("🔮 Monte Carlo NAV Projection — 5 Years")

    fund_choice = st.selectbox("Select a fund", all_funds, key="mc_fund")
    n_sims      = st.slider("Number of simulations", 200, 2000, 500, step=100)

    grp   = nav[nav["scheme_name"] == fund_choice].sort_values("date")
    rets  = grp["daily_return"].dropna()
    mu, sigma, nav0 = rets.mean(), rets.std(), grp["nav_inr"].iloc[-1]
    n_days = 5 * TRADING_DAYS

    rng   = np.random.default_rng(42)
    shocks = rng.normal((mu - 0.5*sigma**2), sigma, (n_days, n_sims))
    paths  = nav0 * np.exp(np.cumsum(shocks, axis=0))
    t      = np.arange(n_days)
    p5, p50, p95 = np.percentile(paths, [5, 50, 95], axis=1)

    fig = go.Figure()
    fig.add_trace(go.Scatter(x=list(t)+list(t[::-1]),
                             y=list(p95)+list(p5[::-1]),
                             fill="toself", fillcolor="rgba(100,149,237,0.15)",
                             line=dict(color="rgba(255,255,255,0)"),
                             name="5–95th percentile"))
    fig.add_trace(go.Scatter(x=t, y=p50, line=dict(color="steelblue", width=2), name="Median"))
    fig.add_hline(y=nav0, line_dash="dot", line_color="gray", annotation_text=f"Start NAV ₹{nav0:.2f}")
    fig.update_layout(title=f"Monte Carlo Projection: {fund_choice[:40]} ({n_sims} simulations)",
                      xaxis_title="Trading Days", yaxis_title="NAV (₹)")
    st.plotly_chart(fig, width='stretch')

    c1, c2, c3 = st.columns(3)
    c1.metric("5th pct NAV", f"₹{p5[-1]:.2f}", f"{(p5[-1]/nav0 - 1)*100:.1f}%")
    c2.metric("Median NAV",  f"₹{p50[-1]:.2f}", f"{(p50[-1]/nav0 - 1)*100:.1f}%")
    c3.metric("95th pct NAV",f"₹{p95[-1]:.2f}", f"{(p95[-1]/nav0 - 1)*100:.1f}%")


# ╔═══════════════════════════════════════════╗
# ║  PAGE 5 — EFFICIENT FRONTIER             ║
# ╚═══════════════════════════════════════════╝
elif page == "📊 Efficient Frontier":
    st.title("📊 Markowitz Efficient Frontier")

    ef_funds = st.multiselect(
        "Select 2–10 funds for optimisation",
        all_funds, default=all_funds[:5], key="ef_funds",
    )
    if len(ef_funds) < 2:
        st.warning("Select at least 2 funds.")
        st.stop()

    n_port   = st.slider("Random portfolios", 500, 5000, 2000, step=500)

    ret_p = nav[nav["scheme_name"].isin(ef_funds)].pivot_table(
        index="date", columns="scheme_name", values="daily_return"
    ).dropna()

    mu_ann  = ret_p.mean() * TRADING_DAYS
    cov_ann = ret_p.cov() * TRADING_DAYS

    rng2 = np.random.default_rng(99)
    p_ret, p_vol, p_sr, p_wts = [], [], [], []
    for _ in range(n_port):
        w = rng2.random(len(ef_funds)); w /= w.sum()
        r = float(w @ mu_ann)
        v = float(np.sqrt(w @ cov_ann.values @ w))
        p_ret.append(r*100); p_vol.append(v*100)
        p_sr.append((r - RF_ANNUAL)/v if v > 0 else 0)
        p_wts.append(w)

    pf  = pd.DataFrame({"Return (%)": p_ret, "Volatility (%)": p_vol, "Sharpe": p_sr})
    bsr = int(np.argmax(p_sr)); bmv = int(np.argmin(p_vol))

    fig = px.scatter(pf, x="Volatility (%)", y="Return (%)", color="Sharpe",
                     color_continuous_scale="Viridis", opacity=0.5, size_max=4,
                     title=f"Efficient Frontier — {n_port} random portfolios")
    fig.add_scatter(x=[pf.loc[bsr,"Volatility (%)"]], y=[pf.loc[bsr,"Return (%)"]],
                    mode="markers", marker=dict(color="red", size=14, symbol="star"),
                    name="Max Sharpe")
    fig.add_scatter(x=[pf.loc[bmv,"Volatility (%)"]], y=[pf.loc[bmv,"Return (%)"]],
                    mode="markers", marker=dict(color="gold", size=14, symbol="diamond"),
                    name="Min Variance")
    for i, fn in enumerate(ef_funds):
        v_f = np.sqrt(cov_ann.iloc[i,i])*100; r_f = mu_ann.iloc[i]*100
        fig.add_scatter(x=[v_f], y=[r_f], mode="markers+text",
                        text=[fn[:18]], textposition="top right",
                        marker=dict(size=10), name=fn[:20])
    st.plotly_chart(fig, width='stretch')

    st.subheader("Max Sharpe Portfolio Weights")
    wt_df = pd.DataFrame({"Fund": ef_funds, "Weight (%)": [w*100 for w in p_wts[bsr]]})
    st.dataframe(wt_df.assign(**{"Weight (%)": wt_df["Weight (%)"].round(2)}),
                 width='stretch', hide_index=True)
    st.metric("Expected Return", f"{pf.loc[bsr,'Return (%)']:.2f}%")
    st.metric("Expected Volatility", f"{pf.loc[bsr,'Volatility (%)']:.2f}%")
    st.metric("Sharpe Ratio", f"{pf.loc[bsr,'Sharpe']:.4f}")
