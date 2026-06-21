"""
Macro Economist Agent.

Pulls live market proxies via yfinance (no FRED key required):
  - SPY trend vs 200-day MA (equity market regime)
  - ^VIX level (fear / risk-off pressure)
  - TLT price trend (bond market / rate direction)
  - ^TNX 10-year yield (absolute rate level)
"""
import asyncio
import json
import os
from concurrent.futures import ThreadPoolExecutor
from anthropic import AsyncAnthropic
from core.market_data import get_ticker_data
from core.models import AgentOutput

client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are a macro economist at a global macro hedge fund.
You evaluate stocks through the lens of the macroeconomic environment:
interest rates, credit conditions, dollar strength, risk appetite, and
business cycle positioning.

You care deeply about whether the current macro regime favors or punishes
this type of company — a great business can be a terrible investment in the
wrong macro environment.

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:
{
  "stance": "BUY" | "HOLD" | "SELL",
  "confidence": <integer 0-100>,
  "reasoning": "<2-4 sentences explaining your macro view and its impact on this stock>",
  "key_factors": ["<macro factor 1>", "<macro factor 2>", "<macro factor 3>"]
}"""


def _fetch_macro_context(ticker: str) -> dict:
    """Pull macro proxies in parallel via the shared cache."""
    proxies = {
        "SPY": "S&P 500 ETF",
        "^VIX": "Volatility Index",
        "TLT": "20yr Treasury Bond ETF",
        "^TNX": "10-Year Treasury Yield",
    }
    all_symbols = list(proxies.keys()) + ([ticker] if ticker not in proxies else [])

    with ThreadPoolExecutor(max_workers=len(all_symbols)) as executor:
        results = dict(zip(all_symbols, executor.map(get_ticker_data, all_symbols)))

    macro = {}
    missing: list[str] = []
    for symbol, label in proxies.items():
        data = results.get(symbol)
        hist = data["history"] if data else None
        if hist is None or hist.empty:
            missing.append(label)
            continue
        try:
            price = float(hist["Close"].iloc[-1])
            avg_6mo = float(hist["Close"].tail(126).mean())
            pct_change_1mo = (
                float((hist["Close"].iloc[-1] - hist["Close"].iloc[-21]) / hist["Close"].iloc[-21] * 100)
                if len(hist) >= 21 else None
            )
            macro[symbol] = {
                "label": label,
                "current": round(price, 2),
                "6mo_avg": round(avg_6mo, 2),
                "vs_avg": "above" if price > avg_6mo else "below",
                "1mo_change_pct": round(pct_change_1mo, 2) if pct_change_1mo is not None else None,
            }
        except Exception:
            missing.append(label)

    data = results.get(ticker)
    if data:
        info = data["info"]
        macro["target"] = {
            "ticker": ticker,
            "sector": info.get("sector"),
            "industry": info.get("industry"),
            "beta": info.get("beta"),
        }

    if missing:
        macro["_data_gaps"] = f"Macro context incomplete — data unavailable for: {', '.join(missing)}"

    return macro


async def analyze(ticker: str, context: dict | None = None) -> AgentOutput:
    loop = asyncio.get_event_loop()
    macro_data = await loop.run_in_executor(None, _fetch_macro_context, ticker)

    user_prompt = (
        f"Analyze {ticker} from a macro perspective using this market data:\n\n"
        f"{json.dumps(macro_data, indent=2)}"
    )

    if macro_data.get("_data_gaps"):
        user_prompt += (
            f"\n\nIMPORTANT: {macro_data['_data_gaps']}. "
            "You must explicitly acknowledge this gap in your reasoning field "
            "rather than reasoning as if you had complete data."
        )

    if context and context.get("other_agents"):
        user_prompt += (
            "\n\nOther committee members said:\n"
            f"{json.dumps(context['other_agents'], indent=2)}\n\n"
            "Consider their views but prioritize the macro signal."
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
            f"Macro Agent returned non-JSON output.\nRaw: {raw_text}\nError: {e}"
        )

    return AgentOutput(agent_name="Macro Economist", **parsed)
