"""
Evaluation layer — checks past recommendations against actual price performance.

Run manually:   python evaluation.py
Or hit the API: GET /evaluate?days=30
"""
import sqlite3
import yfinance as yf
from datetime import datetime, timezone

DB_PATH = "aegis.db"


def _get_current_price(ticker: str) -> float | None:
    try:
        info = yf.Ticker(ticker).info
        return float(info.get("currentPrice") or info.get("regularMarketPrice") or 0) or None
    except Exception:
        return None


def _was_correct(stance: str, actual_return_pct: float) -> bool:
    if stance == "BUY":
        return actual_return_pct > 0
    if stance == "SELL":
        return actual_return_pct < 0
    # HOLD: within ±5%
    return abs(actual_return_pct) <= 5.0


def check_recommendations(days: int = 30) -> list[dict]:
    """
    Find all recommendations older than `days` days that haven't been evaluated yet.
    Fetch current price, compute return, write outcome to DB.
    Returns list of outcome records created.
    """
    conn = sqlite3.connect(DB_PATH)

    already_checked = {
        row[0]
        for row in conn.execute("SELECT recommendation_id FROM outcomes").fetchall()
    }

    rows = conn.execute(
        "SELECT id, ticker, created_at, stance, price_at_recommendation "
        "FROM recommendations ORDER BY created_at"
    ).fetchall()

    outcomes = []
    for rec_id, ticker, created_at, stance, entry_price in rows:
        if rec_id in already_checked:
            continue

        created = datetime.fromisoformat(created_at).replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        elapsed = (now - created).days

        if elapsed < days:
            continue

        current_price = _get_current_price(ticker)
        if not current_price or not entry_price:
            continue

        actual_return = (current_price - entry_price) / entry_price * 100
        correct = _was_correct(stance, actual_return)

        conn.execute(
            """INSERT INTO outcomes
               (recommendation_id, days_elapsed, price_at_check, actual_return_pct, was_correct)
               VALUES (?, ?, ?, ?, ?)""",
            (rec_id, elapsed, current_price, round(actual_return, 4), int(correct)),
        )
        conn.commit()

        outcomes.append({
            "recommendation_id": rec_id,
            "ticker": ticker,
            "stance": stance,
            "days_elapsed": elapsed,
            "entry_price": entry_price,
            "current_price": current_price,
            "actual_return_pct": round(actual_return, 2),
            "was_correct": correct,
        })

    conn.close()
    return outcomes


def get_calibration() -> list[dict]:
    """
    Return calibration data: for each confidence bucket (0-10, 10-20, ... 90-100),
    what % of predictions were actually correct?
    """
    conn = sqlite3.connect(DB_PATH)
    rows = conn.execute(
        """SELECT r.confidence, o.was_correct
           FROM outcomes o
           JOIN recommendations r ON r.id = o.recommendation_id"""
    ).fetchall()
    conn.close()

    buckets: dict[int, dict] = {i: {"correct": 0, "total": 0} for i in range(0, 100, 10)}
    for confidence, was_correct in rows:
        bucket = min((confidence // 10) * 10, 90)
        buckets[bucket]["total"] += 1
        buckets[bucket]["correct"] += was_correct

    return [
        {
            "bucket_label": f"{b}-{b+10}%",
            "confidence_min": b,
            "confidence_max": b + 10,
            "total": v["total"],
            "correct": v["correct"],
            "hit_rate": round(v["correct"] / v["total"] * 100, 1) if v["total"] else None,
        }
        for b, v in sorted(buckets.items())
    ]


if __name__ == "__main__":
    print("Checking recommendations (30-day window)...")
    outcomes = check_recommendations(days=30)
    if outcomes:
        for o in outcomes:
            status = "✓" if o["was_correct"] else "✗"
            print(f"{status} {o['ticker']} {o['stance']}: {o['actual_return_pct']:+.1f}% in {o['days_elapsed']}d")
    else:
        print("No recommendations ready to evaluate yet.")
