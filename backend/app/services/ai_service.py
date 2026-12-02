"""AI assistant service for patient record queries.

Architecture:
  1. PatientRepository retrieves the minimum necessary patient data.
  2. A prompt is constructed with that data only – no raw SQL exposed to LLM.
  3. LLM is queried (Ollama → OpenAI → rule-based fallback).
  4. Response is returned with source attribution and disclaimer.

The LLM cannot execute SQL or modify the database. All data retrieval
happens through parameterized repository methods before the LLM is called.
"""

import json
import re
import time
from typing import Optional

import httpx

from app.core.config import get_settings
from app.schemas.schemas import AskResponse

settings = get_settings()

DISCLAIMER = (
    "⚠️ Academic prototype only. "
    "Do not use for clinical decisions, diagnosis, or medical advice."
)

SYSTEM_PROMPT = """You are a medical records assistant for an academic Patient Digital Twin system.
You answer questions ONLY based on the patient data provided to you.
Rules:
- Never invent medical history, measurements, or events not in the data.
- If asked about something not in the data, say clearly that it is not available.
- Be concise and factual.
- Reference specific encounters, dates, or conditions from the data when relevant.
- Do not provide general medical advice or diagnostic conclusions.
"""


# ─────────────────────────────────────────────────────────────────────────────
# Rule-based fallback
# ─────────────────────────────────────────────────────────────────────────────

def _rule_based_answer(question: str, context: dict) -> str:
    """Deterministic rule-based answers when no LLM is available."""
    q = question.lower()
    name = context.get("name", "the patient")
    encounters = context.get("encounters", [])
    total_enc = context.get("total_encounters", 0)

    if any(kw in q for kw in ["summar", "overview", "history"]):
        conditions = list({c for e in encounters for c in e.get("conditions", [])})
        medications = list({m for e in encounters for m in e.get("medications", [])})
        hospitals = list({e.get("hospital") for e in encounters if e.get("hospital")})
        lines = [
            f"Patient: {name}",
            f"Age: {context.get('age', 'Unknown')}, Gender: {context.get('gender', 'Unknown')}, Blood Type: {context.get('blood_type', 'Unknown')}",
            f"Total recorded encounters: {total_enc}",
            f"Conditions on record: {', '.join(conditions) if conditions else 'None recorded'}",
            f"Medications on record: {', '.join(medications) if medications else 'None recorded'}",
            f"Hospitals visited: {', '.join(hospitals) if hospitals else 'None recorded'}",
        ]
        return "\n".join(lines)

    if any(kw in q for kw in ["admission", "hospital", "how many"]):
        return f"{name} has {total_enc} hospital encounter(s) recorded in the database."

    if any(kw in q for kw in ["condition", "diagnosis", "disease"]):
        conditions = list({c for e in encounters for c in e.get("conditions", [])})
        if conditions:
            return f"Medical condition(s) recorded for {name}: {', '.join(conditions)}."
        return f"No medical conditions are recorded for {name} in the available data."

    if any(kw in q for kw in ["medication", "drug", "medicine", "prescription"]):
        medications = list({m for e in encounters for m in e.get("medications", [])})
        if medications:
            return f"Medication(s) listed for {name}: {', '.join(medications)}."
        return f"No medications are recorded for {name} in the available data."

    if any(kw in q for kw in ["recent", "last", "latest"]):
        sorted_enc = sorted(
            [e for e in encounters if e.get("admission_date")],
            key=lambda e: e["admission_date"],
            reverse=True,
        )
        if sorted_enc:
            latest = sorted_enc[0]
            return (
                f"Most recent admission for {name}: {latest['admission_date']} "
                f"at {latest.get('hospital', 'unknown hospital')} "
                f"({latest.get('admission_type', 'unknown type')} admission)."
            )
        return f"No admission dates are recorded for {name}."

    if any(kw in q for kw in ["missing", "incomplete", "available"]):
        obs_count = context.get("observations_count", 0)
        fields_missing = []
        if not context.get("age"):
            fields_missing.append("age")
        if not context.get("blood_type"):
            fields_missing.append("blood type")
        if obs_count == 0:
            fields_missing.append("longitudinal observations (vitals, labs)")
        if fields_missing:
            return f"Data gaps for {name}: {', '.join(fields_missing)}."
        return f"The available fields for {name} appear reasonably complete based on the dataset."

    if any(kw in q for kw in ["vital", "blood pressure", "bp", "heart rate", "pulse", "hba1c", "glucose", "bmi", "weight", "cholesterol", "creatinine", "dosage", "dose", "prognosis"]):
        return (
            f"That information is not available in the stored database records for {name}. "
            f"The imported dataset does not contain vital signs, numeric lab values, or medication dosages "
            f"(only {total_enc} encounter record(s) and categorical Test Results when provided)."
        )

    return (
        f"I can answer questions about {name}'s recorded medical data, "
        f"including their {total_enc} encounter(s), conditions, medications, "
        f"and hospital history. Please ask a more specific question."
    )


# ─────────────────────────────────────────────────────────────────────────────
# Ollama provider
# ─────────────────────────────────────────────────────────────────────────────

async def _ask_ollama(question: str, context: dict) -> Optional[str]:
    """Query Ollama's local REST API."""
    if not settings.ollama_base_url:
        return None

    prompt = f"""Patient Data (from database):
{json.dumps(context, indent=2, default=str)}

User Question: {question}

Answer based only on the data above:"""

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.ollama_base_url}/api/generate",
                json={
                    "model": settings.ollama_model,
                    "prompt": prompt,
                    "system": SYSTEM_PROMPT,
                    "stream": False,
                    "options": {"temperature": 0.1, "num_predict": 512},
                },
            )
            if resp.status_code == 200:
                return resp.json().get("response", "").strip()
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# OpenAI-compatible provider
# ─────────────────────────────────────────────────────────────────────────────

async def _ask_openai(question: str, context: dict) -> Optional[str]:
    if not settings.openai_api_key:
        return None

    prompt = f"""Patient Data (from database):
{json.dumps(context, indent=2, default=str)}

User Question: {question}"""

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.openai_base_url}/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json={
                    "model": settings.openai_model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.1,
                    "max_tokens": 512,
                },
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return None


# ─────────────────────────────────────────────────────────────────────────────
# Main entry point
# ─────────────────────────────────────────────────────────────────────────────

async def answer_patient_question(
    question: str,
    patient_context: dict,
) -> AskResponse:
    """Answer a question about a patient using available AI provider."""
    referenced_encounters = [
        e["encounter_id"]
        for e in patient_context.get("encounters", [])
    ]

    answer: Optional[str] = None
    provider = "rule_based"

    # 1. Try Ollama (local)
    answer = await _ask_ollama(question, patient_context)
    if answer:
        provider = f"ollama ({settings.ollama_model})"
    else:
        # 2. Try OpenAI-compatible
        answer = await _ask_openai(question, patient_context)
        if answer:
            provider = f"openai ({settings.openai_model})"
        else:
            # 3. Rule-based fallback
            answer = _rule_based_answer(question, patient_context)
            provider = "rule_based"

    return AskResponse(
        question=question,
        answer=answer,
        provider=provider,
        referenced_encounters=referenced_encounters[:10],
        disclaimer=DISCLAIMER,
        data_sources=[f"PostgreSQL patient_id={patient_context.get('patient_id')}"],
    )
