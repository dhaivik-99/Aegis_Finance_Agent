"""
Aegis backend entrypoint.

Run: uvicorn main:app --reload
Then visit http://localhost:8000/docs for interactive API docs.
"""
from dotenv import load_dotenv
load_dotenv()

import json
import sqlite3
from datetime import datetime

import yfinance as yf
from fastapi import FastAPI, HTTPException
from agents import equity_agent
from agents.debate_engine import run_committee
from core.market_data import get_ticker_data
import evaluation
import monte_carlo

app = FastAPI(title="Aegis")

DB_PATH = "aegis.db"


def _get_price(ticker: str) -> float:
    data = get_ticker_data(ticker)
    if data:
        info = data["info"]
        price = info.get("currentPrice") or info.get("regularMarketPrice")
        if price:
            return float(price)
        hist = data.get("history")
        if hist is not None and not hist.empty:
            return float(hist["Close"].iloc[-1])
    return 0.0


def _log_recommendation(consensus, price: float) -> int:
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.execute(
        """INSERT INTO recommendations
           (ticker, stance, confidence, position_size_pct, synthesis, agent_votes_json, price_at_recommendation)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (
            consensus.ticker,
            consensus.stance,
            consensus.confidence,
            consensus.position_size_pct,
            consensus.synthesis,
            json.dumps([v.model_dump() for v in consensus.agent_votes]),
            price,
        ),
    )
    conn.commit()
    rec_id = cursor.lastrowid
    conn.close()
    return rec_id


@app.get("/")
def root():
    return {"status": "Aegis backend running"}


@app.get("/analyze/equity/{ticker}")
async def analyze_equity(ticker: str):
    """Test the Equity Agent in isolation. Try: GET /analyze/equity/NVDA"""
    try:
        result = await equity_agent.analyze(ticker.upper())
        return result
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}")


@app.get("/analyze/{ticker}")
async def analyze_full(ticker: str):
    """
    Run the full 4-agent investment committee for a ticker.
    Logs the result to aegis.db and returns the consensus recommendation.
    Try: GET /analyze/NVDA
    """
    ticker = ticker.upper()
    try:
        consensus = await run_committee(ticker)
        price = _get_price(ticker)
        rec_id = _log_recommendation(consensus, price)
        return {
            "recommendation_id": rec_id,
            "price_at_recommendation": price,
            **consensus.model_dump(),
        }
    except ValueError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {e}")


@app.get("/recommendations")
def list_recommendations():
    """Return all logged recommendations."""
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        "SELECT id, ticker, created_at, stance, confidence, position_size_pct, price_at_recommendation "
        "FROM recommendations ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return [
        {
            "id": r[0], "ticker": r[1], "created_at": r[2],
            "stance": r[3], "confidence": r[4],
            "position_size_pct": r[5], "price_at_recommendation": r[6],
        }
        for r in rows
    ]


@app.post("/evaluate")
def evaluate(days: int = 30):
    """Check recommendations older than `days` days against actual price. Writes outcomes to DB."""
    try:
        outcomes = evaluation.check_recommendations(days=days)
        return {"evaluated": len(outcomes), "outcomes": outcomes}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/calibration")
def calibration():
    """Return calibration data: confidence bucket vs actual hit rate."""
    try:
        return evaluation.get_calibration()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/monte-carlo/{ticker}")
def monte_carlo_sim(ticker: str, horizon_days: int = 30, n_simulations: int = 10000):
    """Run Monte Carlo simulation for a ticker. Try: GET /monte-carlo/AAPL"""
    try:
        return monte_carlo.run(ticker.upper(), horizon_days=horizon_days, n_simulations=n_simulations)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
