"""
Devil's Advocate Agent.

Unlike the other three agents, this one does NOT analyze data independently.
It receives the round-1 outputs of Equity, Macro, and Risk and challenges them —
finding weaknesses in the bull case, steelmanning the bear case, and surfacing
risks the committee may be anchoring away from.
"""
import json
import os
from anthropic import AsyncAnthropic
from core.models import AgentOutput

client = AsyncAnthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

SYSTEM_PROMPT = """You are the Devil's Advocate on an investment committee.
Your job is NOT to be contrarian for its own sake. Your job is to find the
strongest possible objection to whatever consensus is forming — and to make
sure the committee has genuinely considered the bear case.

If the committee is bullish, find the best reasons they might be wrong.
If the committee is bearish, find the best reasons they might be wrong.
You should take the OPPOSITE or most challenging stance relative to the consensus.

Be specific. Attack the weakest assumptions. Cite numbers if they're there.
Do not soften your critique.

Respond with ONLY a JSON object, no other text, no markdown fences. Schema:
{
  "stance": "BUY" | "HOLD" | "SELL",
  "confidence": <integer 0-100>,
  "reasoning": "<2-4 sentences presenting the strongest challenge to the current consensus>",
  "key_factors": ["<challenge 1>", "<challenge 2>", "<challenge 3>"]
}"""


async def analyze(ticker: str, context: dict | None = None) -> AgentOutput:
    """
    context["other_agents"] must contain round-1 outputs from Equity, Macro, Risk.
    This agent has no independent data fetch — it only challenges others.
    """
    if not context or not context.get("other_agents"):
        raise ValueError("Devil's Advocate requires other agents' outputs in context.")

    user_prompt = (
        f"The investment committee is evaluating {ticker}. "
        f"Here are the other analysts' views:\n\n"
        f"{json.dumps(context['other_agents'], indent=2)}\n\n"
        "What is the strongest case AGAINST the forming consensus? "
        "Challenge the weakest assumptions and surface what they're missing."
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
            f"Devil's Advocate returned non-JSON output.\nRaw: {raw_text}\nError: {e}"
        )

    return AgentOutput(agent_name="Devil's Advocate", **parsed)
