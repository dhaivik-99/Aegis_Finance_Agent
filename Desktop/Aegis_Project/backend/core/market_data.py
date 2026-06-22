"""
Shared Finnhub data layer with in-memory TTL cache.

All agents call get_ticker_data() instead of hitting Finnhub directly so that:
  - The same symbol fetched by multiple agents is only downloaded once per 15 minutes.
  - API errors are handled in one place.
"""
import logging
import os
import time

import finnhub
import pandas as pd

logger = logging.getLogger(__name__)

_TTL = 900      # 15 minutes for successful fetches
_TTL_NONE = 60  # 60 seconds for failed fetches — avoid hammering on errors

_cache: dict[str, tuple[float, dict | None]] = {}
_client: finnhub.Client | None = None


def _get_client() -> finnhub.Client:
    global _client
    if _client is None:
        _client = finnhub.Client(api_key=os.environ["FINNHUB_API_KEY"])
    return _client


def get_ticker_data(symbol: str) -> dict | None:
    """
    Return {"info": dict, "history": pd.DataFrame} for symbol.

    history is ~1 year of daily closes. Cached for 15 minutes.
    Returns None if Finnhub is unavailable.
    """
    now = time.monotonic()
    entry = _cache.get(symbol)
    if entry:
        ttl = _TTL if entry[1] is not None else _TTL_NONE
        if now - entry[0] < ttl:
            return entry[1]

    data = _fetch(symbol)
    if data is None:
        logger.warning("Finnhub returned no data for %s", symbol)

    _cache[symbol] = (now, data)
    return data


def _fetch(symbol: str) -> dict | None:
    try:
        client = _get_client()

        # Current quote
        quote = client.quote(symbol)
        if not quote or quote.get("c", 0) == 0:
            return None

        # Company profile
        profile: dict = {}
        try:
            profile = client.company_profile2(symbol=symbol) or {}
        except Exception:
            pass

        # Basic financials / metrics
        metrics: dict = {}
        try:
            fin = client.company_basic_financials(symbol, "all")
            metrics = (fin or {}).get("metric", {})
        except Exception:
            pass

        # Historical daily candles (~1 year)
        hist = pd.DataFrame()
        try:
            to_ts = int(time.time())
            from_ts = to_ts - 365 * 24 * 3600
            candles = client.stock_candles(symbol, "D", from_ts, to_ts)
            if candles and candles.get("s") == "ok":
                hist = pd.DataFrame(
                    {
                        "Close": candles["c"],
                        "Open": candles["o"],
                        "High": candles["h"],
                        "Low": candles["l"],
                        "Volume": candles["v"],
                    },
                    index=pd.to_datetime(candles["t"], unit="s"),
                )
        except Exception:
            pass

        # Normalise to the same keys the agents already expect
        info = {
            "longName": profile.get("name", symbol),
            "sector": profile.get("finnhubIndustry"),
            "industry": profile.get("finnhubIndustry"),
            "currentPrice": quote.get("c"),
            "fiftyTwoWeekHigh": metrics.get("52WeekHigh"),
            "fiftyTwoWeekLow": metrics.get("52WeekLow"),
            "trailingPE": metrics.get("peBasicExclExtraTTM") or metrics.get("peTTM"),
            "forwardPE": metrics.get("peNormalizedAnnual"),
            "pegRatio": metrics.get("pegRatio"),
            "revenueGrowth": metrics.get("revenueGrowthTTMYoy"),
            "grossMargins": metrics.get("grossMarginTTM"),
            "operatingMargins": metrics.get("operatingMarginTTM"),
            "freeCashflow": metrics.get("freeCashFlowPerShareTTM"),
            "debtToEquity": metrics.get("totalDebt/totalEquityAnnual"),
            "returnOnEquity": metrics.get("roeTTM"),
            "beta": metrics.get("beta"),
        }

        return {"info": info, "history": hist}
    except Exception as e:
        logger.warning("Finnhub error for %s: %s", symbol, e)
        return None
