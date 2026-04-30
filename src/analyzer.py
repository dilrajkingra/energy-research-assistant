"""
Extracts structured investment metrics from energy documents.

Supports three providers:
  - anthropic  (default) — requires ANTHROPIC_API_KEY
  - openai               — requires OPENAI_API_KEY
  - demo                 — no API key needed; returns realistic mock data for testing
"""

import json
import os
import random
from datetime import datetime, timedelta

# ---------------------------------------------------------------------------
# Provider detection
# ---------------------------------------------------------------------------

def _detect_provider() -> str:
    p = os.getenv("LLM_PROVIDER", "").lower()
    if p in ("anthropic", "openai", "demo"):
        return p
    if os.getenv("ANTHROPIC_API_KEY"):
        return "anthropic"
    if os.getenv("OPENAI_API_KEY"):
        return "openai"
    return "demo"


SYSTEM_PROMPT = """You are a financial analyst specializing in the energy sector (oil, gas,
pipelines, renewables). Your job is to read documents — press releases, news articles,
earnings call transcripts, or regulatory filings — and extract key investment-relevant
information in a structured JSON format.

Always respond with valid JSON only. No markdown, no explanation, just the JSON object."""

EXTRACTION_PROMPT = """Extract the following fields from the document below.
If a field is not mentioned, use null. All financial figures should include units
(e.g. "$450M", "12,500 BOE/d", "2.1 MMboe").

Return this exact JSON schema:
{{
  "company_name": "string or null",
  "ticker": "string or null",
  "document_date": "YYYY-MM-DD or null",
  "document_type": "press_release | earnings_call | news_article | filing | other",
  "production_volumes": "string or null",
  "reserves": "string or null",
  "capex_guidance": "string or null",
  "revenue": "string or null",
  "ebitda": "string or null",
  "net_income": "string or null",
  "dividend_info": "string or null",
  "acquisitions_divestitures": "string or null",
  "key_highlights": ["string", "string", "..."],
  "risks_mentioned": ["string", "..."],
  "management_outlook": "string or null",
  "sentiment": "positive | neutral | negative",
  "one_line_summary": "string"
}}

Document title: {title}
Ticker hint: {ticker}

---
{text}
---"""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def analyze_document(doc: dict, provider: str | None = None) -> dict:
    provider = provider or _detect_provider()
    text = doc.get("text", "").strip()
    if not text:
        return _empty_result(doc, reason="no text content")

    if provider == "demo":
        extracted = _demo_extract(doc)
    elif provider == "openai":
        extracted = _openai_extract(doc, text)
    else:
        extracted = _anthropic_extract(doc, text)

    extracted["source_url"] = doc.get("url", "")
    extracted["source_type"] = doc.get("source", "")
    extracted["raw_title"] = doc.get("title", "")
    extracted["feed_date"] = doc.get("date", "")
    if not extracted.get("ticker"):
        extracted["ticker"] = doc.get("ticker", "")
    return extracted


def analyze_documents(docs: list[dict], provider: str | None = None, console=None) -> list[dict]:
    """Analyze a list of documents. Pass a rich.console.Console for styled output."""
    provider = provider or _detect_provider()
    results = []
    for i, doc in enumerate(docs, 1):
        label = (doc.get("title") or doc.get("url") or f"document {i}")[:80]
        if console:
            console.print(f"  [[cyan]{i}/{len(docs)}[/cyan]] {label}")
        else:
            print(f"  [{i}/{len(docs)}] {label}")
        results.append(analyze_document(doc, provider=provider))
    return results


# ---------------------------------------------------------------------------
# Anthropic backend
# ---------------------------------------------------------------------------

_anthropic_client = None

def _get_anthropic_client():
    global _anthropic_client
    if _anthropic_client is None:
        import anthropic
        _anthropic_client = anthropic.Anthropic()
    return _anthropic_client


def _anthropic_extract(doc: dict, text: str) -> dict:
    import anthropic
    prompt = EXTRACTION_PROMPT.format(
        title=doc.get("title", "Unknown"),
        ticker=doc.get("ticker", "Unknown"),
        text=text[:6000],
    )
    try:
        msg = _get_anthropic_client().messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        return _parse_json(msg.content[0].text, doc)
    except anthropic.APIError as e:
        return _empty_result(doc, reason=str(e))


# ---------------------------------------------------------------------------
# OpenAI backend
# ---------------------------------------------------------------------------

_openai_client = None

def _get_openai_client():
    global _openai_client
    if _openai_client is None:
        from openai import OpenAI
        _openai_client = OpenAI()
    return _openai_client


def _openai_extract(doc: dict, text: str) -> dict:
    prompt = EXTRACTION_PROMPT.format(
        title=doc.get("title", "Unknown"),
        ticker=doc.get("ticker", "Unknown"),
        text=text[:6000],
    )
    try:
        resp = _get_openai_client().chat.completions.create(
            model="gpt-4o-mini",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            max_tokens=1024,
        )
        return _parse_json(resp.choices[0].message.content, doc)
    except Exception as e:
        return _empty_result(doc, reason=str(e))


# ---------------------------------------------------------------------------
# Demo backend — realistic mock data, no API key needed
# ---------------------------------------------------------------------------

_DEMO_COMPANIES = {
    "CNQ":  ("Canadian Natural Resources", "CNQ.TO"),
    "SU":   ("Suncor Energy", "SU.TO"),
    "CVE":  ("Cenovus Energy", "CVE.TO"),
    "ARX":  ("ARC Resources", "ARX.TO"),
    "TOU":  ("Tourmaline Oil", "TOU.TO"),
    "PEY":  ("Peyto Exploration", "PEY.TO"),
    "WCP":  ("Whitecap Resources", "WCP.TO"),
}

_DEMO_HIGHLIGHTS = [
    "Q{q} production exceeded guidance by {pct}%",
    "Free cash flow of ${fcf}M returned to shareholders via buybacks",
    "Operating costs reduced to ${op}/BOE, below guidance",
    "Completed acquisition of {region} assets for ${acq}M",
    "Dividend increased by {div}% to ${div_amt}/share quarterly",
    "Drilling program on track with {wells} wells brought online",
    "Hedging program covers {hedge}% of {yr} production at ${price}/BOE",
]

_DEMO_RISKS = [
    "WTI price sensitivity — every $5/bbl change impacts EBITDA by ~${impact}M",
    "Pipeline egress constraints in the WCSB remain a watch item",
    "Regulatory uncertainty around emissions targets",
    "Foreign exchange exposure on USD-denominated revenues",
    "Labour cost inflation in the Montney basin",
]

_DEMO_OUTLOOKS = [
    "Management reaffirmed full-year production guidance of {lo}-{hi} BOE/d",
    "Capital budget of ${capex}M remains unchanged; prioritizing high-return Montney drilling",
    "Balance sheet strength supports continued shareholder returns; net debt target of ${debt}B",
    "Expects to achieve breakeven at ${be}/bbl WTI through cycle",
]


def _demo_extract(doc: dict) -> dict:
    rng = random.Random(hash(doc.get("title", "") + doc.get("ticker", "")))

    ticker = (doc.get("ticker") or "CNQ").upper()
    company_name, _ = _DEMO_COMPANIES.get(ticker, (f"{ticker} Energy Inc.", ticker))

    production = f"{rng.randint(80, 500):,} BOE/d"
    reserves = f"{rng.uniform(0.8, 4.5):.1f} MMboe 2P"
    revenue = f"${rng.randint(800, 4500)}M"
    ebitda = f"${rng.randint(400, 2000)}M"
    net_income = f"${rng.randint(100, 800)}M"
    capex = f"${rng.randint(300, 1500)}M"
    dividend = f"${rng.uniform(0.10, 0.55):.2f}/share quarterly"
    sentiment = rng.choice(["positive", "positive", "neutral", "negative"])

    doc_date = (datetime.today() - timedelta(days=rng.randint(1, 30))).strftime("%Y-%m-%d")

    def _fmt(template):
        return template.format(
            q=rng.randint(1, 4), pct=rng.randint(2, 12),
            fcf=rng.randint(100, 600), op=rng.randint(10, 22),
            region=rng.choice(["Montney", "Deep Basin", "Duvernay", "Clearwater"]),
            acq=rng.randint(200, 1200), div=rng.randint(5, 20),
            div_amt=f"{rng.uniform(0.05, 0.15):.2f}",
            wells=rng.randint(8, 40), hedge=rng.randint(30, 70),
            yr=datetime.today().year + 1, price=rng.randint(55, 80),
            impact=rng.randint(20, 80), lo=f"{rng.randint(100, 300):,}",
            hi=f"{rng.randint(300, 600):,}", capex=rng.randint(300, 1500),
            debt=f"{rng.uniform(1.5, 5.0):.1f}", be=rng.randint(35, 55),
        )

    highlights = [_fmt(t) for t in rng.sample(_DEMO_HIGHLIGHTS, 3)]
    risks = [_fmt(t) for t in rng.sample(_DEMO_RISKS, 2)]
    outlook = _fmt(rng.choice(_DEMO_OUTLOOKS))

    return {
        "company_name": company_name,
        "ticker": ticker,
        "document_date": doc_date,
        "document_type": rng.choice(["press_release", "earnings_call", "news_article"]),
        "production_volumes": production,
        "reserves": reserves,
        "capex_guidance": capex,
        "revenue": revenue,
        "ebitda": ebitda,
        "net_income": net_income,
        "dividend_info": dividend,
        "acquisitions_divestitures": rng.choice([None, f"Acquired {rng.choice(['Montney','Clearwater'])} package for ${rng.randint(200,900)}M"]),
        "key_highlights": highlights,
        "risks_mentioned": risks,
        "management_outlook": outlook,
        "sentiment": sentiment,
        "one_line_summary": f"{company_name} reports {sentiment} results with {production} production and {ebitda} EBITDA. [DEMO DATA]",
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _parse_json(raw: str, doc: dict) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1] if len(parts) > 1 else raw
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        print(f"  [warn] JSON parse error: {e}")
        return _empty_result(doc, reason="JSON parse error")


def _empty_result(doc: dict, reason: str = "") -> dict:
    return {
        "company_name": None,
        "ticker": doc.get("ticker"),
        "document_date": None,
        "document_type": "other",
        "production_volumes": None,
        "reserves": None,
        "capex_guidance": None,
        "revenue": None,
        "ebitda": None,
        "net_income": None,
        "dividend_info": None,
        "acquisitions_divestitures": None,
        "key_highlights": [],
        "risks_mentioned": [],
        "management_outlook": None,
        "sentiment": "neutral",
        "one_line_summary": f"Could not extract: {reason}",
    }
