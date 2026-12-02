# Database Design

## Normalization Decisions

### Why this schema instead of a flat table?

The raw CSV has columns like:
`Name, Age, Gender, Blood Type, Medical Condition, Date of Admission, Doctor, Hospital, ...`

Storing all this in one flat table would create:

| Problem | Example |
|---|---|
| Data duplication | "Sunrise General Hospital" repeated 1,000 times |
| Update anomaly | Changing hospital name requires 1,000 updates |
| Insertion anomaly | Can't add a hospital without adding a patient |
| Deletion anomaly | Deleting last patient at a hospital removes the hospital |

The normalized schema eliminates all these anomalies.

---

## Table Definitions

### patients
- One row per **identified** patient
- `identity_hash = SHA-256(lowercase name | known gender | blood_type | yob:<approx_birth_year>)` (salted with `source_record_id` whenever secondary identifiers are missing so patients are never auto-merged by name alone)
- `age` stored as integer with `CHECK` constraint (`0–150`)
- `created_at` / `updated_at` for audit trail
- Audited automatically via PostgreSQL `trg_audit_patients` trigger on direct SQL changes and via `audit_service` on API/ETL writes

### hospitals
- One row per distinct hospital name
- UNIQUE constraint prevents duplicates

### doctors
- One row per distinct doctor name
- UNIQUE constraint prevents duplicates

### conditions
- Lookup table: one row per distinct medical condition name

### medications
- Lookup table: one row per distinct medication name

### encounters
- One row per hospital admission from the CSV
- FKs to: patients, hospitals, doctors, import_batches
- source_record_id (SHA-256 of key fields) prevents duplicate imports
- CHECK constraints on dates and billing

### encounter_conditions
- Many-to-many join: one encounter can have multiple conditions
- UNIQUE(encounter_id, condition_id) prevents duplicates

### encounter_medications
- Many-to-many join: one encounter can have multiple medications
- UNIQUE(encounter_id, medication_id) prevents duplicates

### observations
- Time-stamped clinical observations
- source column distinguishes: 'imported' | 'manual' | 'synthetic'
- Currently populated only from Test Results field in CSV

### import_batches
- One row per import run
- Tracks progress, counts, completion status, and `rejected_rows_json` (up to 500 rejected rows for downloadable audit reports)

### audit_logs
- Records every import batch, materialized view refresh, and patient/encounter mutation (`create`, `update`, `delete`, `import`, `refresh`)
- Populated by `audit_service.py` for application/ETL writes AND by PostgreSQL triggers (`trg_audit_patients`, `trg_audit_encounters`) for direct SQL mutations
- Does NOT store sensitive patient PHI (names/diagnoses)

---

## Indexes

All indexes are justified by actual query patterns:

```sql
-- Name search (ilike wildcard)
CREATE INDEX ix_patients_name ON patients(name);

-- FK join performance
CREATE INDEX ix_encounters_patient_id ON encounters(patient_id);

-- Date range filtering
CREATE INDEX ix_encounters_admission_date ON encounters(admission_date);

-- Hospital aggregation
CREATE INDEX ix_encounters_hospital_id ON encounters(hospital_id);

-- Observation time-series
CREATE INDEX ix_observations_patient_id ON observations(patient_id);
CREATE INDEX ix_observations_recorded_at ON observations(recorded_at);

-- Audit trail queries
CREATE INDEX ix_audit_logs_entity ON audit_logs(entity_type, entity_id);
CREATE INDEX ix_audit_logs_timestamp ON audit_logs(timestamp);
```

---

## Views

```sql
-- 1. Patient encounter summary
CREATE VIEW patient_encounter_summary AS
SELECT p.patient_id, p.name, p.age, p.gender, p.blood_type,
       COUNT(DISTINCT e.encounter_id)       AS total_encounters,
       MIN(e.admission_date)                AS first_admission,
       MAX(e.admission_date)                AS last_admission,
       SUM(e.billing_amount)                AS total_billing,
       COUNT(DISTINCT ec.condition_id)      AS distinct_conditions,
       COUNT(DISTINCT em.medication_id)     AS distinct_medications
FROM patients p
LEFT JOIN encounters e     ON e.patient_id = p.patient_id
LEFT JOIN encounter_conditions ec ON ec.encounter_id = e.encounter_id
LEFT JOIN encounter_medications em ON em.encounter_id = e.encounter_id
GROUP BY p.patient_id, p.name, p.age, p.gender, p.blood_type;

-- 2. Monthly stats
CREATE VIEW admission_monthly_stats AS
SELECT DATE_TRUNC('month', admission_date) AS month,
       COUNT(*) AS admissions,
       AVG(billing_amount) AS avg_billing,
       COUNT(CASE WHEN admission_type = 'Emergency' THEN 1 END) AS emergency_count
FROM encounters
WHERE admission_date IS NOT NULL
GROUP BY DATE_TRUNC('month', admission_date)
ORDER BY month;

-- 3. Condition frequency
CREATE VIEW condition_frequency AS
SELECT c.condition_name,
       COUNT(ec.encounter_id) AS encounter_count,
       COUNT(DISTINCT e.patient_id) AS patient_count
FROM conditions c
JOIN encounter_conditions ec ON ec.condition_id = c.condition_id
JOIN encounters e ON e.encounter_id = ec.encounter_id
GROUP BY c.condition_name
ORDER BY encounter_count DESC;
```

---

## Materialized View & Refresh Function (`0002_audit_triggers_and_matview.py`)

PostgreSQL materialized views are inherently **read-only** (`INSERT`/`UPDATE`/`DELETE` are rejected by the engine) and cache precomputed aggregates for instant dashboard reads:

```sql
CREATE MATERIALIZED VIEW mv_dashboard_analytics AS
SELECT
    1::INTEGER AS id,
    (SELECT COUNT(*) FROM patients)::INTEGER AS total_patients,
    (SELECT COUNT(*) FROM encounters)::INTEGER AS total_encounters,
    (SELECT COUNT(*) FROM conditions)::INTEGER AS total_conditions,
    (SELECT COUNT(*) FROM hospitals)::INTEGER AS total_hospitals,
    (SELECT COUNT(*) FROM doctors)::INTEGER AS total_doctors,
    COUNT(CASE WHEN admission_type = 'Emergency' THEN 1 END)::INTEGER AS emergency_encounters,
    COUNT(CASE WHEN admission_type = 'Urgent' THEN 1 END)::INTEGER AS urgent_encounters,
    COUNT(CASE WHEN admission_type = 'Elective' THEN 1 END)::INTEGER AS elective_encounters,
    COUNT(CASE WHEN admission_type = 'Unknown' THEN 1 END)::INTEGER AS unknown_encounters,
    ROUND(AVG(billing_amount)::numeric, 2) AS avg_billing_amount,
    ROUND(COALESCE(SUM(billing_amount), 0)::numeric, 2) AS total_billing_amount,
    NOW() AS refreshed_at
FROM encounters;

CREATE UNIQUE INDEX ux_mv_dashboard_analytics_id ON mv_dashboard_analytics (id);

CREATE OR REPLACE FUNCTION refresh_dashboard_analytics()
RETURNS TIMESTAMP WITHOUT TIME ZONE AS $$
DECLARE
    v_refreshed_at TIMESTAMP WITHOUT TIME ZONE;
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY mv_dashboard_analytics;
    SELECT refreshed_at INTO v_refreshed_at FROM mv_dashboard_analytics LIMIT 1;
    RETURN v_refreshed_at;
END;
$$ LANGUAGE plpgsql;
```
