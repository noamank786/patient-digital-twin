# AI Design

## Architecture

The AI assistant follows a **retrieval-grounded** pattern:

```
User Question
     ↓
PatientRepository.get_patient_context_for_ai(patient_id)
     ↓
Structured patient context dict (no raw SQL)
     ↓
AI Provider (Ollama → OpenAI → Rule-based)
     ↓
Grounded answer + disclaimer
```

## Provider Chain

1. **Ollama (local)** — Queries `http://localhost:11434/api/generate` with llama3.2
2. **OpenAI-compatible** — Uses `OPENAI_API_KEY` if set
3. **Rule-based fallback** — Deterministic pattern-matching answers

## Safety Constraints

- The LLM **cannot execute SQL** — data is pre-fetched by the repository
- The LLM receives only the minimum patient context needed
- The LLM is instructed in the system prompt: "Never invent medical history"
- All answers include a disclaimer
- If the question cannot be answered from available data, the fallback says so explicitly

## Rule-Based Fallback Patterns

| Question Pattern | Answer Template |
|---|---|
| summary/overview/history | Name, age, gender, conditions, medications, hospitals |
| admission/hospital/how many | Count of recorded encounters |
| condition/diagnosis/disease | List of conditions or "none recorded" |
| medication/drug/medicine | List of medications or "none recorded" |
| recent/last/latest | Most recent admission date and hospital |
| missing/incomplete | Lists absent fields: age, blood_type, observations |
| vital/blood pressure/hba1c/dosage | Explicit non-fabrication refusal stating vitals/labs are absent from dataset |
| fallback | General offer to answer specific questions |

## Prompt Template

```
System: You are a medical records assistant for an academic Patient Digital Twin system.
You answer questions ONLY based on the patient data provided to you.
Rules:
- Never invent medical history, measurements, or events not in the data.
- If asked about something not in the data, say clearly that it is not available.
- Be concise and factual.
...

Patient Data (from database):
{json.dumps(patient_context, indent=2)}

User Question: {question}

Answer based only on the data above:
```

## Configuration

Set in `.env`:
```
# Ollama (local, recommended)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2

# OR: OpenAI-compatible
OPENAI_API_KEY=your_key_here
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
```

## What the AI Can Answer

✅ Supported:
- Patient demographic summary
- Number of hospital admissions
- Conditions and medications on record
- Most recent / first admission
- Hospitals and doctors visited
- Missing data fields
- Insurance providers
- Billing overview

❌ Not supported (not in dataset):
- Vital signs trends
- Lab values
- Medication dosages
- Diagnosis reasoning
- Treatment recommendations
- Prognosis
