#!/usr/bin/env python
"""Query optimization benchmark script using PostgreSQL EXPLAIN ANALYZE.

Runs representative queries BEFORE and AFTER temporarily dropping selected
secondary indexes, restores all indexes cleanly in a finally block, and
documents small-sample optimizer behavior.

Usage:
    python scripts/query_benchmark.py
"""

import os
import re
import sys
import time
from typing import Dict, List, Tuple

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from sqlalchemy import text
from app.db.database import get_db_context

# Selected secondary indexes to drop/recreate (never touches primary keys or UNIQUE constraints)
BENCHMARK_INDEXES: List[Tuple[str, str]] = [
    ("ix_encounters_admission_date", "CREATE INDEX IF NOT EXISTS ix_encounters_admission_date ON encounters (admission_date)"),
    ("ix_encounters_patient_id", "CREATE INDEX IF NOT EXISTS ix_encounters_patient_id ON encounters (patient_id)"),
    ("ix_patients_name", "CREATE INDEX IF NOT EXISTS ix_patients_name ON patients (name)"),
    ("ix_patients_name_trgm", "CREATE INDEX IF NOT EXISTS ix_patients_name_trgm ON patients USING gin (name gin_trgm_ops)"),
]

QUERIES = [
    {
        "name": "Admission Date Range Filter",
        "index": "ix_encounters_admission_date",
        "sql": """
            EXPLAIN ANALYZE
            SELECT encounter_id, patient_id, admission_date, admission_type
            FROM encounters
            WHERE admission_date >= '2024-01-01'
            ORDER BY admission_date DESC
            LIMIT 50
        """,
    },
    {
        "name": "Patient Encounter Lookup",
        "index": "ix_encounters_patient_id",
        "sql": """
            EXPLAIN ANALYZE
            SELECT e.encounter_id, e.admission_date, e.admission_type
            FROM encounters e
            WHERE e.patient_id = (SELECT MIN(patient_id) FROM patients)
        """,
    },
    {
        "name": "Patient Exact/Prefix Name Sort",
        "index": "ix_patients_name",
        "sql": """
            EXPLAIN ANALYZE
            SELECT patient_id, name, age, blood_type
            FROM patients
            WHERE name LIKE 'Alice%'
            ORDER BY name
            LIMIT 20
        """,
    },
    {
        "name": "Patient Trigram Fuzzy Search (ILIKE)",
        "index": "ix_patients_name_trgm",
        "sql": """
            EXPLAIN ANALYZE
            SELECT patient_id, name, gender, blood_type
            FROM patients
            WHERE name ILIKE '%miller%'
            LIMIT 20
        """,
    },
]


def _parse_explain(plan_lines: List[str]) -> Dict[str, str]:
    plan_text = "\n".join(plan_lines)
    exec_match = re.search(r"Execution Time:\s*([\d.]+)\s*ms", plan_text)
    plan_match = re.search(r"Planning Time:\s*([\d.]+)\s*ms", plan_text)
    scan_types = []
    for line in plan_lines:
        clean = line.strip().lstrip("->").strip()
        if any(k in clean for k in ("Index Only Scan", "Index Scan", "Bitmap Index Scan", "Bitmap Heap Scan", "Seq Scan")):
            scan_types.append(clean.split("  (")[0].strip())
    return {
        "exec_ms": exec_match.group(1) if exec_match else "N/A",
        "plan_ms": plan_match.group(1) if plan_match else "N/A",
        "scans": " -> ".join(scan_types[:3]) if scan_types else (plan_lines[0].strip() if plan_lines else "N/A"),
    }


def _run_suite(db) -> List[Dict[str, str]]:
    results = []
    for q in QUERIES:
        t0 = time.perf_counter()
        rows = db.execute(text(q["sql"])).fetchall()
        wall_ms = (time.perf_counter() - t0) * 1000
        parsed = _parse_explain([r[0] for r in rows])
        results.append({
            "name": q["name"],
            "index": q["index"],
            "exec_ms": parsed["exec_ms"],
            "wall_ms": f"{wall_ms:.3f}",
            "scans": parsed["scans"],
        })
    return results


def main() -> None:
    print("=" * 78)
    print("  Patient Digital Twin – PostgreSQL Index Benchmark (EXPLAIN ANALYZE)")
    print("=" * 78)

    with get_db_context() as db:
        if db.get_bind().dialect.name != "postgresql":
            print("Benchmark requires PostgreSQL.")
            return

        pat_count = db.execute(text("SELECT COUNT(*) FROM patients")).scalar() or 0
        enc_count = db.execute(text("SELECT COUNT(*) FROM encounters")).scalar() or 0
        print(f"\nDataset size in DB: patients={pat_count:,}, encounters={enc_count:,}")

        if enc_count < 10000:
            print("\n[NOTE – Small-Sample Optimizer Limitation]")
            print(f"  Table currently has {enc_count:,} rows (under 10,000 rows / only a few heap pages).")
            print("  PostgreSQL's cost-based query planner often prefers a Sequential Scan over an Index Scan")
            print("  on small tables because reading a few sequential pages is cheaper than random")
            print("  index-tree I/O + heap fetch. Import data/healthcare_dataset.csv (55.5k rows)")
            print("  to observe stronger Index Scan vs Seq Scan differences.\n")

        # Ensure pg_trgm extension exists and indexes are freshly analyzed
        db.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        for _, create_sql in BENCHMARK_INDEXES:
            db.execute(text(create_sql))
        db.commit()

        db.execute(text("ANALYZE patients; ANALYZE encounters;"))
        print("[Phase 1] Running queries WITH indexes...")
        with_idx = _run_suite(db)

        try:
            print("[Phase 2] Dropping selected indexes temporarily...")
            for idx_name, _ in BENCHMARK_INDEXES:
                db.execute(text(f"DROP INDEX IF EXISTS {idx_name}"))
            db.commit()
            db.execute(text("ANALYZE patients; ANALYZE encounters;"))

            print("[Phase 3] Running queries WITHOUT indexes...")
            without_idx = _run_suite(db)
        finally:
            print("[Phase 4] Restoring all indexes...")
            for _, create_sql in BENCHMARK_INDEXES:
                db.execute(text(create_sql))
            db.commit()
            db.execute(text("ANALYZE patients; ANALYZE encounters;"))

        print("\n" + "-" * 78)
        print(f"{'Query':<35} | {'WITH Index (ms)':<16} | {'WITHOUT Index (ms)':<18}")
        print("-" * 78)
        for w, wo in zip(with_idx, without_idx):
            print(f"{w['name']:<35} | {w['exec_ms']:<16} | {wo['exec_ms']:<18}")
            print(f"   WITH plan:    {w['scans']}")
            print(f"   WITHOUT plan: {wo['scans']}")
        print("-" * 78)


if __name__ == "__main__":
    main()
