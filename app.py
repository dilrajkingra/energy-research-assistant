"""
Streamlit dashboard for the Energy Investment Research Assistant.

Run with:
    streamlit run app.py
"""

import os
import json
import time
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Energy Research Assistant",
    page_icon="oil_drum",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Custom CSS
# ---------------------------------------------------------------------------
st.markdown("""
<style>
    .metric-card {
        background: #1e2a3a;
        border-radius: 8px;
        padding: 16px 20px;
        border-left: 4px solid #2196F3;
    }
    .metric-label { color: #8899aa; font-size: 0.78rem; text-transform: uppercase; letter-spacing: 0.05em; }
    .metric-value { color: #ffffff; font-size: 1.45rem; font-weight: 700; margin: 2px 0; }
    .metric-delta-pos { color: #4CAF50; font-size: 0.82rem; }
    .metric-delta-neg { color: #F44336; font-size: 0.82rem; }
    .sentiment-pos { color: #4CAF50; font-weight: 600; }
    .sentiment-neg { color: #F44336; font-weight: 600; }
    .sentiment-neu { color: #FFC107; font-weight: 600; }
    .company-card {
        background: #1a2332;
        border-radius: 8px;
        padding: 18px;
        margin-bottom: 12px;
        border: 1px solid #2a3a4a;
    }
    h1 { color: #e8f0fe !important; }
    .stButton > button {
        background-color: #1565C0;
        color: white;
        border: none;
        border-radius: 6px;
        font-weight: 600;
        width: 100%;
        padding: 0.6rem;
    }
    .stButton > button:hover { background-color: #1976D2; }
</style>
""", unsafe_allow_html=True)

WATCHLIST_FILE = Path("watchlist.json")
DEFAULT_TICKERS = ["CNQ", "SU", "CVE", "ARX", "TOU"]


# ---------------------------------------------------------------------------
# Watchlist persistence
# ---------------------------------------------------------------------------

def load_watchlist() -> list[str]:
    if WATCHLIST_FILE.exists():
        try:
            return json.loads(WATCHLIST_FILE.read_text())
        except Exception:
            pass
    return DEFAULT_TICKERS


def save_watchlist(tickers: list[str]):
    WATCHLIST_FILE.write_text(json.dumps(tickers))


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("## Energy Research Assistant")
    st.markdown("---")

    # Provider
    has_anthropic = bool(os.getenv("ANTHROPIC_API_KEY"))
    has_openai    = bool(os.getenv("OPENAI_API_KEY"))

    provider_options = ["demo"]
    if has_anthropic:
        provider_options.insert(0, "anthropic")
    if has_openai:
        provider_options.insert(0 if not has_anthropic else 1, "openai")

    provider = st.selectbox(
        "LLM Provider",
        provider_options,
        help="'demo' requires no API key and uses realistic mock data.",
    )

    if provider == "demo":
        st.info("Demo mode: realistic mock data, no API key needed.")

    st.markdown("---")

    # Watchlist
    st.markdown("### Watchlist")
    saved = load_watchlist()
    ticker_input = st.text_input(
        "Tickers (comma-separated)",
        value=", ".join(saved),
        help="e.g. CNQ, SU, CVE, ARX, TOU",
    )
    tickers = [t.strip().upper() for t in ticker_input.split(",") if t.strip()]

    if st.button("Save Watchlist"):
        save_watchlist(tickers)
        st.success("Watchlist saved.")

    articles = st.slider("Articles per ticker", 1, 8, 3)

    st.markdown("---")

    # Commodity period
    comm_period = st.selectbox("Commodity chart period", ["1mo", "3mo", "6mo", "1y"], index=1)

    st.markdown("---")
    run_analysis = st.button("Run Analysis", type="primary")

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------

st.markdown("# Energy Investment Research Assistant")
st.markdown(
    "AI-powered analysis of energy company news and filings &nbsp;|&nbsp; "
    "Powered by **Claude** (Anthropic) / **GPT-4o** (OpenAI) / **Demo**",
    unsafe_allow_html=True,
)
st.markdown("---")

# ---------------------------------------------------------------------------
# Commodity prices (always shown, cached for 15 min)
# ---------------------------------------------------------------------------

@st.cache_data(ttl=900)
def get_commodity_data(period: str):
    from src.commodities import fetch_commodity_prices, current_prices
    price_data = fetch_commodity_prices(period)
    prices     = current_prices(price_data)
    return price_data, prices


st.markdown("### Live Commodity Prices")
price_data, prices = get_commodity_data(comm_period)

comm_cols = st.columns(len(prices))
for col, (name, info) in zip(comm_cols, prices.items()):
    short = name.split("(")[0].strip()
    unit  = name.split("(")[1].replace(")", "") if "(" in name else ""
    price = f"${info['price']:.2f}" if info["price"] else "N/A"
    pct   = info["change_pct"]
    delta_class = "metric-delta-pos" if pct and pct >= 0 else "metric-delta-neg"
    delta_str = f"{'▲' if pct and pct >= 0 else '▼'} {abs(pct):.2f}% today" if pct else ""
    col.markdown(f"""
    <div class="metric-card">
        <div class="metric-label">{short}</div>
        <div class="metric-value">{price} <span style="font-size:0.7rem;color:#8899aa">{unit}</span></div>
        <div class="{delta_class}">{delta_str}</div>
    </div>
    """, unsafe_allow_html=True)

# Commodity price chart
comm_names = list(price_data.keys())
fig_comm = make_subplots(
    rows=1, cols=len(comm_names),
    subplot_titles=comm_names,
)
colors = ["#2196F3", "#FF9800", "#4CAF50"]
for i, (name, df) in enumerate(price_data.items(), 1):
    if not df.empty:
        fig_comm.add_trace(
            go.Scatter(
                x=df.index, y=df["Price"],
                mode="lines", name=name,
                line=dict(color=colors[i - 1], width=2),
                fill="tozeroy",
                fillcolor=colors[i - 1].replace(")", ", 0.08)").replace("rgb", "rgba") if "rgb" in colors[i-1] else colors[i-1] + "14",
                hovertemplate="%{y:.2f}<extra></extra>",
            ),
            row=1, col=i,
        )

fig_comm.update_layout(
    height=220,
    margin=dict(l=0, r=0, t=30, b=0),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    showlegend=False,
    font=dict(color="#8899aa", size=11),
)
fig_comm.update_xaxes(showgrid=False, zeroline=False)
fig_comm.update_yaxes(showgrid=True, gridcolor="#1e2a3a", zeroline=False)
st.plotly_chart(fig_comm, use_container_width=True)

st.markdown("---")

# ---------------------------------------------------------------------------
# Analysis section
# ---------------------------------------------------------------------------

if "results" not in st.session_state:
    st.session_state.results = []
if "last_provider" not in st.session_state:
    st.session_state.last_provider = None

if run_analysis:
    from src.fetcher import fetch_from_text
    from src.analyzer import analyze_documents

    docs = []
    if provider == "demo":
        for ticker in tickers:
            for i in range(articles):
                docs.append(fetch_from_text(
                    text=f"Synthetic press release {i+1} for {ticker}.",
                    ticker=ticker,
                    title=f"{ticker} - Press Release {i+1}",
                ))
    else:
        from src.fetcher import fetch_company_news
        with st.spinner(f"Fetching news for {', '.join(tickers)}..."):
            for ticker in tickers:
                fetched = fetch_company_news(ticker, max_articles=articles)
                docs.extend(fetched)

    if not docs:
        st.warning("No documents found. Try different tickers.")
    else:
        progress = st.progress(0, text="Analyzing documents...")
        results = []
        for i, doc in enumerate(docs):
            from src.analyzer import analyze_document
            results.append(analyze_document(doc, provider=provider))
            progress.progress((i + 1) / len(docs), text=f"Analyzing {i+1}/{len(docs)}...")
            time.sleep(0.05)
        progress.empty()
        st.session_state.results = results
        st.session_state.last_provider = provider

        # Export to Excel in background
        from src.exporter import export_to_excel
        from datetime import datetime
        Path("output").mkdir(exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        out = f"output/energy_research_{ts}.xlsx"
        export_to_excel(results, out)
        st.session_state.last_export = out

results = st.session_state.results

if not results:
    st.info("Configure your watchlist in the sidebar and click **Run Analysis** to get started.")
    st.stop()

# ---------------------------------------------------------------------------
# Results header
# ---------------------------------------------------------------------------

n_pos = sum(1 for r in results if r.get("sentiment") == "positive")
n_neg = sum(1 for r in results if r.get("sentiment") == "negative")
n_neu = sum(1 for r in results if r.get("sentiment") == "neutral")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Documents Analyzed", len(results))
col2.metric("Positive", n_pos, delta=None)
col3.metric("Neutral",  n_neu, delta=None)
col4.metric("Negative", n_neg, delta=None)

if "last_export" in st.session_state:
    with open(st.session_state.last_export, "rb") as f:
        st.download_button(
            label="Download Excel Report",
            data=f,
            file_name=Path(st.session_state.last_export).name,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )

st.markdown("---")

# ---------------------------------------------------------------------------
# Charts row
# ---------------------------------------------------------------------------

st.markdown("### Analysis Overview")
chart_col1, chart_col2 = st.columns(2)

# Sentiment breakdown
with chart_col1:
    sent_df = pd.DataFrame({
        "Sentiment": ["Positive", "Neutral", "Negative"],
        "Count": [n_pos, n_neu, n_neg],
    })
    fig_sent = px.pie(
        sent_df, values="Count", names="Sentiment",
        color="Sentiment",
        color_discrete_map={"Positive": "#4CAF50", "Neutral": "#FFC107", "Negative": "#F44336"},
        title="Sentiment Distribution",
        hole=0.45,
    )
    fig_sent.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#ccd6f6"),
        margin=dict(t=40, b=0, l=0, r=0),
        height=300,
        legend=dict(font=dict(color="#ccd6f6")),
    )
    st.plotly_chart(fig_sent, use_container_width=True)

# Sentiment by ticker
with chart_col2:
    ticker_sent = {}
    for r in results:
        t = r.get("ticker") or "?"
        s = r.get("sentiment") or "neutral"
        if t not in ticker_sent:
            ticker_sent[t] = {"positive": 0, "neutral": 0, "negative": 0}
        ticker_sent[t][s] = ticker_sent[t].get(s, 0) + 1

    rows = [{"Ticker": t, "Sentiment": s, "Count": c}
            for t, d in ticker_sent.items() for s, c in d.items() if c > 0]
    df_bar = pd.DataFrame(rows)

    fig_bar = px.bar(
        df_bar, x="Ticker", y="Count", color="Sentiment",
        color_discrete_map={"positive": "#4CAF50", "neutral": "#FFC107", "negative": "#F44336"},
        title="Sentiment by Company",
        barmode="stack",
    )
    fig_bar.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="#ccd6f6"),
        margin=dict(t=40, b=0, l=0, r=0),
        height=300,
        xaxis=dict(showgrid=False),
        yaxis=dict(showgrid=True, gridcolor="#1e2a3a"),
        legend=dict(font=dict(color="#ccd6f6")),
    )
    st.plotly_chart(fig_bar, use_container_width=True)

st.markdown("---")

# ---------------------------------------------------------------------------
# Metrics table
# ---------------------------------------------------------------------------

st.markdown("### Extracted Metrics")

table_rows = []
for r in results:
    table_rows.append({
        "Ticker":     r.get("ticker") or "",
        "Company":    r.get("company_name") or "",
        "Type":       r.get("document_type") or "",
        "Date":       r.get("document_date") or r.get("feed_date") or "",
        "Production": r.get("production_volumes") or "",
        "EBITDA":     r.get("ebitda") or "",
        "Revenue":    r.get("revenue") or "",
        "Capex":      r.get("capex_guidance") or "",
        "Sentiment":  r.get("sentiment") or "",
        "Summary":    r.get("one_line_summary") or "",
    })

df_table = pd.DataFrame(table_rows)

def color_sentiment(val):
    colors_map = {"positive": "color: #4CAF50", "negative": "color: #F44336", "neutral": "color: #FFC107"}
    return colors_map.get(str(val).lower(), "")

st.dataframe(
    df_table.style.map(color_sentiment, subset=["Sentiment"]),
    use_container_width=True,
    hide_index=True,
    height=min(400, 40 + len(table_rows) * 36),
)

st.markdown("---")

# ---------------------------------------------------------------------------
# Company cards
# ---------------------------------------------------------------------------

st.markdown("### Company Deep-Dives")

# Group by ticker
from collections import defaultdict
by_ticker = defaultdict(list)
for r in results:
    by_ticker[r.get("ticker") or "?"].append(r)

for ticker, docs_results in by_ticker.items():
    latest = docs_results[0]
    company = latest.get("company_name") or ticker
    sentiment = latest.get("sentiment") or "neutral"
    sent_class = {"positive": "sentiment-pos", "neutral": "sentiment-neu", "negative": "sentiment-neg"}.get(sentiment, "")

    with st.expander(f"{ticker} — {company}", expanded=False):
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Production",  latest.get("production_volumes") or "N/A")
        m2.metric("EBITDA",      latest.get("ebitda") or "N/A")
        m3.metric("Capex",       latest.get("capex_guidance") or "N/A")
        m4.metric("Sentiment",   sentiment.capitalize())

        col_l, col_r = st.columns(2)
        with col_l:
            st.markdown("**Key Highlights**")
            for h in (latest.get("key_highlights") or [])[:4]:
                st.markdown(f"- {h}")

        with col_r:
            st.markdown("**Risks**")
            for risk in (latest.get("risks_mentioned") or [])[:3]:
                st.markdown(f"- {risk}")

        if latest.get("management_outlook"):
            st.markdown("**Management Outlook**")
            st.info(latest["management_outlook"])

        if len(docs_results) > 1:
            st.markdown(f"*{len(docs_results)} documents analyzed for {ticker}*")

st.markdown("---")

# ---------------------------------------------------------------------------
# Q&A section
# ---------------------------------------------------------------------------

st.markdown("### Ask a Question")
st.markdown("Query across all analyzed documents. Works in demo mode too.")

question = st.text_input("Your question", placeholder="e.g. Which company has the highest EBITDA? What are the risks for CNQ?")

if question:
    from src.qa import _build_context, _answer
    context = _build_context(results)
    with st.spinner("Thinking..."):
        answer = _answer(question, results, context, provider=st.session_state.last_provider or provider, console=None)
    st.markdown("**Answer:**")
    st.success(answer)

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------

st.markdown("---")
st.markdown(
    "<div style='text-align:center;color:#445566;font-size:0.8rem'>"
    "Energy Investment Research Assistant &nbsp;|&nbsp; "
    "Powered by Claude (Anthropic) / GPT-4o (OpenAI) / Demo Mode"
    "</div>",
    unsafe_allow_html=True,
)
