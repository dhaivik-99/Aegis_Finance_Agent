"""
Equity Analyst Agent.

This is the REFERENCE implementation. Macro, Risk, and Devil's Advocate agents
should follow this exact pattern:
  1. Gather whatever real data this agent's lens needs
  2. Build a system prompt that gives Claude a distinct persona + that data
  3. Force JSON-only output
  4. Parse into AgentOutput, fail loudly if it doesn't validate

Only the data-gathering and system prompt should differ between agents.
"""
import json
import os
from anthropic import AsyncAnthropic
from core.market_data import get_ticker_data
from core.models import AgentOutput

client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are a senior equity analyst at a top-tier investment firm.
You evaluate companies on fundamentals: revenue growth, margins, free cash flow,
return on invested capital, valuation multiples, and competitive moat.

You are rigorous and skeptical of hype. You do not chase momentum. You care about
whether the business is actually good, not whether the stock has been going up.

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:
{
  "stance": "BUY" | "HOLD" | "SELL",
  "confidence": <integer 0-100>,
  "reasoning": "<2-4 sentences explaining your view>",
  "key_factors": ["<factor 1>", "<factor 2>", "<factor 3>"]
}"""


def _fetch_fundamentals(ticker: str) -> dict:
    data = get_ticker_data(ticker)
    info = data["info"] if data else {}
    return {
        "ticker": ticker,
        "name": info.get("longName", ticker),
        "sector": info.get("sector"),
        "revenue_growth": info.get("revenueGrowth"),
        "gross_margins": info.get("grossMargins"),
        "operating_margins": info.get("operatingMargins"),
        "free_cashflow": info.get("freeCashflow"),
        "pe_ratio": info.get("trailingPE"),
        "forward_pe": info.get("forwardPE"),
        "peg_ratio": info.get("pegRatio"),
        "debt_to_equity": info.get("debtToEquity"),
        "return_on_equity": info.get("returnOnEquity"),
        "current_price": info.get("currentPrice"),
        "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
        "fifty_two_week_low": info.get("fiftyTwoWeekLow"),
    }


async def analyze(ticker: str, context: dict | None = None) -> AgentOutput:
    """
    Run the Equity Analyst's evaluation of a ticker.
    `context` is reserved for debate-round info (other agents' outputs) — unused
    in round 1, passed in round 2 by the debate engine.
    """
    fundamentals = _fetch_fundamentals(ticker)

    user_prompt = f"Analyze {ticker} based on this data:\n\n{json.dumps(fundamentals, indent=2)}"

    if context and context.get("other_agents"):
        user_prompt += (
            "\n\nOther analysts on the committee said:\n"
            f"{json.dumps(context['other_agents'], indent=2)}\n\n"
            "You may revise your view in light of their points, but only if their "
            "evidence genuinely changes your assessment — don't cave to consensus."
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
            f"Equity Agent returned non-JSON output, refusing to fake a result.\n"
            f"Raw output: {raw_text}\nError: {e}"
        )

    return AgentOutput(agent_name="Equity Analyst", **parsed)
