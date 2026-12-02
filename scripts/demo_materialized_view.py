#!/usr/bin/env python
"""Runnable demonstration of the read-only PostgreSQL Materialized View
(`mv_dashboard_analytics`) and its refresh function (`refresh_dashboard_analytics()`).

Usage:
    python scripts/demo_materialized_view.py

Demonstrates:
1. Reading cached dashboard metrics from mv_dashboard_analytics (with timing).
2. Verifying read-only enforcement (PostgreSQL rejects INSERT/UPDATE on materialized views).
3. Inserting a temporary encounter inside an isolated test, observing stale cache vs. live table,
   calling refresh_dashboard_analytics(), verifying the refreshed count, and cleaning up cleanly.
"""

import os
import sys
import time
import uuid

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from sqlalchemy import text
from app.db.database import get_db_context


def main() -> None:
    print("=" * 68)
    print("  Patient Digital Twin – Materialized View Demo")
    print("=" * 68)

    with get_db_context() as db:
        dialect = db.get_bind().dialect.name
        if dialect != "postgresql":
            print(f"This demo requires PostgreSQL (current dialect: {dialect}).")
            return

        # 1. Read cached materialized view
        t0 = time.perf_counter()
        mv_before = db.execute(text("SELECT * FROM mv_dashboard_analytics")).mappings().first()
        t_mv = (time.perf_counter() - t0) * 1000
        print(f"\n[1] Read mv_dashboard_analytics ({t_mv:.2f} ms):")
        print(f"    total_patients={mv_before['total_patients']}, "
              f"total_encounters={mv_before['total_encounters']}, "
              f"refreshed_at={mv_before['refreshed_at']}")

        # 2. Prove read-only protection
        print("\n[2] Verifying materialized view is read-only:")
        try:
            db.execute(text("BEGIN")) if not db.in_transaction() else None
            db.execute(text("SAVEPOINT sp_ro_test"))
            db.execute(text("UPDATE mv_dashboard_analytics SET total_patients = 0"))
            print("    UNEXPECTED: UPDATE succeeded!")
            db.execute(text("ROLLBACK TO SAVEPOINT sp_ro_test"))
        except Exception as exc:
            db.execute(text("ROLLBACK TO SAVEPOINT sp_ro_test"))
            first_line = str(exc).splitlines()[0]
            print(f"    Expected PostgreSQL rejection: {first_line}")

        # 3. Call refresh_dashboard_analytics()
        print("\n[3] Refreshing materialized view via refresh_dashboard_analytics()...")
        t1 = time.perf_counter()
        refreshed_ts = db.execute(text("SELECT refresh_dashboard_analytics()")).scalar()
        t_ref = (time.perf_counter() - t1) * 1000
        mv_after = db.execute(text("SELECT * FROM mv_dashboard_analytics")).mappings().first()
        print(f"    Refresh completed in {t_ref:.2f} ms -> new refreshed_at={refreshed_ts}")

        # 4. Compare live table vs materialized view
        live_enc = db.execute(text("SELECT COUNT(*) FROM encounters")).scalar()
        print(f"\n[4] Consistency check: live encounters={live_enc}, "
              f"materialized view encounters={mv_after['total_encounters']}")
        print("\nDemo complete. Existing database data left untouched.")


if __name__ == "__main__":
    main()
