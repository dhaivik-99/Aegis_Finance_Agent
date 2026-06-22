"""
Risk Manager Agent.

Computes quantitative risk metrics from price history via yfinance:
  - Annualized volatility
  - Max drawdown (1 year)
  - Beta vs SPY
  - Sharpe proxy (return / vol)
"""
import json
import os
import numpy as np
from anthropic import AsyncAnthropic
from core.market_data import get_ticker_data
from core.models import AgentOutput

client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are the Chief Risk Officer at an investment firm.
You evaluate stocks through the lens of downside risk, volatility, and
position sizing discipline. You are not trying to be a bear — you are
trying to ensure that if the thesis is wrong, the portfolio survives.

You focus on: volatility relative to return potential, drawdown history,
liquidity risk, leverage, and tail risks specific to this company.

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:
{
  "stance": "BUY" | "HOLD" | "SELL",
  "confidence": <integer 0-100>,
  "reasoning": "<2-4 sentences on the risk profile and what could go wrong>",
  "key_factors": ["<risk factor 1>", "<risk factor 2>", "<risk factor 3>"]
}"""


def _fetch_risk_metrics(ticker: str) -> dict:
    """Compute risk metrics from cached 1yr price history."""
    ticker_data = get_ticker_data(ticker)
    spy_data = get_ticker_data("SPY")

    hist = ticker_data["history"] if ticker_data else None
    spy_hist = spy_data["history"] if spy_data else None
    info = ticker_data["info"] if ticker_data else {}

    metrics = {"ticker": ticker}

    try:
        if hist is not None and not hist.empty and len(hist) > 20:
            daily_returns = hist["Close"].pct_change().dropna()

            metrics["annualized_vol_pct"] = round(float(daily_returns.std() * np.sqrt(252) * 100), 2)

            rolling_max = hist["Close"].cummax()
            drawdown = (hist["Close"] - rolling_max) / rolling_max
            metrics["max_drawdown_pct"] = round(float(drawdown.min() * 100), 2)

            total_return = (hist["Close"].iloc[-1] - hist["Close"].iloc[0]) / hist["Close"].iloc[0]
            metrics["one_year_return_pct"] = round(float(total_return * 100), 2)

            annualized_vol = float(daily_returns.std() * np.sqrt(252))
            metrics["sharpe_proxy"] = round(total_return / annualized_vol, 2) if annualized_vol else None

            if spy_hist is not None and not spy_hist.empty and len(spy_hist) > 20:
                spy_returns = spy_hist["Close"].pct_change().dropna()
                aligned = daily_returns.align(spy_returns, join="inner")
                if len(aligned[0]) > 20:
                    cov = np.cov(aligned[0], aligned[1])
                    beta = cov[0, 1] / cov[1, 1]
                    metrics["beta_vs_spy"] = round(float(beta), 2)
    except Exception:
        pass

    # Finnhub-sourced fallbacks when history isn't available
    if "beta_vs_spy" not in metrics and info.get("beta"):
        metrics["beta_vs_spy"] = info.get("beta")

    metrics["debt_to_equity"] = info.get("debtToEquity")
    metrics["current_price"] = info.get("currentPrice")
    metrics["fifty_two_week_high"] = info.get("fiftyTwoWeekHigh")
    metrics["fifty_two_week_low"] = info.get("fiftyTwoWeekLow")
    metrics["return_on_equity"] = info.get("returnOnEquity")

    return metrics


async def analyze(ticker: str, context: dict | None = None) -> AgentOutput:
    risk_data = _fetch_risk_metrics(ticker)

    user_prompt = (
        f"Assess the risk profile of {ticker} using these metrics:\n\n"
        f"{json.dumps(risk_data, indent=2)}"
    )

    if context and context.get("other_agents"):
        user_prompt += (
            "\n\nOther committee members said:\n"
            f"{json.dumps(context['other_agents'], indent=2)}\n\n"
            "Consider their upside case, but focus on what could go wrong."
        )

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    raw_text = response.content[0].text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Risk Agent returned non-JSON output.\nRaw: {raw_text}\nError: {e}"
        )

    return AgentOutput(agent_name="Risk Manager", **parsed)
