import React, { useState } from 'react';
import { Database, Key, Search, RefreshCw, Shield, GitBranch, Layers } from 'lucide-react';

const concepts = [
  {
    icon: Layers,
    title: 'Normalization (1NF → 3NF)',
    color: 'text-blue-600',
    bg: 'bg-blue-50',
    description: 'The schema is normalized to Third Normal Form (3NF).',
    details: [
      '1NF: Every column holds atomic values. No repeating groups (conditions/medications are separate tables, not comma-separated strings).',
      '2NF: Every non-key column depends on the entire primary key. Eliminated partial dependencies (e.g., hospital_name is in hospitals, not repeated in encounters).',
      '3NF: No transitive dependencies. doctor_name is in doctors, not in encounters. condition_name is in conditions, not duplicated per encounter.',
      'Result: A change to "Sunrise General Hospital" name requires ONE update in hospitals, not thousands in encounters.',
    ],
    sql: `-- Before normalization (bad): encounter has hospital_name, doctor_name, condition_name
-- After normalization:
SELECT e.encounter_id, h.hospital_name, d.doctor_name, c.condition_name
FROM encounters e
JOIN hospitals h ON h.hospital_id = e.hospital_id
JOIN doctors d   ON d.doctor_id   = e.doctor_id
JOIN encounter_conditions ec ON ec.encounter_id = e.encounter_id
JOIN conditions c ON c.condition_id = ec.condition_id;`,
  },
  {
    icon: Key,
    title: 'Indexing Strategy',
    color: 'text-teal-600',
    bg: 'bg-teal-50',
    description: 'Indexes are created where they reduce full table scans on frequently filtered columns.',
    details: [
      'ix_patients_name — B-tree index on patient name for substring search',
      'ix_encounters_patient_id — Foreign key lookup (patient → encounters)',
      'ix_encounters_admission_date — Range queries by date (e.g., last 30 days)',
      'ix_encounters_hospital_id — Hospital encounter aggregations',
      'ix_observations_patient_id / recorded_at — Observation time-series queries',
      'ix_audit_logs_entity and ix_audit_logs_timestamp — Audit trail lookups',
      'GIN trigram index (ix_patients_name_trgm) — Fuzzy name search (pg_trgm)',
    ],
    sql: `-- Admission date range using ix_encounters_admission_date:
EXPLAIN ANALYZE
SELECT * FROM encounters
WHERE admission_date >= '2023-01-01'
ORDER BY admission_date DESC;
-- Result: Index Scan using ix_encounters_admission_date`,
  },
  {
    icon: Search,
    title: 'Complex SQL Queries',
    color: 'text-purple-600',
    bg: 'bg-purple-50',
    description: 'The application uses joins, aggregations, CTEs, and window functions.',
    details: [
      'Patient encounter summary (COUNT, SUM, MIN, MAX with GROUP BY)',
      'Monthly admissions with DATE_TRUNC and conditional aggregation',
      'Condition frequency with two-level join (encounter_conditions → conditions)',
      'Data completeness scoring per patient',
      'Most recent admission per patient using subquery',
    ],
    sql: `-- Patient encounter summary (used for patient_encounter_summary VIEW):
SELECT
  p.patient_id, p.name, p.age, p.gender, p.blood_type,
  COUNT(DISTINCT e.encounter_id)  AS total_encounters,
  MIN(e.admission_date)           AS first_admission,
  MAX(e.admission_date)           AS last_admission,
  SUM(e.billing_amount)           AS total_billing,
  COUNT(DISTINCT ec.condition_id) AS distinct_conditions
FROM patients p
LEFT JOIN encounters e ON e.patient_id = p.patient_id
LEFT JOIN encounter_conditions ec ON ec.encounter_id = e.encounter_id
GROUP BY p.patient_id, p.name, p.age, p.gender, p.blood_type;`,
  },
  {
    icon: RefreshCw,
    title: 'Transactions',
    color: 'text-green-600',
    bg: 'bg-green-50',
    description: 'The import pipeline is fully transactional using SQLAlchemy sessions.',
    details: [
      'A single import creates/updates patients, hospitals, doctors, conditions, medications, encounters, observations, and an audit log entry — all in one transaction.',
      'If any step fails (e.g., constraint violation), the entire import is rolled back. No partial data is written.',
      'The import batch record is created at the start of the transaction (FLUSH to get batch_id) and updated at the end.',
      'Each row is processed individually; per-row failures increment rejected_rows without rolling back the whole batch.',
    ],
    sql: `-- Pseudocode of transactional import:
BEGIN;
  INSERT INTO import_batches (filename, status) VALUES (?, 'running') RETURNING batch_id;
  -- For each valid CSV row:
  INSERT INTO patients ON CONFLICT (identity_hash) DO NOTHING;
  INSERT INTO hospitals ON CONFLICT (hospital_name) DO NOTHING;
  INSERT INTO encounters (source_record_id, ...) ...;
  INSERT INTO encounter_conditions ...;
  INSERT INTO audit_logs (...) VALUES (...);
  UPDATE import_batches SET status='completed' WHERE batch_id=?;
COMMIT;  -- or ROLLBACK on error`,
  },
  {
    icon: Database,
    title: 'Database Views',
    color: 'text-indigo-600',
    bg: 'bg-indigo-50',
    description: 'Three reusable database views encapsulate common aggregation logic.',
    details: [
      'patient_encounter_summary — per-patient aggregation of encounter counts, billing, conditions, medications',
      'admission_monthly_stats — monthly admission counts and emergency breakdown',
      'condition_frequency — ranked list of conditions by encounter count',
      'Views are created in migration 0001_initial.py and usable from any SQL client.',
    ],
    sql: `-- Use the view directly:
SELECT * FROM patient_encounter_summary
WHERE total_encounters > 1
ORDER BY last_admission DESC;

-- Monthly emergency rate:
SELECT month,
       emergency_count::float / admissions AS emergency_rate
FROM admission_monthly_stats
ORDER BY month;`,
  },
  {
    icon: Shield,
    title: 'Audit Logging',
    color: 'text-red-600',
    bg: 'bg-red-50',
    description: 'Every import operation is recorded in audit_logs with actor, action, entity, and metadata.',
    details: [
      'Recorded events: import_batch created/completed, patient created/updated',
      'actor defaults to "system" (user auth not implemented in this prototype)',
      'entity_type and entity_id allow filtering by table and row',
      'metadata_json stores import statistics (no sensitive patient data)',
      'Indexes on (entity_type, entity_id) and timestamp enable fast lookups',
    ],
    sql: `-- View recent import audit entries:
SELECT audit_id, actor, action, entity_type, entity_id,
       timestamp, metadata_json
FROM audit_logs
WHERE entity_type = 'import_batch'
ORDER BY timestamp DESC
LIMIT 10;`,
  },
  {
    icon: GitBranch,
    title: 'Data Integrity Constraints',
    color: 'text-orange-600',
    bg: 'bg-orange-50',
    description: 'Multiple constraint layers protect data quality at the database level.',
    details: [
      'PRIMARY KEY on every table for uniqueness and fast lookup',
      'FOREIGN KEY with ondelete="CASCADE" (encounters) or "SET NULL" (doctors, hospitals)',
      'UNIQUE constraints: patients.identity_hash, hospitals.hospital_name, doctors.doctor_name, conditions.condition_name, encounters.source_record_id',
      'CHECK constraints: age 0–150, gender ∈ {Male,Female,Other,Unknown}, billing ≥ 0, admission_type ∈ known values, discharge ≥ admission',
      'NOT NULL on all required fields',
      'Parameterized queries via SQLAlchemy ORM — no raw string SQL interpolation',
    ],
    sql: `-- Constraint examples from migration:
ALTER TABLE patients ADD CONSTRAINT ck_patients_age
  CHECK (age >= 0 AND age <= 150);

ALTER TABLE encounters ADD CONSTRAINT ck_encounters_dates
  CHECK (discharge_date IS NULL OR discharge_date >= admission_date);

ALTER TABLE encounters ADD UNIQUE (source_record_id); -- prevents duplicate imports`,
  },
];

export default function DatabaseConceptsPage() {
  const [openIdx, setOpenIdx] = useState<number | null>(0);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-800">ADBMS Concepts</h1>
        <p className="text-slate-500 mt-1">
          Advanced Database Management Systems concepts demonstrated in this project
        </p>
      </div>

      <div className="bg-teal-50 border border-teal-200 rounded-lg px-4 py-3">
        <p className="text-sm text-teal-800">
          All concepts below are implemented in the actual running system.
          Use these explanations during your faculty viva to demonstrate each feature.
        </p>
      </div>

      <div className="space-y-3">
        {concepts.map((c, i) => {
          const Icon = c.icon;
          const isOpen = openIdx === i;
          return (
            <div key={c.title} className="card p-0 overflow-hidden">
              <button
                className="w-full flex items-center gap-4 px-6 py-4 text-left hover:bg-slate-50 transition-colors"
                onClick={() => setOpenIdx(isOpen ? null : i)}
              >
                <div className={`p-2 rounded-lg ${c.bg}`}>
                  <Icon size={18} className={c.color} />
                </div>
                <div className="flex-1">
                  <p className="font-semibold text-slate-800">{c.title}</p>
                  <p className="text-xs text-slate-500">{c.description}</p>
                </div>
                <span className="text-slate-400 text-lg">{isOpen ? '−' : '+'}</span>
              </button>

              {isOpen && (
                <div className="px-6 pb-6 space-y-4 border-t border-slate-100">
                  <ul className="space-y-1.5 mt-4">
                    {c.details.map((d, di) => (
                      <li key={di} className="flex items-start gap-2 text-sm text-slate-700">
                        <span className="text-teal-500 mt-0.5">•</span>
                        {d}
                      </li>
                    ))}
                  </ul>
                  <div>
                    <p className="text-xs font-medium text-slate-500 mb-1.5">SQL Example:</p>
                    <pre className="bg-slate-900 text-slate-200 rounded-lg p-4 text-xs overflow-x-auto font-mono leading-relaxed">
                      {c.sql}
                    </pre>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* ER Diagram reference */}
      <div className="card">
        <h2 className="text-lg font-semibold mb-3 flex items-center gap-2">
          <Database size={18} className="text-teal-600" />
          Schema Summary
        </h2>
        <p className="text-sm text-slate-600 mb-3">
          The full ER diagram and schema documentation is in <code className="bg-slate-100 px-1 rounded">docs/DATABASE_DESIGN.md</code>
        </p>
        <pre className="bg-slate-900 text-slate-200 rounded-lg p-4 text-xs font-mono overflow-x-auto">
{`patients ─────┬──── encounters ────┬── encounter_conditions ── conditions
              │          │          └── encounter_medications ── medications
              │          ├── hospitals
              │          ├── doctors
              │          └── import_batches
              └──── observations

audit_logs  (records every import and significant write)`}
        </pre>
      </div>
    </div>
  );
}
