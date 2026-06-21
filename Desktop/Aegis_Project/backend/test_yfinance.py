"""
Smoke test: verify the yfinance cache layer works before running the full pipeline.
Run from backend/: python test_yfinance.py
"""
import sys
import os

sys.path.insert(0, os.path.dirname(__file__))

from core.market_data import get_ticker_data


def main() -> None:
    print("Fetching SPY (first call — should hit Yahoo Finance)...")
    data = get_ticker_data("SPY")
    if data is None:
        print("FAIL: get_ticker_data returned None.")
        print("Yahoo Finance may still be rate-limiting you. Wait a minute and retry.")
        sys.exit(1)

    info = data["info"]
    hist = data["history"]

    print(f"  Name:          {info.get('longName', 'N/A')}")
    print(f"  Current price: {info.get('currentPrice') or info.get('regularMarketPrice', 'N/A')}")
    print(f"  History rows:  {len(hist)}")
    if not hist.empty:
        print(f"  Date range:    {hist.index[0].date()} → {hist.index[-1].date()}")
        print(f"  Last close:    {hist['Close'].iloc[-1]:.2f}")

    print("\nFetching SPY again (should be a cache hit — no network call)...")
    data2 = get_ticker_data("SPY")
    assert data2 is data, "Expected same object from cache"
    print("  Cache hit confirmed (same object returned).")

    print("\nAll checks passed.")


if __name__ == "__main__":
    main()
