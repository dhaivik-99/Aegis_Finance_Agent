# Aegis — AI Investment Committee

## What this is
A multi-agent system where 4 distinct AI agents (Equity, Macro, Risk, Devil's Advocate)
analyze a stock independently, debate, and produce a consensus recommendation with a
confidence score. Every recommendation is logged and later checked against actual price
performance to build a calibration record (did 80% confidence calls actually hit 80%?).

Portfolio piece for finance/quant recruiting. Built solo, ~2-4 hrs/week. Every piece must
actually run end-to-end before adding the next piece. No half-built layers.

## Scope discipline — READ THIS BEFORE ADDING FEATURES
This project descends from a much larger 9-layer spec (full regime database, LangGraph,
portfolio optimization suite, self-learning weight adjustment, 8-page frontend). That
version was explicitly cut down because it was 300-500+ hrs of work. **Do not rebuild
toward that version.** If a request seems to be reintroducing that scope, say so explicitly
before doing it.

### In scope (build these, in this order)
1. 4 agents (Equity, Macro, Risk, Devil's Advocate) — each a single structured Claude API
   call with a distinct system prompt/persona. Output: stance, confidence (0-100), reasoning.
2. Debate engine — agents see each other's outputs, one more round, then a Portfolio
   Manager agent synthesizes consensus stance + confidence + position size.
3. Evaluation/calibration layer — SQLite log of every recommendation; a script that checks
   price N days later and records correct/incorrect; a calibration chart (confidence bucket
   vs actual hit rate).
4. Monte Carlo — bootstrap historical daily returns (NumPy, not regime-aware) into a return
   distribution + VaR. ~20-30 lines, not a scenario engine.
5. Historical analogs — hardcoded curated table of ~15-20 comparisons with written
   rationale. NOT a learned similarity model.
6. Frontend — 3 pages only: Dashboard, Committee (watch agents debate), Calibration chart.

### Explicitly OUT of scope (do not build, mention as "future work" only)
- LangGraph or any heavy agent orchestration framework — plain Python function calls /
  async calls are enough for 4 agents
- Portfolio optimization suite (Kelly, risk parity, mean-variance) — use simple
  confidence-weighted position sizing instead
- Self-learning / automatic weight adjustment loop — log the data, don't build the loop
- Multi-table relational regime database — macro context comes from a live FRED pull
  injected into the Macro Agent's prompt, not a stored regime table
- 8-page frontend — 3 pages only
- Postgres — SQLite is enough at this scale; don't add infra complexity

## Tech stack
- Backend: Python, FastAPI
- DB: SQLite (file-based, `aegis.db`)
- Agent reasoning: Anthropic API (claude-sonnet-4-6), structured JSON output
- Market data: yfinance (no API key needed) for prices; FRED API (free key) for macro
- Monte Carlo: NumPy
- Frontend: React + TypeScript (Vite), plain CSS or minimal Tailwind — no heavy UI kit
- No Docker, no k8s, no message queues. Keep infra minimal.

## Current status
Skeleton just created. Equity Agent is the first fully-implemented reference agent —
copy its pattern (prompt structure, JSON output parsing, error handling) for Macro, Risk,
and Devil's Advocate agents.

## Conventions
- Each agent lives in `backend/agents/<name>_agent.py`, exposes one function:
  `async def analyze(ticker: str, context: dict) -> AgentOutput`
- `AgentOutput` is a Pydantic model: `{stance, confidence, reasoning, key_factors}`
- All agent prompts ask Claude to respond in JSON only — parse and validate with Pydantic,
  fail loudly if it doesn't validate (don't silently coerce garbage into a recommendation)
- Every recommendation that reaches "consensus" gets written to the `recommendations` table
  immediately — the evaluation layer depends on this being complete, not retrofitted
