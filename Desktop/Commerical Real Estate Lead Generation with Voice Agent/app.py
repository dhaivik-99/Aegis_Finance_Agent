"""
CRE Deal Scoring Pipeline - Streamlit Dashboard
Run: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from utils.data_generator import generate_cre_listings
from models.scorer import score_deals, train_ml_model
from utils.voice_alert import check_and_alert, format_deal_summary

# ── Page config ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="CRE Deal Scorer",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Styling ───────────────────────────────────────────────────────────────────
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

    html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
    .main { background: #0D0F14; }
    .metric-card {
        background: linear-gradient(135deg, #13161E 0%, #1A1F2E 100%);
        border: 1px solid #2A2F42;
        border-radius: 12px;
        padding: 20px 24px;
        margin-bottom: 12px;
    }
    .metric-label {
        color: #6B7A99;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 6px;
    }
    .metric-value {
        color: #E8ECF4;
        font-size: 28px;
        font-weight: 700;
        line-height: 1;
    }
    .metric-sub { color: #4ADE80; font-size: 12px; margin-top: 4px; }
    .grade-A { color: #4ADE80; font-weight: 700; }
    .grade-B { color: #60A5FA; font-weight: 700; }
    .grade-C { color: #FBBF24; font-weight: 700; }
    .grade-D { color: #F97316; font-weight: 700; }
    .grade-F { color: #F87171; font-weight: 700; }
    .alert-box {
        background: linear-gradient(135deg, #0F2A1A 0%, #0D1F14 100%);
        border: 1px solid #16A34A;
        border-left: 4px solid #4ADE80;
        border-radius: 8px;
        padding: 16px 20px;
        margin: 8px 0;
    }
    .alert-title { color: #4ADE80; font-weight: 600; font-size: 13px; }
    .alert-body { color: #9CA3AF; font-size: 12px; margin-top: 4px; }
    .stButton > button {
        background: linear-gradient(135deg, #2563EB, #1D4ED8);
        color: white;
        border: none;
        border-radius: 8px;
        padding: 10px 24px;
        font-weight: 600;
        font-size: 13px;
        transition: all 0.2s;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #3B82F6, #2563EB);
        transform: translateY(-1px);
        box-shadow: 0 4px 12px rgba(37, 99, 235, 0.4);
    }
    div[data-testid="stMetric"] {
        background: #13161E;
        border: 1px solid #2A2F42;
        border-radius: 10px;
        padding: 16px;
    }
    .stDataFrame { border-radius: 10px; overflow: hidden; }
    h1, h2, h3 { color: #E8ECF4 !important; }
    .stSidebar { background: #0D0F14; }
</style>
""", unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
if "df_scored" not in st.session_state:
    st.session_state.df_scored = None
if "model_trained" not in st.session_state:
    st.session_state.model_trained = False
if "alerts_sent" not in st.session_state:
    st.session_state.alerts_sent = []

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("## ⚙️ Pipeline Controls")
    st.markdown("---")
    n_listings = st.slider("Properties to analyze", 50, 500, 150, 25)
    alert_threshold = st.slider("Alert score threshold", 0.50, 0.95, 0.70, 0.05)
    st.markdown("### 🎯 Score Filters")
    min_cap = st.slider("Min Cap Rate (%)", 0.0, 15.0, 4.0, 0.5)
    min_dscr = st.slider("Min DSCR", 0.5, 2.5, 1.0, 0.1)
    prop_types = st.multiselect(
        "Property Types",
        ["Office", "Retail", "Industrial", "Multifamily", "Mixed-Use", "Warehouse"],
        default=["Office", "Retail", "Industrial", "Multifamily", "Mixed-Use", "Warehouse"]
    )
    st.markdown("### 📞 Voice Alerts (Vapi)")
    vapi_key = st.text_input("Vapi API Key", type="password", placeholder="your-vapi-key...")
    phone_num = st.text_input("Alert Phone", placeholder="+1 (555) 000-0000")
    dry_run = st.checkbox("Dry run (no real calls)", value=True)
    st.markdown("---")
    run_btn = st.button("🚀 Run Pipeline", use_container_width=True)

# ── Main content ──────────────────────────────────────────────────────────────
st.markdown("# 🏢 CRE Deal Scoring Pipeline")
st.markdown("*Automated lead scoring + ML ranking + voice alerts for commercial real estate wholesaling*")
st.markdown("---")

if run_btn or st.session_state.df_scored is not None:

    if run_btn:
        with st.spinner("Generating listings and training model..."):
            df_raw = generate_cre_listings(n_listings)
            pipeline, features, train_r2, test_r2 = train_ml_model(df_raw)
            st.session_state.model_trained = True
            st.session_state.train_r2 = train_r2
            st.session_state.test_r2 = test_r2
            df_scored = score_deals(df_raw)
            df_scored = df_scored[
                (df_scored["cap_rate"] >= min_cap / 100) &
                (df_scored["dscr"] >= min_dscr) &
                (df_scored["property_type"].isin(prop_types))
            ]
            st.session_state.df_scored = df_scored

        with st.spinner("Checking alert-worthy deals..."):
            if vapi_key:
                os.environ["VAPI_API_KEY"] = vapi_key
            if phone_num:
                os.environ["ALERT_PHONE_NUMBER"] = phone_num
            alerts = check_and_alert(df_scored, threshold=alert_threshold, dry_run=dry_run)
            st.session_state.alerts_sent = alerts

    df = st.session_state.df_scored

    # ── KPI Row ───────────────────────────────────────────────────────────────
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        st.metric("Total Deals", len(df))
    with col2:
        st.metric("Grade A 🟢", len(df[df["deal_grade"] == "A"]))
    with col3:
        st.metric("Grade B 🔵", len(df[df["deal_grade"] == "B"]))
    with col4:
        st.metric("Avg Cap Rate", f"{df['cap_rate'].mean()*100:.2f}%")
    with col5:
        st.metric("Alert-Worthy", len(df[df["alert_worthy"]]))

    if st.session_state.model_trained:
        with st.expander("📊 Model Performance"):
            mc1, mc2 = st.columns(2)
            mc1.metric("Train R²", f"{st.session_state.train_r2:.3f}")
            mc2.metric("Test R²", f"{st.session_state.test_r2:.3f}")

    st.markdown("---")

    # ── Alert Panel ───────────────────────────────────────────────────────────
    if st.session_state.alerts_sent:
        st.markdown("### 📞 Voice Alerts Triggered")
        for alert in st.session_state.alerts_sent:
            status = "✅ Sent" if not dry_run else "🔔 Dry Run"
            match = df[df['property_id'] == alert['property_id']]
            summary = format_deal_summary(match.iloc[0].to_dict() if not match.empty else {})
            st.markdown(f"""
            <div class="alert-box">
                <div class="alert-title">{status} — {alert['property_id']} | Score: {alert['score']*100:.0f}/100 | Grade: {alert['grade']}</div>
                <div class="alert-body">{summary}</div>
            </div>
            """, unsafe_allow_html=True)

    # ── Charts ────────────────────────────────────────────────────────────────
    st.markdown("### 📈 Deal Analytics")
    chart1, chart2 = st.columns(2)

    with chart1:
        grade_counts = df["deal_grade"].value_counts().reset_index()
        grade_counts.columns = ["Grade", "Count"]
        grade_order = ["A", "B", "C", "D", "F"]
        grade_counts["Grade"] = pd.Categorical(grade_counts["Grade"], categories=grade_order, ordered=True)
        grade_counts = grade_counts.sort_values("Grade")
        color_map = {"A": "#4ADE80", "B": "#60A5FA", "C": "#FBBF24", "D": "#F97316", "F": "#F87171"}
        fig1 = px.bar(grade_counts, x="Grade", y="Count", color="Grade",
                      color_discrete_map=color_map, title="Deal Grade Distribution", template="plotly_dark")
        fig1.update_layout(paper_bgcolor="#13161E", plot_bgcolor="#13161E", showlegend=False)
        st.plotly_chart(fig1, use_container_width=True)

    with chart2:
        fig2 = px.scatter(df, x="cap_rate", y="dscr", color="final_score", size="noi",
                          hover_data=["property_id", "property_type", "market", "asking_price"],
                          color_continuous_scale="RdYlGn", title="Cap Rate vs DSCR (size = NOI)",
                          template="plotly_dark")
        fig2.update_layout(paper_bgcolor="#13161E", plot_bgcolor="#13161E")
        st.plotly_chart(fig2, use_container_width=True)

    chart3, chart4 = st.columns(2)

    with chart3:
        market_avg = df.groupby("market")["final_score"].mean().reset_index().sort_values("final_score")
        fig3 = px.bar(market_avg, x="final_score", y="market", orientation="h",
                      title="Avg Deal Score by Market", template="plotly_dark",
                      color="final_score", color_continuous_scale="Blues")
        fig3.update_layout(paper_bgcolor="#13161E", plot_bgcolor="#13161E", showlegend=False)
        st.plotly_chart(fig3, use_container_width=True)

    with chart4:
        fig4 = px.box(df, x="property_type", y="cap_rate", color="property_type",
                      title="Cap Rate by Property Type", template="plotly_dark")
        fig4.update_layout(paper_bgcolor="#13161E", plot_bgcolor="#13161E", showlegend=False)
        st.plotly_chart(fig4, use_container_width=True)

    # ── Deal Table ────────────────────────────────────────────────────────────
    st.markdown("### 🏆 Top Scored Deals")
    grade_filter = st.multiselect("Filter by Grade", ["A", "B", "C", "D", "F"], default=["A", "B"])
    display_df = df[df["deal_grade"].astype(str).isin(grade_filter)].copy()
    display_cols = ["property_id", "property_type", "market", "asking_price",
                    "cap_rate", "dscr", "cash_on_cash", "noi",
                    "vacancy_rate", "days_on_market", "tax_delinquent",
                    "final_score", "deal_grade", "alert_worthy"]
    display_df["cap_rate"] = (display_df["cap_rate"] * 100).round(2).astype(str) + "%"
    display_df["cash_on_cash"] = (display_df["cash_on_cash"] * 100).round(2).astype(str) + "%"
    display_df["vacancy_rate"] = (display_df["vacancy_rate"] * 100).round(1).astype(str) + "%"
    display_df["asking_price"] = display_df["asking_price"].apply(lambda x: f"${x:,.0f}")
    display_df["noi"] = display_df["noi"].apply(lambda x: f"${x:,.0f}")
    display_df["final_score"] = (display_df["final_score"] * 100).round(1).astype(str) + "/100"
    display_df["dscr"] = display_df["dscr"].round(2)
    st.dataframe(display_df[display_cols].head(50), use_container_width=True, height=450)

    csv = df.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Export All Deals (CSV)", csv, "cre_deals_scored.csv", "text/csv")

else:
    st.markdown("""
    <div style="text-align: center; padding: 80px 20px; color: #6B7A99;">
        <div style="font-size: 64px; margin-bottom: 24px;">🏢</div>
        <h2 style="color: #E8ECF4 !important; font-size: 24px; margin-bottom: 12px;">CRE Deal Scoring Pipeline</h2>
        <p style="font-size: 15px; max-width: 500px; margin: 0 auto 32px; line-height: 1.6;">
            Configure your filters in the sidebar, then hit <strong>Run Pipeline</strong> to analyze
            commercial real estate deals using ML scoring + distress signal detection + voice alerts.
        </p>
        <div style="display: flex; justify-content: center; gap: 40px; flex-wrap: wrap; margin-top: 32px;">
            <div style="text-align: center;">
                <div style="font-size: 28px; font-weight: 700; color: #4ADE80;">5+</div>
                <div style="font-size: 12px; color: #6B7A99;">CRE Metrics</div>
            </div>
            <div style="text-align: center;">
                <div style="font-size: 28px; font-weight: 700; color: #60A5FA;">ML</div>
                <div style="font-size: 12px; color: #6B7A99;">Deal Scoring</div>
            </div>
            <div style="text-align: center;">
                <div style="font-size: 28px; font-weight: 700; color: #FBBF24;">📞</div>
                <div style="font-size: 12px; color: #6B7A99;">Voice Alerts</div>
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)