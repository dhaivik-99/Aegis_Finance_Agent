"""
CRE Data Generator - Simulates property listings with realistic commercial RE metrics.
In production: replace with LoopNet scraper, ATTOM API, or CoStar data feed.
"""

import pandas as pd
import numpy as np
from faker import Faker

fake = Faker()
np.random.seed(42)

PROPERTY_TYPES = ["Office", "Retail", "Industrial", "Multifamily", "Mixed-Use", "Warehouse"]
MARKETS = ["Dallas-Fort Worth", "Houston", "Austin", "San Antonio", "Chicago", "Atlanta"]

def generate_cre_listings(n=50):
    records = []
    for _ in range(n):
        prop_type = np.random.choice(PROPERTY_TYPES)
        market = np.random.choice(MARKETS)
        sqft = int(np.random.choice([
            np.random.randint(2000, 10000),
            np.random.randint(10000, 50000),
            np.random.randint(50000, 200000),
        ]))

        price_psf = {
            "Office": np.random.uniform(80, 300),
            "Retail": np.random.uniform(100, 400),
            "Industrial": np.random.uniform(50, 150),
            "Multifamily": np.random.uniform(120, 350),
            "Mixed-Use": np.random.uniform(100, 280),
            "Warehouse": np.random.uniform(40, 120),
        }[prop_type]

        asking_price = sqft * price_psf
        vacancy_rate = np.random.uniform(0.03, 0.35)
        gross_rent_multiplier = np.random.uniform(8, 18)
        gross_potential_rent = asking_price / gross_rent_multiplier
        effective_gross_income = gross_potential_rent * (1 - vacancy_rate)
        operating_expense_ratio = np.random.uniform(0.30, 0.55)
        noi = effective_gross_income * (1 - operating_expense_ratio)
        cap_rate = noi / asking_price if asking_price > 0 else 0

        ltv = np.random.uniform(0.60, 0.80)
        loan_amount = asking_price * ltv
        interest_rate = np.random.uniform(0.055, 0.085)
        amort_years = 25
        monthly_rate = interest_rate / 12
        n_payments = amort_years * 12
        annual_debt_service = (loan_amount * monthly_rate * (1 + monthly_rate)**n_payments /
                               ((1 + monthly_rate)**n_payments - 1)) * 12
        dscr = noi / annual_debt_service if annual_debt_service > 0 else 0

        equity = asking_price * (1 - ltv)
        cash_flow = noi - annual_debt_service
        cash_on_cash = cash_flow / equity if equity > 0 else 0

        days_on_market = int(np.random.exponential(90))
        price_reduction = np.random.choice([0, 0, 0, 1], p=[0.6, 0.2, 0.1, 0.1])
        tax_delinquent = np.random.choice([0, 1], p=[0.88, 0.12])
        code_violations = np.random.choice([0, 1], p=[0.85, 0.15])

        records.append({
            "property_id": f"CRE-{fake.bothify('??###').upper()}",
            "address": fake.address().replace("\n", ", "),
            "market": market,
            "property_type": prop_type,
            "sqft": sqft,
            "asking_price": round(asking_price, 2),
            "price_psf": round(price_psf, 2),
            "vacancy_rate": round(vacancy_rate, 4),
            "noi": round(noi, 2),
            "cap_rate": round(cap_rate, 4),
            "dscr": round(dscr, 4),
            "cash_on_cash": round(cash_on_cash, 4),
            "annual_debt_service": round(annual_debt_service, 2),
            "loan_amount": round(loan_amount, 2),
            "days_on_market": days_on_market,
            "price_reduction": int(price_reduction),
            "tax_delinquent": int(tax_delinquent),
            "code_violations": int(code_violations),
            "gross_potential_rent": round(gross_potential_rent, 2),
            "effective_gross_income": round(effective_gross_income, 2),
        })

    return pd.DataFrame(records)