"""
Energy Investment Research Assistant
--------------------------------------
AI-powered tool that collects energy company news/filings and extracts
structured investment metrics using Claude (Anthropic), GPT-4o (OpenAI),
or demo mode (no API key required).

Usage:
  python main.py                              # demo mode, default tickers
  python main.py --tickers CNQ SU CVE         # specific tickers
  python main.py --url https://...            # analyze a single URL
  python main.py --pdf path/to/report.pdf     # analyze a local PDF
  python main.py --provider openai            # use OpenAI instead
  python main.py --qa                         # interactive Q&A after analysis

Environment variables:
  ANTHROPIC_API_KEY   — enables Anthropic/Claude provider
  OPENAI_API_KEY      — enables OpenAI provider
  LLM_PROVIDER        — override: anthropic | openai | demo
"""

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
import io
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn
from rich.table import Table
from rich import box

load_dotenv()

console = Console(highlight=False)

BANNER = """[bold blue]
  ================================================
   Energy Investment Research Assistant
   Powered by Claude (Anthropic) / GPT-4o (OpenAI)
  ================================================
[/bold blue]"""

DEFAULT_TICKERS = ["CNQ", "SU", "CVE", "ARX", "TOU"]


def main():
    console.print(BANNER)
    args = _parse_args()

    # Determine provider
    if args.provider:
        provider = args.provider.lower()
    else:
        from src.analyzer import _detect_provider
        provider = _detect_provider()

    _print_provider_info(provider)

    # Validate keys for live providers
    if provider == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        console.print("[red]Error:[/red] ANTHROPIC_API_KEY not set. Copy .env.example → .env and add your key.")
        sys.exit(1)
    if provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        console.print("[red]Error:[/red] OPENAI_API_KEY not set.")
        sys.exit(1)

    from src.fetcher import fetch_company_news, fetch_from_url, fetch_from_pdf
    from src.analyzer import analyze_documents
    from src.exporter import export_to_excel

    # --- Collect documents ---
    docs = []

    if args.url:
        console.print(f"\n[cyan]Fetching URL:[/cyan] {args.url}")
        docs.append(fetch_from_url(args.url, ticker=args.ticker or ""))

    elif args.pdf:
        console.print(f"\n[cyan]Loading PDF:[/cyan] {args.pdf}")
        docs.append(fetch_from_pdf(args.pdf, ticker=args.ticker or ""))

    else:
        tickers = [t.upper() for t in args.tickers] if args.tickers else DEFAULT_TICKERS

        console.print(f"\n[bold]Fetching news for:[/bold] {', '.join(tickers)}  "
                      f"([dim]{args.articles} articles each[/dim])\n")

        if provider == "demo":
            # In demo mode generate synthetic docs so there's always something to show
            from src.fetcher import fetch_from_text
            for ticker in tickers:
                for i in range(args.articles):
                    docs.append(fetch_from_text(
                        text=f"Synthetic press release {i+1} for {ticker}. "
                             "Production update, financial results, and outlook.",
                        ticker=ticker,
                        title=f"{ticker} - Press Release {i+1}",
                    ))
            console.print(f"  [dim]Demo mode: generated {len(docs)} synthetic documents[/dim]\n")
        else:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("Fetching...", total=len(tickers))
                for ticker in tickers:
                    progress.update(task, description=f"[cyan]{ticker}[/cyan] — fetching news")
                    fetched = fetch_company_news(ticker, max_articles=args.articles)
                    docs.extend(fetched)
                    progress.advance(task)

            console.print(f"  [green]OK[/green] {len(docs)} articles fetched\n")

    if not docs:
        console.print("\n[yellow]No documents found.[/yellow] Try different tickers or --url / --pdf.\n")
        sys.exit(0)

    # --- Analyze ---
    console.print(f"[bold]Analyzing {len(docs)} document(s) with [cyan]{provider}[/cyan]...[/bold]\n")
    results = analyze_documents(docs, provider=provider, console=console)

    # --- Export ---
    output_dir = Path("output")
    output_dir.mkdir(exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_path = str(output_dir / f"energy_research_{timestamp}.xlsx")

    console.print(f"\n[bold]Exporting to Excel...[/bold]")
    export_to_excel(results, output_path)
    console.print(f"[green]OK[/green] Saved: [underline]{output_path}[/underline]\n")

    # --- Summary table ---
    _print_summary_table(results)

    # --- Q&A mode ---
    if args.qa:
        from src.qa import run_qa_session
        run_qa_session(results, docs, provider=provider, console=console)


# ---------------------------------------------------------------------------
# Rich output helpers
# ---------------------------------------------------------------------------

def _print_provider_info(provider: str):
    info = {
        "anthropic": ("[green]Claude (Anthropic)[/green]", "ANTHROPIC_API_KEY loaded from .env"),
        "openai":    ("[green]GPT-4o (OpenAI)[/green]",    "OPENAI_API_KEY loaded from .env"),
        "demo":      ("[yellow]Demo mode[/yellow]",         "No API key needed - using realistic mock data"),
    }
    label, note = info.get(provider, (provider, ""))
    console.print(f"Provider: {label}  [dim]({note})[/dim]\n")


def _print_summary_table(results: list[dict]):
    table = Table(
        title="Research Summary",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold white on dark_blue",
        border_style="blue",
    )

    table.add_column("Ticker",     style="bold cyan",   min_width=6,  no_wrap=True)
    table.add_column("Company",    style="white",        min_width=22, max_width=28)
    table.add_column("Type",       style="dim",          min_width=12, no_wrap=True)
    table.add_column("Production", style="white",        min_width=14)
    table.add_column("EBITDA",     style="green",        min_width=10)
    table.add_column("Capex",      style="yellow",       min_width=10)
    table.add_column("Sentiment",  min_width=9,          no_wrap=True)
    table.add_column("Summary",    style="dim",          min_width=30)

    sentiment_style = {"positive": "green", "negative": "red", "neutral": "yellow"}

    for r in results:
        s = (r.get("sentiment") or "neutral").lower()
        style = sentiment_style.get(s, "white")
        table.add_row(
            r.get("ticker") or "",
            (r.get("company_name") or "")[:26],
            (r.get("document_type") or "")[:14],
            (r.get("production_volumes") or "—")[:16],
            (r.get("ebitda") or "—")[:12],
            (r.get("capex_guidance") or "—")[:12],
            f"[{style}]{s}[/{style}]",
            (r.get("one_line_summary") or "")[:38],
        )

    console.print(table)

    # Sentiment summary line
    sentiments = [r.get("sentiment", "neutral") for r in results]
    pos = sentiments.count("positive")
    neg = sentiments.count("negative")
    neu = sentiments.count("neutral")
    console.print(
        f"\n  Sentiment: [green]{pos} positive[/green]  "
        f"[yellow]{neu} neutral[/yellow]  "
        f"[red]{neg} negative[/red]  "
        f"across {len(results)} documents\n"
    )


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _parse_args():
    parser = argparse.ArgumentParser(
        description="AI-powered energy investment research assistant"
    )
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--tickers", nargs="+", metavar="TICKER",
                       help="Tickers to analyze (e.g. CNQ SU CVE)")
    group.add_argument("--url",  help="Analyze a single article/press release URL")
    group.add_argument("--pdf",  help="Analyze a local PDF file")

    parser.add_argument("--ticker",   default="", help="Ticker hint for --url / --pdf")
    parser.add_argument("--articles", type=int, default=3,
                        help="Articles per ticker (default: 3)")
    parser.add_argument("--provider", choices=["anthropic", "openai", "demo"],
                        help="LLM provider override")
    parser.add_argument("--qa", action="store_true",
                        help="Launch interactive Q&A session after analysis")
    return parser.parse_args()


if __name__ == "__main__":
    main()
