"""
Voice Alert System via Vapi.ai
Triggers an outbound call when a deal scores above threshold.
Requires VAPI_API_KEY, VAPI_PHONE_NUMBER_ID, and ALERT_PHONE_NUMBER in .env

Setup:
1. Sign up at https://vapi.ai (free $10 credit, no card needed)
2. Dashboard > Phone Numbers > Buy a number
3. Copy Phone Number ID into .env as VAPI_PHONE_NUMBER_ID
4. Copy API key into .env as VAPI_API_KEY
5. Add your personal number as ALERT_PHONE_NUMBER
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

VAPI_API_KEY = os.getenv("VAPI_API_KEY", "")
VAPI_PHONE_NUMBER_ID = os.getenv("VAPI_PHONE_NUMBER_ID", "")
ALERT_PHONE = os.getenv("ALERT_PHONE_NUMBER", "")
VAPI_API_URL = "https://api.vapi.ai/call/phone"


def format_deal_summary(deal: dict) -> str:
    return (
        f"Hey Dhaivik, this is your CRE deal alert system. "
        f"A high-scoring deal just hit your pipeline. "
        f"Property type: {deal.get('property_type', 'Unknown')}. "
        f"Market: {deal.get('market', 'Unknown')}. "
        f"Asking price: ${deal.get('asking_price', 0):,.0f}. "
        f"Cap rate: {deal.get('cap_rate', 0)*100:.2f} percent. "
        f"D S C R: {deal.get('dscr', 0):.2f}. "
        f"Deal score: {deal.get('final_score', 0)*100:.0f} out of 100. "
        f"Deal grade: {deal.get('deal_grade', 'N/A')}. "
        f"Log in to your dashboard to review this deal immediately."
    )


def send_voice_alert(deal: dict, dry_run: bool = False) -> dict:
    summary = format_deal_summary(deal)

    if dry_run or not VAPI_API_KEY:
        return {
            "status": "dry_run",
            "message": summary,
            "deal_id": deal.get("property_id"),
        }

    payload = {
        "phoneNumberId": VAPI_PHONE_NUMBER_ID,
        "customer": {
            "number": ALERT_PHONE,
        },
        "assistant": {
            "firstMessage": summary,
            "model": {
                "provider": "openai",
                "model": "gpt-3.5-turbo",
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "You are a CRE deal alert assistant. "
                            "You have just delivered a deal summary to Dhaivik. "
                            "If he asks follow-up questions about the deal metrics, answer clearly. "
                            "Keep responses brief and professional."
                        )
                    }
                ],
            },
            "voice": {
                "provider": "playht",
                "voiceId": "jennifer",
            },
            "endCallMessage": "Good luck with the deal. Goodbye.",
            "maxDurationSeconds": 90,
        },
        "metadata": {
            "property_id": deal.get("property_id"),
            "deal_score": str(deal.get("final_score", "")),
        }
    }

    headers = {
        "Authorization": f"Bearer {VAPI_API_KEY}",
        "Content-Type": "application/json",
    }

    try:
        response = requests.post(VAPI_API_URL, json=payload, headers=headers, timeout=10)
        response.raise_for_status()
        return {"status": "success", "response": response.json()}
    except requests.exceptions.RequestException as e:
        return {"status": "error", "error": str(e)}


def check_and_alert(scored_df, threshold: float = 0.55, dry_run: bool = True) -> list:
    alert_deals = scored_df[scored_df["final_score"] >= threshold].head(3)
    results = []

    for _, deal in alert_deals.iterrows():
        result = send_voice_alert(deal.to_dict(), dry_run=dry_run)
        results.append({
            "property_id": deal["property_id"],
            "score": deal["final_score"],
            "grade": str(deal["deal_grade"]),
            "alert_result": result,
        })

    return results