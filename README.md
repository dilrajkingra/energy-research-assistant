# Energy Investment Research Assistant

An AI-powered tool that collects energy company news and filings, extracts structured investment metrics using **Claude (Anthropic)** or **GPT-4o (OpenAI)**, and presents everything in an interactive web dashboard with live commodity prices.

Built as a portfolio project targeting roles at energy-focused investment firms.

---

## Demo

```bash
# No API key required — runs with realistic mock data
streamlit run app.py
```

Then open **http://localhost:8501** in your browser.

---

## Features

- **Live commodity prices** — WTI crude, natural gas, and Brent charts pulled in real-time
- **AI-powered extraction** — production volumes, EBITDA, capex, reserves, M&A activity, sentiment, risks, and management outlook extracted from raw news text
- **Interactive dashboard** — Streamlit UI with sentiment charts, metrics table, per-company deep-dives, and Excel export
- **Q&A mode** — ask questions across all analyzed documents (e.g. "What are the risks for CNQ?")
- **Multi-provider** — Claude (Anthropic), GPT-4o (OpenAI), or demo mode (no API key needed)
- **Watchlist persistence** — save your ticker list between sessions
- **Excel export** — color-coded workbook with sentiment chart, downloadable from the dashboard

---

## Quickstart

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key (optional)
```bash
cp .env.example .env
# Add ANTHROPIC_API_KEY or OPENAI_API_KEY
# Leave blank to use demo mode
```

### 3. Launch the dashboard
```bash
streamlit run app.py
```

Or use the CLI directly:
```bash
python main.py --provider demo              # demo mode
python main.py --tickers CNQ SU CVE        # specific tickers
python main.py --url https://...           # single URL
python main.py --pdf report.pdf            # local PDF
python main.py --qa                        # interactive Q&A after analysis
```

---

## Project Structure

```
├── app.py               # Streamlit web dashboard
├── main.py              # CLI entry point
├── src/
│   ├── fetcher.py       # Document collection (Yahoo Finance, URLs, PDFs)
│   ├── analyzer.py      # LLM extraction (Anthropic / OpenAI / demo)
│   ├── exporter.py      # Excel formatting and charts
│   ├── commodities.py   # Live commodity price fetching
│   └── qa.py            # Interactive Q&A across documents
├── output/              # Generated Excel reports
├── requirements.txt
└── .env.example
```

---

## Tech Stack

| Component | Tool |
|-----------|------|
| Web UI | Streamlit + Plotly |
| LLM / AI | Claude `claude-haiku-4-5` (Anthropic) or `gpt-4o-mini` (OpenAI) |
| Data fetch | `yfinance`, `requests`, `BeautifulSoup` |
| Output | `pandas`, `openpyxl` |
| PDF input | `pypdf` |
