# Aegis — AI Investment Committee

A multi-agent system where AI agents with distinct analytical personas (Equity, Macro,
Risk, Devil's Advocate) independently analyze a stock, debate their views, and produce
a consensus recommendation with a confidence score — which is then tracked over time
to measure whether that confidence is actually well-calibrated.

See `CLAUDE.md` for the full scope, architecture decisions, and build order. Read that
file before adding features — it documents what's deliberately cut and why.

## Setup (today — get the skeleton running)

```bash
cd backend
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env
# open .env and paste in your Anthropic API key

python core/db.py                 # creates aegis.db
uvicorn main:app --reload
```

Then open http://localhost:8000/docs and try `GET /analyze/equity/NVDA`.

If that returns a JSON object with `stance`, `confidence`, `reasoning`, and
`key_factors` — the core pattern works end to end. Everything else is repeating
this pattern 3 more times (Macro, Risk, Devil's Advocate) and then building the
debate engine that calls all 4 and synthesizes them.

## Build order (see CLAUDE.md for full detail)
1. ✅ Equity Agent (reference implementation, done)
2. Macro Agent, Risk Agent, Devil's Advocate Agent — copy `agents/equity_agent.py`'s
   pattern, change the data source and system prompt
3. Debate engine — calls all 4 agents twice (round 1 independent, round 2 with each
   other's outputs as context), then a Portfolio Manager agent synthesizes consensus
4. Wire consensus output into `recommendations` table
5. Evaluation script — checks price N days after a recommendation, logs to `outcomes`
6. Monte Carlo + historical analogs (small, isolated additions)
7. Frontend — 3 pages (Dashboard, Committee, Calibration)

## Working in this repo with Claude Code
Open this folder in VS Code, install the Claude Code extension, and it will read
`CLAUDE.md` automatically for context. Good first prompt once the skeleton is running:

> "Read CLAUDE.md. I want to build the Macro Agent next, following the same pattern
> as agents/equity_agent.py. For data, pull a couple of FRED series instead of
> company fundamentals."
