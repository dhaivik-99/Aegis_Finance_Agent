"""
Debate Engine + Portfolio Manager synthesis.

Flow:
  1. Round 1 — Equity, Macro, Risk analyze independently (async, parallel)
  2. Devil's Advocate challenges the round-1 consensus
  3. Portfolio Manager synthesizes all 4 views into a final recommendation
"""
import asyncio
import json
import os
from anthropic import AsyncAnthropic
from core.models import AgentOutput, ConsensusOutput
from agents import equity_agent, macro_agent, risk_agent, devils_advocate_agent

client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

PM_SYSTEM_PROMPT = """You are the Portfolio Manager chairing an investment committee.
You have heard from four analysts: an Equity Analyst, a Macro Economist, a Risk Manager,
and a Devil's Advocate who challenged their views.

Your job is to synthesize their inputs into a final investment decision. Weigh each view
by its quality of reasoning, not just its stance. A well-argued minority view should shift
your confidence even if it doesn't change your stance.

Position sizing: scale with conviction.
  - Confidence 80-100 → up to 5% position
  - Confidence 60-79  → up to 3% position
  - Confidence 40-59  → up to 1.5% position
  - Confidence < 40   → 0% (pass)

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:
{
  "stance": "BUY" | "HOLD" | "SELL",
  "confidence": <integer 0-100>,
  "position_size_pct": <float, max position size as % of portfolio>,
  "synthesis": "<3-5 sentences summarizing the committee debate and your final reasoning>"
}"""


async def run_committee(ticker: str) -> ConsensusOutput:
    """
    Run the full investment committee for a ticker.
    Returns a ConsensusOutput ready to be logged to the DB.
    """
    # Round 1: run sequentially to avoid Yahoo Finance rate limiting
    equity_out = await equity_agent.analyze(ticker)
    macro_out = await macro_agent.analyze(ticker)
    risk_out = await risk_agent.analyze(ticker)

    round1 = [equity_out, macro_out, risk_out]
    round1_dicts = [r.model_dump() for r in round1]

    # Devil's Advocate challenges round-1 consensus
    da_out = await devils_advocate_agent.analyze(
        ticker, context={"other_agents": round1_dicts}
    )

    all_agents = round1 + [da_out]
    all_dicts = [a.model_dump() for a in all_agents]

    # Portfolio Manager synthesizes
    pm_prompt = (
        f"Investment committee evaluation of {ticker}.\n\n"
        f"Agent outputs:\n{json.dumps(all_dicts, indent=2)}\n\n"
        "Synthesize a final recommendation."
    )

    response = await client.messages.create(
        model="claude-sonnet-4-6",
        max_tokens=1000,
        system=PM_SYSTEM_PROMPT,
        messages=[{"role": "user", "content": pm_prompt}],
    )

    raw_text = response.content[0].text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()

    try:
        pm_parsed = json.loads(raw_text)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Portfolio Manager returned non-JSON output.\nRaw: {raw_text}\nError: {e}"
        )

    return ConsensusOutput(
        ticker=ticker,
        agent_votes=all_agents,
        **pm_parsed,
    )
