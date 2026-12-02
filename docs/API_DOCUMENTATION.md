# API Documentation

Interactive Swagger UI is served at `/api/docs` (`http://127.0.0.1:8000/api/docs`) and ReDoc at `/api/redoc`.

All endpoints are prefixed with `/api`.

---

## 1. Health

### `GET /api/health`
Returns service status and active environment.

**Response (`200 OK`):**
```json
{
  "status": "ok",
  "version": "1.0.0",
  "environment": "development"
}
```

---

## 2. Dashboard & Analytics

### `GET /api/dashboard/stats`
Computes live dashboard totals, recent admissions, and admission type breakdown directly from PostgreSQL tables.

**Response (`200 OK`):**
```json
{
  "total_patients": 26,
  "total_encounters": 50,
  "total_conditions": 6,
  "total_hospitals": 3,
  "total_doctors": 4,
  "last_import_at": "2026-12-01T08:00:00",
  "last_import_status": "completed",
  "recent_admissions": [
    {
      "encounter_id": 50,
      "patient_id": 25,
      "patient_name": "Xavier Jackson",
      "admission_date": "2024-04-20",
      "admission_type": "Urgent"
    }
  ],
  "admission_type_counts": {
    "Elective": 17,
    "Emergency": 19,
    "Urgent": 14
  }
}
```

### `GET /api/analytics/admissions`
Aggregates monthly admission counts, average billing, and emergency counts (`DATE_TRUNC('month', admission_date)`).

### `GET /api/analytics/conditions`
Returns medical condition prevalence ranked by encounter and distinct patient counts using `conditions` ↔ `encounter_conditions` ↔ `encounters`.

### `GET /api/analytics/query-performance`
Executes `EXPLAIN ANALYZE` on 3 representative SQL queries (patient list join, date range filter, condition frequency aggregation) inside a read-only transaction and returns execution time (ms), scan type, and plan summary.

### `GET /api/analytics/materialized-dashboard`
Reads cached dashboard metrics from the read-only PostgreSQL materialized view `mv_dashboard_analytics` (including `refreshed_at`).

### `POST /api/analytics/refresh-materialized-view`
Calls PostgreSQL function `refresh_dashboard_analytics()` (`REFRESH MATERIALIZED VIEW CONCURRENTLY mv_dashboard_analytics`), logs the refresh in `audit_logs`, and returns the updated snapshot.

### `GET /api/audit-logs`
Returns recent audit trail entries from `audit_logs`.
- Query params: `entity_type` (`import_batch` | `patient` | `encounter` | `materialized_view`), `limit` (1–200, default `50`).

---

## 3. Patients & Patient Digital Twin

### `GET /api/patients`
Paginated, searchable, filterable patient directory.
- Query params: `page` (default `1`), `page_size` (1–100, default `20`), `search`, `gender`, `blood_type`, `sort_by` (`name` | `age`), `sort_order` (`asc` | `desc`).

### `POST /api/patients`
Creates a patient record and records an entry in `audit_logs` (`entity_type="patient"`, `action="create"`).

### `GET /api/patients/{patient_id}`
Returns the full Patient Digital Twin: demographics, encounters (with hospital, doctor, conditions, medications), imported/recorded observations, and `data_completeness` score.
- Returns `404` if not found.

### `PATCH /api/patients/{patient_id}`
Updates allowed demographic fields (`name`, `age`, `gender`, `blood_type`) and logs changed field names (without PHI values) in `audit_logs`.

### `GET /api/patients/{patient_id}/encounters`
Lists encounters for a patient ordered by `admission_date DESC`.

### `POST /api/patients/{patient_id}/encounters`
Adds a new encounter for an existing patient (validating `discharge_date >= admission_date`) and logs `entity_type="encounter"`, `action="create"` in `audit_logs`.

### `PATCH /api/patients/encounters/{encounter_id}`
Updates encounter attributes (`admission_date`, `discharge_date`, `admission_type`, `room_number`, `insurance_provider`, `billing_amount`, `test_results`) and writes an `audit_logs` update entry.

### `GET /api/patients/{patient_id}/timeline`
Returns a chronological timeline of admission and discharge events derived from `encounters`.

### `POST /api/patients/{patient_id}/ask`
Grounded AI Patient Records Assistant.
- Request body: `{"question": "Summarize this patient's medical history"}` (3–1000 chars).
- Response (`AskResponse`):
  ```json
  {
    "question": "Summarize this patient's medical history",
    "answer": "Patient: Alice Johnson\nAge: 45, Gender: Female, Blood Type: A+\nTotal recorded encounters: 2\n...",
    "provider": "rule_based",
    "referenced_encounters": [1, 27],
    "disclaimer": "⚠️ Academic prototype only. Do not use for clinical decisions, diagnosis, or medical advice.",
    "data_sources": ["PostgreSQL patient_id=1"]
  }
  ```

---

## 4. CSV Ingestion & Import History

### `POST /api/import/preview`
Multipart `.csv` upload (max `UPLOAD_MAX_SIZE_MB`, default `50 MB`). Validates required columns, dates, numeric fields, and returns up to 50 preview rows without writing to the database.
- Errors: `400` (non-CSV file), `413` (exceeds upload size limit).

### `POST /api/import/execute`
Multipart `.csv` upload (max `50 MB`). Runs the transactional import pipeline, deduplicating encounters via `source_record_id`, linking patients safely via `identity_hash`, clamping invalid negative billing, storing rejected row metadata, and writing `audit_logs`.

### `GET /api/import/history`
Returns the latest 20 `import_batches` records ordered by `import_started_at DESC`.

### `GET /api/import/history/{batch_id}/rejected`
Downloads rejected rows recorded for a historical import batch.
- Query param: `format` (`json` | `csv`, default `json`).
- Returns downloadable `batch_{batch_id}_rejected.json` or `batch_{batch_id}_rejected.csv` (`404` if batch not found).
