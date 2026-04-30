"""
Exports analyzed results to a formatted Excel workbook with charts.
"""

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import (
    Font, PatternFill, Alignment, Border, Side, numbers
)
from openpyxl.chart import BarChart, Reference
from openpyxl.utils import get_column_letter
from datetime import datetime
from pathlib import Path


# ARC-ish color palette
COLOR_HEADER_BG = "1F3864"   # dark navy
COLOR_HEADER_FG = "FFFFFF"
COLOR_POS = "C6EFCE"         # green fill for positive sentiment
COLOR_NEG = "FFC7CE"         # red fill for negative
COLOR_NEU = "FFEB9C"         # yellow for neutral
COLOR_ALT_ROW = "EBF0F8"     # light blue alternating row


def export_to_excel(results: list[dict], output_path: str) -> str:
    """Write results to a nicely formatted Excel file. Returns the path."""

    # --- Summary sheet data ---
    summary_rows = []
    for r in results:
        highlights = r.get("key_highlights") or []
        risks = r.get("risks_mentioned") or []
        summary_rows.append({
            "Ticker": r.get("ticker") or "",
            "Company": r.get("company_name") or "",
            "Doc Date": r.get("document_date") or r.get("feed_date") or "",
            "Type": r.get("document_type") or "",
            "Sentiment": r.get("sentiment") or "",
            "Production Volumes": r.get("production_volumes") or "",
            "Reserves": r.get("reserves") or "",
            "Revenue": r.get("revenue") or "",
            "EBITDA": r.get("ebitda") or "",
            "Net Income": r.get("net_income") or "",
            "Capex Guidance": r.get("capex_guidance") or "",
            "Dividends": r.get("dividend_info") or "",
            "M&A Activity": r.get("acquisitions_divestitures") or "",
            "Management Outlook": r.get("management_outlook") or "",
            "Key Highlights": " | ".join(highlights[:3]),
            "Risks": " | ".join(risks[:2]),
            "Summary": r.get("one_line_summary") or "",
            "Source URL": r.get("source_url") or "",
        })

    df_summary = pd.DataFrame(summary_rows)

    # --- Sentiment counts for chart ---
    sentiment_counts = (
        df_summary["Sentiment"]
        .value_counts()
        .reindex(["positive", "neutral", "negative"], fill_value=0)
        .reset_index()
    )
    sentiment_counts.columns = ["Sentiment", "Count"]

    # Write to Excel
    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        df_summary.to_excel(writer, sheet_name="Research Summary", index=False)
        sentiment_counts.to_excel(writer, sheet_name="Sentiment Chart", index=False)

    # Post-process with openpyxl for styling
    wb = load_workbook(output_path)
    _style_summary_sheet(wb["Research Summary"], df_summary)
    _add_sentiment_chart(wb["Sentiment Chart"], sentiment_counts)
    wb.save(output_path)

    return output_path


def _style_summary_sheet(ws, df: pd.DataFrame):
    header_font = Font(name="Calibri", bold=True, color=COLOR_HEADER_FG, size=11)
    header_fill = PatternFill("solid", fgColor=COLOR_HEADER_BG)
    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_wrap = Alignment(horizontal="left", vertical="top", wrap_text=True)
    thin = Side(style="thin", color="CCCCCC")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    sentiment_fills = {
        "positive": PatternFill("solid", fgColor=COLOR_POS),
        "negative": PatternFill("solid", fgColor=COLOR_NEG),
        "neutral":  PatternFill("solid", fgColor=COLOR_NEU),
    }
    alt_fill = PatternFill("solid", fgColor=COLOR_ALT_ROW)

    # Style header row
    for cell in ws[1]:
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border

    # Freeze header
    ws.freeze_panes = "A2"

    # Find sentiment column index
    headers = [c.value for c in ws[1]]
    sentiment_col = headers.index("Sentiment") + 1 if "Sentiment" in headers else None

    # Style data rows
    for row_idx, row in enumerate(ws.iter_rows(min_row=2), start=2):
        fill = alt_fill if row_idx % 2 == 0 else None
        for cell in row:
            cell.border = border
            cell.alignment = left_wrap
            if fill:
                cell.fill = fill

        # Override sentiment cell color
        if sentiment_col:
            s_cell = ws.cell(row=row_idx, column=sentiment_col)
            val = str(s_cell.value or "").lower()
            if val in sentiment_fills:
                s_cell.fill = sentiment_fills[val]
                s_cell.font = Font(name="Calibri", bold=True, size=10)
                s_cell.alignment = center

    # Set column widths
    col_widths = {
        "Ticker": 10, "Company": 22, "Doc Date": 14, "Type": 16,
        "Sentiment": 12, "Production Volumes": 20, "Reserves": 18,
        "Revenue": 14, "EBITDA": 14, "Net Income": 14,
        "Capex Guidance": 18, "Dividends": 18, "M&A Activity": 22,
        "Management Outlook": 32, "Key Highlights": 40,
        "Risks": 30, "Summary": 40, "Source URL": 35,
    }
    for i, header in enumerate(headers, 1):
        ws.column_dimensions[get_column_letter(i)].width = col_widths.get(header, 18)

    # Row heights for data rows
    ws.row_dimensions[1].height = 30
    for row_idx in range(2, ws.max_row + 1):
        ws.row_dimensions[row_idx].height = 55

    # Title above the table
    ws.insert_rows(1)
    title_cell = ws["A1"]
    title_cell.value = f"ARC Energy Research — AI Analysis Report   |   Generated {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    title_cell.font = Font(name="Calibri", bold=True, size=14, color=COLOR_HEADER_BG)
    title_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28
    ws.merge_cells(f"A1:{get_column_letter(len(headers))}1")


def _add_sentiment_chart(ws, df: pd.DataFrame):
    chart = BarChart()
    chart.type = "col"
    chart.title = "Sentiment Distribution"
    chart.y_axis.title = "Article Count"
    chart.x_axis.title = "Sentiment"
    chart.style = 10
    chart.width = 14
    chart.height = 10

    data_ref = Reference(ws, min_col=2, min_row=1, max_row=4)
    cats_ref = Reference(ws, min_col=1, min_row=2, max_row=4)
    chart.add_data(data_ref, titles_from_data=True)
    chart.set_categories(cats_ref)

    ws.add_chart(chart, "D2")
