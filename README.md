# AI-Based Patient Digital Twin Database

> **Academic Project** — B.Tech Computer Science, Advanced Database Management Systems (ADBMS)
>
> ⚠️ This is an educational prototype. It is NOT a clinical system. Do not use for medical decisions, diagnosis, or treatment.

---

## Project Overview

A **Patient Digital Twin** is a structured virtual representation of a patient's available healthcare information. This system ingests hospital encounter records from the Kaggle Healthcare Dataset, normalizes them into a PostgreSQL relational database, and provides:

- A rich web dashboard to explore patient records
- An AI assistant that answers questions grounded in database records
- Advanced database features: normalization, indexing, transactions, audit logging, views, and query performance analysis

---

## Problem Statement

Healthcare data is often stored in flat files with repeated, denormalized records and no reliable patient identifier. This project demonstrates how raw encounter-level data can be:

1. Normalized into a 3NF relational schema
2. Made queryable and analytically useful
3. Enriched with AI-grounded question-answering
4. Extended toward a patient digital twin concept

---

## Technology Stack

| Layer | Technology |
|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, Recharts, Lucide React, React Router |
| Backend | Python 3.13, FastAPI, SQLAlchemy 2.x, Pydantic, Alembic |
| Database | PostgreSQL 16 |
| AI | Ollama (llama3.2, local) → OpenAI API → Rule-based fallback |
| DevOps | Docker Compose |

---

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker Desktop (for PostgreSQL)

### 1. Clone and configure

```bash
git clone <repo>
cd patient-digital-twin
cp .env.example .env
# Edit .env with your settings (defaults work with Docker Compose)
```

### 2. Start PostgreSQL

```bash
docker compose up -d postgres
```

### 3. Install and migrate the backend

```bash
cd backend
pip install -r requirements.txt
cd ..
# Run migrations (from backend/ directory)
cd backend
alembic upgrade head
cd ..
```

### 4. Import the dataset

```bash
# Option A: Use the included sample (50 rows, synthetic)
python scripts/import_csv.py --file data/samples/sample_healthcare.csv --sample

# Option B: Use the real Kaggle dataset (download from https://www.kaggle.com/datasets/prasad22/healthcare-dataset)
python scripts/import_csv.py --file data/healthcare_dataset.csv
```

### 5. Run ADBMS CLI Demos & Index Benchmark

```bash
# Read-only materialized view + refresh_dashboard_analytics() demo
python scripts/demo_materialized_view.py

# EXPLAIN ANALYZE index comparison benchmark (with/without indexes)
python scripts/query_benchmark.py
```

### 5. Start the backend

```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs available at: http://localhost:8000/api/docs

### 6. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Dashboard available at: http://localhost:5173

---

## Optional: AI with Ollama

```bash
# Start Ollama alongside PostgreSQL
docker compose --profile ai up -d

# Pull the model (one-time, ~2 GB)
docker exec pdt_ollama ollama pull llama3.2

# Add to .env:
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
```

If Ollama is not configured, the AI assistant uses a deterministic rule-based fallback. Answers are always grounded in database records.

---

## Database Schema

See `docs/DATABASE_DESIGN.md` for the full ER diagram and normalization decisions.

### Table Summary

| Table | Purpose |
|---|---|
| `patients` | One row per identified patient (name+gender+blood_type hash) |
| `hospitals` | Deduplicated hospital names |
| `doctors` | Deduplicated doctor names |
| `conditions` | Lookup table of medical condition names |
| `medications` | Lookup table of medication names |
| `encounters` | One row per hospital admission (FK to patient, hospital, doctor) |
| `encounter_conditions` | Many-to-many join: encounter ↔ conditions |
| `encounter_medications` | Many-to-many join: encounter ↔ medications |
| `observations` | Time-stamped clinical observations (Test Results from CSV) |
| `import_batches` | Tracks every CSV import run |
| `audit_logs` | Records every significant write operation |

### Database Views & Materialized View

| Object | Kind | Purpose |
|---|---|---|
| `patient_encounter_summary` | `VIEW` | Aggregated patient stats |
| `admission_monthly_stats` | `VIEW` | Monthly admission counts |
| `condition_frequency` | `VIEW` | Conditions ranked by encounter count |
| `mv_dashboard_analytics` | `MATERIALIZED VIEW` | Read-only cached dashboard snapshot refreshed via `refresh_dashboard_analytics()` |

---

## ER Diagram

```mermaid
erDiagram
    PATIENTS {
        int patient_id PK
        string identity_hash UK
        string name
        int age
        string gender
        string blood_type
        datetime created_at
        datetime updated_at
    }
    HOSPITALS {
        int hospital_id PK
        string hospital_name UK
    }
    DOCTORS {
        int doctor_id PK
        string doctor_name UK
    }
    CONDITIONS {
        int condition_id PK
        string condition_name UK
    }
    MEDICATIONS {
        int medication_id PK
        string medication_name UK
    }
    ENCOUNTERS {
        int encounter_id PK
        int patient_id FK
        int hospital_id FK
        int doctor_id FK
        int import_batch_id FK
        date admission_date
        date discharge_date
        string admission_type
        string room_number
        string insurance_provider
        decimal billing_amount
        string test_results
        string source_record_id UK
    }
    ENCOUNTER_CONDITIONS {
        int id PK
        int encounter_id FK
        int condition_id FK
    }
    ENCOUNTER_MEDICATIONS {
        int id PK
        int encounter_id FK
        int medication_id FK
    }
    OBSERVATIONS {
        int observation_id PK
        int patient_id FK
        int encounter_id FK
        string observation_type
        string value
        datetime recorded_at
        string source
    }
    IMPORT_BATCHES {
        int batch_id PK
        string filename
        datetime import_started_at
        int records_imported
        string status
    }
    AUDIT_LOGS {
        int audit_id PK
        string actor
        string action
        string entity_type
        datetime timestamp
    }

    PATIENTS ||--o{ ENCOUNTERS : "has"
    PATIENTS ||--o{ OBSERVATIONS : "has"
    HOSPITALS ||--o{ ENCOUNTERS : "hosts"
    DOCTORS ||--o{ ENCOUNTERS : "treats"
    ENCOUNTERS ||--o{ ENCOUNTER_CONDITIONS : "has"
    ENCOUNTERS ||--o{ ENCOUNTER_MEDICATIONS : "has"
    ENCOUNTERS ||--o{ OBSERVATIONS : "linked to"
    CONDITIONS ||--o{ ENCOUNTER_CONDITIONS : "in"
    MEDICATIONS ||--o{ ENCOUNTER_MEDICATIONS : "in"
    IMPORT_BATCHES ||--o{ ENCOUNTERS : "sourced from"
```

---

## Data Flow

```mermaid
flowchart LR
    CSV[healthcare_dataset.csv] --> IMPORT[Import Service]
    IMPORT --> VALIDATE{Validate row}
    VALIDATE -->|Valid| TX[Transaction]
    VALIDATE -->|Invalid| REJECT[Rejected rows]
    TX --> PATIENTS[(patients)]
    TX --> ENCOUNTERS[(encounters)]
    TX --> CONDITIONS[(conditions)]
    TX --> MEDICATIONS[(medications)]
    TX --> AUDIT[(audit_logs)]
    PATIENTS --> API[FastAPI Backend]
    ENCOUNTERS --> API
    API --> REACT[React Frontend]
    REACT --> DASH[Dashboard]
    REACT --> TWIN[Patient Twin]
    TWIN --> AI_SVC[AI Service]
    AI_SVC --> OLLAMA{Ollama available?}
    OLLAMA -->|Yes| LLM[llama3.2]
    OLLAMA -->|No| RULES[Rule-based fallback]
    LLM --> ANSWER[Grounded Answer]
    RULES --> ANSWER
```

---

## Dataset

**Source:** https://www.kaggle.com/datasets/prasad22/healthcare-dataset

**Columns:** Name, Age, Gender, Blood Type, Medical Condition, Date of Admission, Doctor, Hospital, Insurance Provider, Billing Amount, Room Number, Admission Type, Discharge Date, Medication, Test Results

**Limitations:**
- Synthetic data (not real EHR records)
- No unique patient ID
- No longitudinal vital signs or lab values
- Single condition and medication per encounter row

See `data/README.md` and `docs/DATASET_ANALYSIS.md` for full analysis.

---

## Running Tests

```bash
cd backend
pytest tests/ -v
```

Tests use SQLite (no PostgreSQL required) via a session-scoped fixture.

---

## API Documentation

Interactive docs: http://localhost:8000/api/docs (Swagger UI)

See [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md) for full request/response schemas and [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) for viva-ready SQL queries.

Key endpoints:
- `GET /api/health` — Health check
- `GET /api/dashboard/stats` — Aggregated dashboard metrics
- `GET /api/patients` / `POST /api/patients` / `PATCH /api/patients/{id}` — Patient list & audited mutations
- `GET /api/patients/{id}` — Full patient digital twin
- `POST /api/patients/{id}/encounters` / `PATCH /api/patients/encounters/{encounter_id}` — Audited encounter mutations
- `GET /api/patients/{id}/timeline` — Chronological event timeline
- `POST /api/patients/{id}/ask` — AI assistant question
- `GET /api/analytics/admissions` — Monthly admissions
- `GET /api/analytics/conditions` — Condition frequency
- `GET /api/analytics/query-performance` — EXPLAIN ANALYZE results
- `GET /api/analytics/materialized-dashboard` — Read-only materialized view snapshot
- `POST /api/analytics/refresh-materialized-view` — Refresh materialized view
- `GET /api/audit-logs` — Inspect audit trail entries
- `POST /api/import/preview` — Validate CSV without writing (50 MB limit)
- `POST /api/import/execute` — Transactional CSV import
- `GET /api/import/history` — Past import batches
- `GET /api/import/history/{batch_id}/rejected` — Download rejected rows (`json` or `csv`)

---

## ADBMS Concepts Demonstrated

| Concept | Implementation |
|---|---|
| Normalization (3NF) | Separate tables for hospitals, doctors, conditions, medications |
| Indexing | B-tree indexes on FK columns and date ranges; GIN trigram for name search |
| Complex SQL | JOINs, GROUP BY, DATE_TRUNC, conditional aggregation, CTEs |
| Transactions | Full import pipeline in a single SQLAlchemy transaction |
| Views | 3 database views for common aggregations |
| Audit Logging | audit_logs table records all import events |
| Query Optimization | EXPLAIN ANALYZE results displayed in Analytics page |
| Data Integrity | CHECK constraints, UNIQUE constraints, FK with cascade |
| Parameterized Queries | SQLAlchemy ORM — no raw string interpolation |

---

## Known Limitations

- No user authentication (academic prototype)
- Patient identity matching is approximate (name + gender + blood type hash)
- The dataset contains no vital signs → no longitudinal trend charts
- Ollama requires ~4 GB RAM for llama3.2
- Test coverage does not include PostgreSQL-specific features (uses SQLite)

---

## Future Enhancements

- Real patient authentication with role-based access
- HL7 FHIR data ingestion for real EHR data
- Materialized view refresh on schedule
- Longitudinal vital sign tracking
- Comparative analytics across patient cohorts
- HIPAA-compliant data handling (would require full security audit)

---

## Project Structure

```
patient-digital-twin/
├── backend/
│   ├── app/
│   │   ├── api/routes/      # FastAPI endpoints
│   │   ├── core/            # Settings/config
│   │   ├── db/              # Database engine and session
│   │   ├── models/          # SQLAlchemy ORM models
│   │   ├── repositories/    # Database query layer
│   │   ├── schemas/         # Pydantic request/response models
│   │   ├── services/        # Business logic (import, AI)
│   │   └── main.py          # FastAPI application
│   ├── tests/               # Pytest test suite
│   └── requirements.txt
├── frontend/
│   └── src/
│       ├── api/             # Axios API client
│       ├── pages/           # React page components
│       └── App.tsx          # Router and layout
├── migrations/              # Alembic migration files
├── data/
│   ├── samples/             # Sample 50-row CSV
│   └── README.md            # Dataset documentation
├── docs/                    # Extended documentation
├── scripts/                 # CLI tools
├── docker-compose.yml
├── .env.example
└── README.md
```
