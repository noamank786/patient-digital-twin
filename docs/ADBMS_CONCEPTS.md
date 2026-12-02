# ADBMS Concepts Implemented

## A. Normalization

### First Normal Form (1NF)
- Every column contains atomic (indivisible) values
- No repeating groups or arrays in columns
- Example: Medical conditions and medications are stored in separate join tables (`encounter_conditions`, `encounter_medications`), NOT as comma-separated strings in `encounters`

### Second Normal Form (2NF)
- Every non-key attribute depends on the whole primary key
- Eliminated partial dependencies:
  - `hospital_name` is in `hospitals`, not repeated in `encounters`
  - `doctor_name` is in `doctors`, not repeated in `encounters`
  - `condition_name` is in `conditions`, not repeated per encounter row

### Third Normal Form (3NF)
- Eliminated transitive dependencies:
  - `encounters.hospital_id` → `hospitals.hospital_name` (not stored in encounters)
  - `encounters.doctor_id` → `doctors.doctor_name` (not stored in encounters)
  - No derived attributes stored (billing totals computed at query time)

### Result
- A hospital name change requires 1 UPDATE in `hospitals`
- No data anomalies on insert/delete/update of related records

---

## B. Indexes

| Index Name | Table | Columns | Type | Purpose |
|---|---|---|---|---|
| ix_patients_name | patients | name | B-tree | Name search |
| ix_patients_name_trgm | patients | name (gin_trgm_ops) | GIN | Fuzzy substring search |
| ix_encounters_patient_id | encounters | patient_id | B-tree | Patient → encounters lookup |
| ix_encounters_admission_date | encounters | admission_date | B-tree | Date range filtering |
| ix_encounters_hospital_id | encounters | hospital_id | B-tree | Hospital aggregation |
| ix_observations_patient_id | observations | patient_id | B-tree | Patient → observations |
| ix_observations_recorded_at | observations | recorded_at | B-tree | Time-series queries |
| ix_audit_logs_entity | audit_logs | entity_type, entity_id | B-tree | Audit trail lookup |
| ix_audit_logs_timestamp | audit_logs | timestamp | B-tree | Chronological audit queries |

All indexes are created in `migrations/versions/0001_initial.py`.

Run `python scripts/query_benchmark.py` to execute `EXPLAIN ANALYZE` before and after temporarily dropping these secondary indexes. Note that on tiny samples (< 1,000 rows), PostgreSQL's cost optimizer intentionally chooses `Seq Scan` because 1 heap page read is cheaper than index-tree traversal; on the full 55,500-row dataset, `Index Scan` / `Bitmap Index Scan` provides substantial speedups.

---

## C. Complex SQL Queries

### Patient Encounter Summary
```sql
SELECT p.patient_id, p.name, p.age, p.gender, p.blood_type,
       COUNT(DISTINCT e.encounter_id)       AS total_encounters,
       MIN(e.admission_date)                AS first_admission,
       MAX(e.admission_date)                AS last_admission,
       SUM(e.billing_amount)                AS total_billing,
       COUNT(DISTINCT ec.condition_id)      AS distinct_conditions,
       COUNT(DISTINCT em.medication_id)     AS distinct_medications
FROM patients p
LEFT JOIN encounters e ON e.patient_id = p.patient_id
LEFT JOIN encounter_conditions ec ON ec.encounter_id = e.encounter_id
LEFT JOIN encounter_medications em ON em.encounter_id = e.encounter_id
GROUP BY p.patient_id, p.name, p.age, p.gender, p.blood_type;
```

### Monthly Admissions with Emergency Breakdown
```sql
SELECT
    TO_CHAR(DATE_TRUNC('month', admission_date), 'YYYY-MM') AS month,
    COUNT(*) AS admissions,
    ROUND(AVG(billing_amount)::numeric, 2) AS avg_billing,
    COUNT(CASE WHEN admission_type = 'Emergency' THEN 1 END) AS emergency_count
FROM encounters
WHERE admission_date IS NOT NULL
GROUP BY DATE_TRUNC('month', admission_date)
ORDER BY DATE_TRUNC('month', admission_date);
```

### Condition Frequency (Two-level JOIN)
```sql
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

## D. Transactions

The import service wraps all operations in a single SQLAlchemy session (transaction):

```python
# Pseudocode
with db.begin():
    batch = ImportBatch(status='running')
    db.add(batch); db.flush()  # get batch_id

    for row in csv_rows:
        patient = get_or_create(Patient, identity_hash=...)
        hospital = get_or_create(Hospital, hospital_name=...)
        encounter = Encounter(patient_id=patient.id, ...)
        db.add(encounter)
        # conditions, medications, observations...

    batch.status = 'completed'
    db.add(AuditLog(...))
    db.commit()  # atomically commits everything
# If any exception → automatic ROLLBACK
```

---

## E. Database Views

Three views created in migration 0001:

```sql
-- 1. Patient encounter summary
CREATE VIEW patient_encounter_summary AS
SELECT p.patient_id, p.name, ...,
       COUNT(DISTINCT e.encounter_id) AS total_encounters, ...
FROM patients p LEFT JOIN encounters e ...;

-- 2. Monthly admission statistics  
CREATE VIEW admission_monthly_stats AS
SELECT DATE_TRUNC('month', admission_date) AS month,
       COUNT(*) AS admissions, ...
FROM encounters GROUP BY month;

-- 3. Condition frequency
CREATE VIEW condition_frequency AS
SELECT c.condition_name,
       COUNT(ec.encounter_id) AS encounter_count, ...
FROM conditions c JOIN encounter_conditions ec ... ;
```

---

## F. Audit Logging (Service Code + PostgreSQL Triggers)

Audit entries are written automatically for imports, materialized view refreshes, and patient/encounter mutations via both:
1. **Service layer (`audit_service.py`)** during CSV imports and API creates/updates
2. **PostgreSQL triggers (`trg_audit_patients`, `trg_audit_encounters`)** on `patients` and `encounters` for direct SQL mutations (`INSERT`, `UPDATE`, `DELETE`)

```sql
-- Example audit row written on import:
INSERT INTO audit_logs (actor, action, entity_type, entity_id, metadata_json)
VALUES ('system', 'import', 'import_batch', '42',
        '{"filename": "healthcare_dataset.csv", "imported": 54966, "rejected": 0}');

-- Query recent audit history across imports, patients, encounters, and matview refreshes:
SELECT audit_id, actor, action, entity_type, entity_id, timestamp, metadata_json
FROM audit_logs
ORDER BY timestamp DESC
LIMIT 20;
```

---

## G. Query Optimization

The `/api/analytics/query-performance` endpoint runs EXPLAIN ANALYZE on 3 representative queries and returns:
- Execution time in milliseconds
- Whether an index was used in the query plan
- First 5 lines of the EXPLAIN ANALYZE output

Example output:
```
Seq Scan on patients  (cost=0.00..4.50 rows=50 width=120) (actual time=0.012..0.018 rows=50 loops=1)
  ->  Hash Join  (cost=... actual time=0.032..0.045 rows=50 loops=1)
Execution Time: 0.087 ms
```

---

## H. Data Integrity

| Constraint Type | Example |
|---|---|
| PRIMARY KEY | `patient_id`, `encounter_id` on all tables |
| UNIQUE | `identity_hash`, `hospital_name`, `source_record_id` |
| FOREIGN KEY CASCADE | `encounters.patient_id` → delete cascade |
| FOREIGN KEY SET NULL | `encounters.hospital_id` → set null on hospital delete |
| CHECK age | `age >= 0 AND age <= 150` |
| CHECK gender | `gender IN ('Male','Female','Other','Unknown')` |
| CHECK admission_type | `admission_type IN ('Elective','Emergency','Urgent','Unknown')` |
| CHECK discharge | `discharge_date IS NULL OR discharge_date >= admission_date` |
| CHECK billing | `billing_amount IS NULL OR billing_amount >= 0` |
| Parameterized queries | SQLAlchemy ORM — no raw string SQL interpolation |

---

## I. Read-Only Materialized View & Refresh Function

Implemented in `migrations/versions/0002_audit_triggers_and_matview.py` and exposed via `/api/analytics/materialized-dashboard` and `/api/analytics/refresh-materialized-view` (plus `python scripts/demo_materialized_view.py`):

```sql
-- Read precomputed dashboard metrics (O(1) single-row lookup)
SELECT * FROM mv_dashboard_analytics;

-- Attempt to mutate directly (PostgreSQL enforces read-only protection):
UPDATE mv_dashboard_analytics SET total_patients = 0;
-- ERROR: cannot change materialized view "mv_dashboard_analytics"

-- Refresh concurrently using the stored PL/pgSQL function:
SELECT refresh_dashboard_analytics();
```
