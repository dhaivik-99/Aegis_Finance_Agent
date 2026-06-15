"""
CRE Deal Scoring Engine
- Rule-based financial scoring (cap rate, DSCR, CoC)
- ML model that ranks deals by investment attractiveness
- Flags distressed/motivated seller signals
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
import joblib
import os

SCORE_WEIGHTS = {
    "cap_rate_score": 0.25,
    "dscr_score": 0.25,
    "coc_score": 0.20,
    "distress_score": 0.20,
    "vacancy_score": 0.10,
}

CAP_RATE_BENCHMARKS = {
    "Office": 0.065,
    "Retail": 0.065,
    "Industrial": 0.055,
    "Multifamily": 0.050,
    "Mixed-Use": 0.060,
    "Warehouse": 0.058,
}


def compute_rule_scores(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    # Cap rate score: normalize relative to 3%-8% range
    df["cap_rate_score"] = np.clip((df["cap_rate"] - 0.03) / 0.05, 0, 1)

    # DSCR score: 0.3 minimum observed, 1.5 is excellent
    df["dscr_score"] = np.clip((df["dscr"] - 0.3) / 1.2, 0, 1)

    # Cash-on-cash score: -0.25 to +0.05 observed range
    df["coc_score"] = np.clip((df["cash_on_cash"] + 0.25) / 0.30, 0, 1)

    # Distress score: motivated seller signals increase deal probability
    df["distress_score"] = (
        (df["days_on_market"] > 90).astype(float) * 0.35 +
        df["price_reduction"] * 0.35 +
        df["tax_delinquent"] * 0.20 +
        df["code_violations"] * 0.10
    )

    # Vacancy score: lower vacancy = better (inverted)
    df["vacancy_score"] = 1 - np.clip(df["vacancy_rate"] / 0.30, 0, 1)

    # Weighted composite rule score
    df["rule_score"] = sum(
        df[col] * weight for col, weight in SCORE_WEIGHTS.items()
    )

    return df


def train_ml_model(df: pd.DataFrame):
    df = compute_rule_scores(df)

    features = [
        "cap_rate", "dscr", "cash_on_cash", "vacancy_rate",
        "noi", "price_psf", "days_on_market", "price_reduction",
        "tax_delinquent", "code_violations", "sqft",
    ]

    X = df[features].fillna(0)
    y = df["rule_score"]

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

    pipeline = Pipeline([
        ("scaler", StandardScaler()),
        ("model", GradientBoostingRegressor(
            n_estimators=200,
            max_depth=4,
            learning_rate=0.05,
            random_state=42
        ))
    ])

    pipeline.fit(X_train, y_train)

    os.makedirs("models", exist_ok=True)
    joblib.dump(pipeline, "models/deal_scorer.pkl")
    joblib.dump(features, "models/features.pkl")

    train_score = pipeline.score(X_train, y_train)
    test_score = pipeline.score(X_test, y_test)

    return pipeline, features, train_score, test_score


def score_deals(df: pd.DataFrame, model_path="models/deal_scorer.pkl") -> pd.DataFrame:
    df = compute_rule_scores(df)

    if os.path.exists(model_path):
        pipeline = joblib.load(model_path)
        features = joblib.load("models/features.pkl")
        X = df[features].fillna(0)
        df["ml_score"] = pipeline.predict(X)
    else:
        df["ml_score"] = df["rule_score"]

    # Final blended score
    df["final_score"] = (df["rule_score"] * 0.4 + df["ml_score"] * 0.6).clip(0, 1)
    df["deal_grade"] = pd.cut(
        df["final_score"],
        bins=[0, 0.20, 0.35, 0.50, 0.65, 1.01],
        labels=["F", "D", "C", "B", "A"],
        right=False
    )
    df["alert_worthy"] = df["final_score"] >= 0.55

    return df.sort_values("final_score", ascending=False)