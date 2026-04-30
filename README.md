# Energy Investment Research Assistant

An AI-powered tool that automatically collects and analyzes news, press releases, and filings from energy companies, then extracts structured investment metrics using **Claude (Anthropic API)** and exports them to a formatted Excel report.

Built as a portfolio project targeting roles at energy-focused investment firms.

---

## What It Does

1. **Fetches** recent news articles for Canadian/US energy companies via Yahoo Finance
2. **Analyzes** each document with Claude to extract:
   - Production volumes, reserves, capex guidance
   - Revenue, EBITDA, net income
   - M&A activity, dividends, management outlook
   - Sentiment (positive / neutral / negative)
   - Key highlights and risks
3. **Exports** everything to a color-coded Excel workbook with a sentiment chart

---

## Quickstart

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set your API key
```bash
cp .env.example .env
# Edit .env and add your Anthropic API key
# Get one at: https://console.anthropic.com/
```

### 3. Run it

**Default run** (analyzes CNQ, SU, CVE, ARX, TOU):
```bash
python main.py
```

**Specific tickers:**
```bash
python main.py --tickers CNQ SU CVE --articles 5
```

**Analyze a press release URL:**
```bash
python main.py --url https://www.canadiannaturalresources.com/... --ticker CNQ
```

**Analyze a local PDF:**
```bash
python main.py --pdf annual_report.pdf --ticker SU
```

Output is saved to `output/energy_research_YYYYMMDD_HHMMSS.xlsx`.

---

## Project Structure

```
├── main.py              # CLI entry point
├── src/
│   ├── fetcher.py       # Document collection (Yahoo Finance, URLs, PDFs)
│   ├── analyzer.py      # Claude API extraction logic
│   └── exporter.py      # Excel formatting and charts
├── output/              # Generated reports
├── requirements.txt
└── .env.example
```

## Tech Stack

| Component | Tool |
|-----------|------|
| LLM / AI  | Claude (Anthropic API) — `claude-haiku-4-5` for fast extraction |
| Data fetch | `yfinance`, `requests`, `BeautifulSoup` |
| Output    | `pandas`, `openpyxl` |
| PDF input | `pypdf` |
