"""
Monte Carlo simulation — bootstrap historical daily returns into a return distribution.
Simple NumPy implementation, not regime-aware.
"""
import numpy as np
import yfinance as yf


def run(ticker: str, horizon_days: int = 30, n_simulations: int = 10_000) -> dict:
    hist = yf.Ticker(ticker).history(period="2y")
    if hist.empty or len(hist) < 30:
        raise ValueError(f"Not enough price history for {ticker}")

    daily_returns = hist["Close"].pct_change().dropna().values
    current_price = float(hist["Close"].iloc[-1])

    # Bootstrap: sample with replacement, compound over horizon
    rng = np.random.default_rng(seed=42)
    sampled = rng.choice(daily_returns, size=(n_simulations, horizon_days), replace=True)
    final_returns = (1 + sampled).prod(axis=1) - 1
    final_prices = current_price * (1 + final_returns)

    var_95 = float(np.percentile(final_returns, 5) * 100)
    var_99 = float(np.percentile(final_returns, 1) * 100)

    return {
        "ticker": ticker,
        "current_price": round(current_price, 2),
        "horizon_days": horizon_days,
        "n_simulations": n_simulations,
        "mean_return_pct": round(float(final_returns.mean() * 100), 2),
        "median_return_pct": round(float(np.median(final_returns) * 100), 2),
        "std_return_pct": round(float(final_returns.std() * 100), 2),
        "var_95_pct": round(var_95, 2),
        "var_99_pct": round(var_99, 2),
        "price_p10": round(float(np.percentile(final_prices, 10)), 2),
        "price_p50": round(float(np.percentile(final_prices, 50)), 2),
        "price_p90": round(float(np.percentile(final_prices, 90)), 2),
        "prob_positive_pct": round(float((final_returns > 0).mean() * 100), 1),
    }
