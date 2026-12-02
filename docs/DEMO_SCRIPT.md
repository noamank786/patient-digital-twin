# Demo Script — Faculty Viva Guide

## 1. Start the Application (2 min)

```bash
# Terminal 1: PostgreSQL
docker compose up -d postgres

# Terminal 2: Backend
cd backend
uvicorn app.main:app --reload

# Terminal 3: Frontend
cd frontend
npm run dev
```

Open http://localhost:5173

---

## 2. Import Data (3 min)

Navigate to **Import Data** page.

1. Click "Browse" and select `data/samples/sample_healthcare.csv` (or `data/samples/healthcare_sample.csv`)
2. Click **Validate CSV** — show the preview table with Valid/Warning/Rejected rows
3. Point out: missing columns are caught, bad dates flagged, duplicates prevented, and upload > 50 MB is rejected (`413`)
4. Click **Import to Database** — show the result (50 imported, 0 rejected) and the **Download Rejected Rows** feature in Import History
5. Navigate to **Dashboard** — stats now show real numbers

**Viva talking point:** "The import is fully transactional — if any step fails mid-import, the database rolls back to the previous consistent state."

---

## 3. Patient List (2 min)

Navigate to **Patients** page.

1. Show pagination controls
2. Type a name in the search box — results filter in real time
3. Use the Blood Type dropdown to filter
4. Sort by Age descending

**Viva talking point:** "This uses a parameterized SQLAlchemy query with optional WHERE clauses — no string interpolation, no SQL injection risk."

---

## 4. Patient Digital Twin (5 min)

Click any patient with 2+ encounters (e.g., Alice Johnson).

1. **Overview card** — age, gender, blood type, encounter count
2. **Data Completeness** — show the percentage bar and missing fields
3. **Medical Conditions** — distinct conditions across all encounters
4. **Medications** — distinct medications
5. **Encounter History** table — scroll through admissions, types, billing
6. **Event Timeline** — chronological view of admissions and discharges
7. **AI Assistant** — click "Summarize this patient's medical history"
   - Show the answer with provider label (rule_based or ollama)
   - Show the disclaimer at the bottom
8. Try: "What data is missing from this profile?"

**Viva talking point:** "The AI retrieves patient data through parameterized repository methods, then passes a structured JSON context to the LLM. It cannot execute arbitrary SQL."

---

## 5. Analytics (3 min)

Navigate to **Analytics** page.

1. **Monthly Admissions** bar chart — total and emergency breakdown
2. **Conditions Distribution** pie chart
3. **Query Performance** section — scroll down
   - Show EXPLAIN ANALYZE output for 3 queries
   - Point to "Index used" / "Sequential scan" badge

**Viva talking point:** "These EXPLAIN ANALYZE results demonstrate that our indexes on `admission_date` and `patient_id` are being used by the PostgreSQL query planner."

---

## 6. ADBMS Concepts (5 min)

Navigate to **DB Concepts** page.

Walk through each concept:
- Click **Normalization** → explain 1NF/2NF/3NF with the SQL example
- Click **Indexing** → list all 9 indexes and their purpose
- Click **Transactions** → show the import pseudocode
- Click **Database Views** → show the 3 views
- Click **Audit Logging** → show the SQL query to read audit entries
- Click **Data Integrity** → list all CHECK constraints

---

## 7. Database Direct Access (3 min)

Open a database shell:

```bash
docker exec -it pdt_postgres psql -U pdt_user -d patient_digital_twin
```

Run live queries:
```sql
-- Patient encounter summary view
SELECT * FROM patient_encounter_summary LIMIT 5;

-- Monthly admissions
SELECT * FROM admission_monthly_stats;

-- Condition frequency
SELECT * FROM condition_frequency;

-- Audit log (imports, patient/encounter mutations, matview refreshes)
SELECT actor, action, entity_type, entity_id, timestamp FROM audit_logs ORDER BY timestamp DESC LIMIT 10;

-- Read-only materialized view & refresh function
SELECT * FROM mv_dashboard_analytics;
SELECT refresh_dashboard_analytics();

-- EXPLAIN ANALYZE (or run: python scripts/query_benchmark.py)
EXPLAIN ANALYZE
SELECT p.name, COUNT(e.encounter_id)
FROM patients p
LEFT JOIN encounters e ON e.patient_id = p.patient_id
GROUP BY p.patient_id, p.name;
```

Or run the automated CLI demos:
```bash
python scripts/demo_materialized_view.py
python scripts/query_benchmark.py
```

---

## 8. Run Tests (2 min)

```bash
cd backend
pytest tests/ -v
```

Show all tests passing. Explain SQLite fixture for test isolation.

---

## Expected Questions & Answers

**Q: Why not store conditions as a string in encounters?**
A: That would violate 1NF. Storing "Hypertension, Diabetes" as a string makes it impossible to query "find all patients with Diabetes" without a LIKE scan. A normalized join table allows indexed lookups.

**Q: How do you prevent duplicate records on re-import?**
A: Each encounter gets a `source_record_id` = SHA-256 hash of key fields. Before inserting, we check if this hash exists. Duplicates are skipped.

**Q: What happens if the LLM is unavailable?**
A: The AI service falls through a provider chain: Ollama → OpenAI → rule-based fallback. The fallback uses pattern matching on the question to generate deterministic answers from the database data.

**Q: Is this HIPAA compliant?**
A: No. This is an academic prototype. Real HIPAA compliance requires encryption at rest and in transit, access controls, audit trails with user identity, data minimization, and formal assessment. The dataset itself is synthetic.

**Q: How is patient identity handled?**
A: We use a conservative composite identity hash (`SHA-256` of normalized `name + known gender + blood_type + approximate birth year`). If gender or blood type or birth year is missing during import, the hash is salted with `source_record_id` so two people are never auto-merged merely by name. This is documented in `docs/DATASET_ANALYSIS.md`.
