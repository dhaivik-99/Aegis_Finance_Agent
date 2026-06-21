"""
Database setup. Run once: `python core/db.py`
Creates aegis.db with two tables — that's all you need for now.
"""
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticker TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    stance TEXT NOT NULL,
    confidence INTEGER NOT NULL,
    position_size_pct REAL NOT NULL,
    synthesis TEXT NOT NULL,
    agent_votes_json TEXT NOT NULL,
    price_at_recommendation REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS outcomes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER NOT NULL REFERENCES recommendations(id),
    checked_at TEXT NOT NULL DEFAULT (datetime('now')),
    days_elapsed INTEGER NOT NULL,
    price_at_check REAL NOT NULL,
    actual_return_pct REAL NOT NULL,
    was_correct INTEGER NOT NULL
);
"""

if __name__ == "__main__":
    conn = sqlite3.connect("aegis.db")
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    print("aegis.db created with recommendations + outcomes tables.")
