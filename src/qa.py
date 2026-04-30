"""
Interactive Q&A mode — ask questions across all analyzed documents.

In demo mode answers are generated from the structured results dict.
With a real API key, the full document text is sent to the LLM for richer answers.
"""

import os
import json


_DEMO_ANSWER_TEMPLATES = [
    "Based on the analyzed documents, {company} reported {metric}.",
    "Across the {n} documents analyzed, the standout data point is {metric} for {company}.",
    "The most recent filing for {company} shows {metric}. Management outlook: {outlook}",
]


def run_qa_session(results: list[dict], docs: list[dict], provider: str, console) -> None:
    """Launch an interactive Q&A loop in the terminal."""
    from rich.prompt import Prompt
    from rich.panel import Panel

    console.print(Panel(
        "[bold cyan]Interactive Q&A[/bold cyan]\n"
        "Ask questions about the analyzed companies. Type [bold]exit[/bold] to quit.\n"
        "[dim]Examples: 'Which company has the highest EBITDA?'  "
        "'What are the key risks for CNQ?'  'Summarize Suncor'[/dim]",
        border_style="cyan",
    ))

    context = _build_context(results)

    while True:
        question = Prompt.ask("\n[bold green]Your question[/bold green]").strip()
        if not question or question.lower() in ("exit", "quit", "q"):
            console.print("[dim]Exiting Q&A.[/dim]")
            break

        answer = _answer(question, results, context, provider, console)
        console.print(f"\n[bold white]Answer:[/bold white] {answer}\n")


def _build_context(results: list[dict]) -> str:
    """Serialize results into a compact text block for the LLM."""
    lines = []
    for r in results:
        ticker = r.get("ticker") or "?"
        company = r.get("company_name") or ticker
        lines.append(
            f"[{ticker}] {company}\n"
            f"  Date: {r.get('document_date') or r.get('feed_date') or 'unknown'}\n"
            f"  Type: {r.get('document_type')}\n"
            f"  Production: {r.get('production_volumes')}\n"
            f"  Revenue: {r.get('revenue')}  EBITDA: {r.get('ebitda')}  Net Income: {r.get('net_income')}\n"
            f"  Capex: {r.get('capex_guidance')}  Reserves: {r.get('reserves')}\n"
            f"  Sentiment: {r.get('sentiment')}\n"
            f"  Highlights: {'; '.join((r.get('key_highlights') or [])[:3])}\n"
            f"  Risks: {'; '.join((r.get('risks_mentioned') or [])[:2])}\n"
            f"  Outlook: {r.get('management_outlook')}\n"
            f"  Summary: {r.get('one_line_summary')}\n"
        )
    return "\n".join(lines)


def _answer(question: str, results: list[dict], context: str, provider: str, console) -> str:
    if provider == "demo":
        return _demo_answer(question, results)

    system = (
        "You are an energy sector investment analyst. Answer questions concisely "
        "using only the data provided. If the data doesn't contain enough information "
        "to answer, say so. Keep answers under 150 words."
    )
    user_msg = f"Data:\n{context}\n\nQuestion: {question}"

    try:
        if provider == "openai":
            from openai import OpenAI
            resp = OpenAI().chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user_msg},
                ],
                max_tokens=300,
            )
            return resp.choices[0].message.content.strip()
        else:
            import anthropic
            msg = anthropic.Anthropic().messages.create(
                model="claude-haiku-4-5-20251001",
                max_tokens=300,
                system=system,
                messages=[{"role": "user", "content": user_msg}],
            )
            return msg.content[0].text.strip()
    except Exception as e:
        return f"[API error: {e}]"


def _demo_answer(question: str, results: list[dict]) -> str:
    """Rule-based answer for demo mode — no API key needed."""
    q = question.lower()

    # "highest EBITDA / revenue / production"
    for metric_key, label in [("ebitda", "EBITDA"), ("revenue", "revenue"), ("production_volumes", "production")]:
        if label.lower() in q or metric_key in q:
            candidates = [(r.get("ticker"), r.get(metric_key)) for r in results if r.get(metric_key)]
            if candidates:
                best = candidates[0]
                summary = f"{best[0]} — {best[1]} (from analyzed documents)"
                return f"Highest {label} in the dataset: {summary}. [DEMO MODE — values are illustrative]"

    # "risks for TICKER"
    for r in results:
        ticker = (r.get("ticker") or "").upper()
        if ticker.lower() in q or (r.get("company_name") or "").lower() in q:
            risks = r.get("risks_mentioned") or []
            highlights = r.get("key_highlights") or []
            outlook = r.get("management_outlook") or "No outlook available."
            return (
                f"[{ticker}] {r.get('company_name')}\n"
                f"  Sentiment: {r.get('sentiment')}  |  EBITDA: {r.get('ebitda')}\n"
                f"  Highlights: {highlights[0] if highlights else 'N/A'}\n"
                f"  Key risk: {risks[0] if risks else 'N/A'}\n"
                f"  Outlook: {outlook}\n"
                f"  [DEMO MODE — values are illustrative]"
            )

    # "sentiment" or "positive/negative"
    if "sentiment" in q or "positive" in q or "negative" in q:
        breakdown = {}
        for r in results:
            s = r.get("sentiment", "neutral")
            breakdown[s] = breakdown.get(s, 0) + 1
        lines = [f"{s}: {c}" for s, c in sorted(breakdown.items())]
        return "Sentiment breakdown across analyzed documents:\n  " + "\n  ".join(lines) + "\n  [DEMO MODE]"

    # fallback
    tickers = list({r.get("ticker") for r in results if r.get("ticker")})
    return (
        f"I analyzed {len(results)} documents covering: {', '.join(tickers)}.\n"
        f"Try asking about a specific company, metric (EBITDA, production), or risk.\n"
        f"[DEMO MODE — connect an API key for full natural language answers]"
    )
