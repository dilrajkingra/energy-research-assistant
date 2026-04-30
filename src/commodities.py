"""
Fetches live commodity prices (WTI crude, natural gas, WCS differential)
and returns DataFrames suitable for Plotly charts.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta


COMMODITIES = {
    "WTI Crude (USD/bbl)":    "CL=F",
    "Natural Gas (USD/MMBtu)": "NG=F",
    "Brent Crude (USD/bbl)":  "BZ=F",
}


def fetch_commodity_prices(period: str = "3mo") -> dict[str, pd.DataFrame]:
    """
    Returns {display_name: DataFrame(Date, Price, Change%)} for each commodity.
    Falls back to empty DataFrame on error.
    """
    results = {}
    for name, ticker in COMMODITIES.items():
        try:
            data = yf.Ticker(ticker).history(period=period)
            if data.empty:
                results[name] = pd.DataFrame()
                continue
            df = data[["Close"]].copy()
            df.index = pd.to_datetime(df.index).tz_localize(None)
            df.columns = ["Price"]
            df["Change%"] = df["Price"].pct_change() * 100
            results[name] = df
        except Exception:
            results[name] = pd.DataFrame()
    return results


def current_prices(price_data: dict[str, pd.DataFrame]) -> dict[str, dict]:
    """
    Returns {name: {price, change_1d, change_pct}} for the latest trading day.
    """
    summary = {}
    for name, df in price_data.items():
        if df.empty or len(df) < 2:
            summary[name] = {"price": None, "change_1d": None, "change_pct": None}
            continue
        latest = df["Price"].iloc[-1]
        prev   = df["Price"].iloc[-2]
        summary[name] = {
            "price":      round(latest, 2),
            "change_1d":  round(latest - prev, 2),
            "change_pct": round((latest - prev) / prev * 100, 2),
        }
    return summary
