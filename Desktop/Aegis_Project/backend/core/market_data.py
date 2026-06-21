"""
Shared yfinance data layer with in-memory TTL cache.

All agents call get_ticker_data() instead of yf.Ticker() directly so that:
  - The same symbol fetched by multiple agents (e.g. NVDA in equity + risk,
    SPY in macro + risk) is only downloaded once per 15-minute window.
  - Rate-limit failures and retries are handled in one place, not scattered.
"""
import logging
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

_TTL = 900        # 15 minutes for successful fetches
_TTL_NONE = 60    # 60 seconds for failed fetches — avoid N×3s timeouts per request
_FETCH_TIMEOUT = 3   # seconds — fail fast on 429; agents handle None gracefully

_cache: dict[str, tuple[float, dict | None]] = {}  # symbol -> (fetch_time, data_or_None)


def get_ticker_data(symbol: str) -> dict | None:
    """
    Return {"info": dict, "history": pd.DataFrame} for symbol.

    history is 1 year of daily OHLCV. Cached in memory for 15 minutes.
    Failed fetches are cached for 60s so all 4 agents share one timeout hit.
    Returns None if Yahoo is unavailable or times out.
    """
    now = time.monotonic()
    entry = _cache.get(symbol)
    if entry:
        age = now - entry[0]
        ttl = _TTL if entry[1] is not None else _TTL_NONE
        if age < ttl:
            return entry[1]

    data = _fetch(symbol)

    if data is None:
        logger.warning("Yahoo Finance unavailable for %s — agents will use empty data", symbol)

    _cache[symbol] = (now, data)
    return data


def _fetch(symbol: str) -> dict | None:
    """Single yfinance fetch attempt with a hard timeout. Returns None on any failure."""
    executor = ThreadPoolExecutor(max_workers=1)
    future = executor.submit(_fetch_blocking, symbol)
    executor.shutdown(wait=False)  # don't block on thread cleanup after timeout
    try:
        return future.result(timeout=_FETCH_TIMEOUT)
    except FuturesTimeoutError:
        logger.warning("yfinance timed out for %s after %ds", symbol, _FETCH_TIMEOUT)
        return None
    except Exception as e:
        logger.warning("yfinance error for %s: %s", symbol, e)
        return None


def _fetch_blocking(symbol: str) -> dict | None:
    try:
        t = yf.Ticker(symbol)
        info: dict = {}
        try:
            info = t.info or {}
        except Exception:
            pass

        hist = pd.DataFrame()
        try:
            hist = t.history(period="1y")
        except Exception:
            pass

        if not info and hist.empty:
            return None

        return {"info": info, "history": hist}
    except Exception:
        return None
