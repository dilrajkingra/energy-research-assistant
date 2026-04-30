"""
Fetches news articles and press releases for energy companies.
Sources: Yahoo Finance news feed, direct URL scraping, local PDF/text files.
"""

import re
import time
import requests
import yfinance as yf
from bs4 import BeautifulSoup
from pathlib import Path


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}


def fetch_company_news(ticker: str, max_articles: int = 5) -> list[dict]:
    """Fetch recent news articles for a ticker via Yahoo Finance."""
    try:
        stock = yf.Ticker(ticker)
        news_items = stock.news or []
    except Exception as e:
        print(f"  [warn] yfinance error for {ticker}: {e}")
        return []

    results = []
    for item in news_items[:max_articles]:
        content = item.get("content", {})

        title = content.get("title", item.get("title", ""))
        url = ""

        # Navigate the nested structure yfinance returns
        canonical = content.get("canonicalUrl", {})
        if isinstance(canonical, dict):
            url = canonical.get("url", "")
        if not url:
            url = item.get("link", item.get("url", ""))

        pub_date = content.get("pubDate", item.get("providerPublishTime", ""))

        summary = content.get("summary", "")
        body = content.get("body", "")
        text = body or summary or ""

        # If no body in feed, try scraping the article
        if not text and url:
            text = _scrape_article(url)

        if title or text:
            results.append({
                "ticker": ticker.upper(),
                "title": title,
                "url": url,
                "date": str(pub_date),
                "text": text,
                "source": "yahoo_finance",
            })

    return results


def fetch_from_url(url: str, ticker: str = "") -> dict:
    """Scrape an article or press release from a URL."""
    text = _scrape_article(url)
    return {
        "ticker": ticker.upper(),
        "title": "",
        "url": url,
        "date": "",
        "text": text,
        "source": "url",
    }


def fetch_from_text(text: str, ticker: str = "", title: str = "") -> dict:
    """Wrap raw pasted text as a document."""
    return {
        "ticker": ticker.upper(),
        "title": title,
        "url": "",
        "date": "",
        "text": text,
        "source": "manual",
    }


def fetch_from_pdf(path: str, ticker: str = "") -> dict:
    """Extract text from a local PDF file."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(path)
        text = "\n".join(page.extract_text() or "" for page in reader.pages)
    except ImportError:
        text = f"[pypdf not installed — could not read {path}]"
    except Exception as e:
        text = f"[PDF read error: {e}]"

    return {
        "ticker": ticker.upper(),
        "title": Path(path).stem,
        "url": path,
        "date": "",
        "text": text,
        "source": "pdf",
    }


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _scrape_article(url: str) -> str:
    """Best-effort article body extraction."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=10)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "lxml")

        # Remove boilerplate tags
        for tag in soup(["script", "style", "nav", "footer", "header", "aside"]):
            tag.decompose()

        # Prefer <article> or <main>, fall back to <body>
        container = soup.find("article") or soup.find("main") or soup.body
        if container is None:
            return ""

        text = container.get_text(separator="\n")
        # Collapse excessive whitespace
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text[:8000]  # cap at 8k chars to keep token costs reasonable
    except Exception as e:
        return f"[scrape failed: {e}]"
