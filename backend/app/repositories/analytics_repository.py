"""Analytics and dashboard repository."""
from typing import List, Optional
from datetime import datetime

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from app.models.models import (
    Patient, Encounter, Hospital, Doctor,
    Condition, EncounterCondition, ImportBatch, AuditLog,
)
from app.schemas.schemas import (
    DashboardStats, AdmissionMonthly, ConditionFrequency,
    QueryPerformance, MaterializedDashboardStats,
)
from app.services.audit_service import record_audit_log


class AnalyticsRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_dashboard_stats(self) -> DashboardStats:
        total_patients = self.db.query(func.count(Patient.patient_id)).scalar() or 0
        total_encounters = self.db.query(func.count(Encounter.encounter_id)).scalar() or 0
        total_conditions = self.db.query(func.count(Condition.condition_id)).scalar() or 0
        total_hospitals = self.db.query(func.count(Hospital.hospital_id)).scalar() or 0
        total_doctors = self.db.query(func.count(Doctor.doctor_id)).scalar() or 0

        last_batch = (
            self.db.query(ImportBatch)
            .order_by(ImportBatch.import_started_at.desc())
            .first()
        )

        recent = (
            self.db.query(Encounter, Patient)
            .join(Patient, Encounter.patient_id == Patient.patient_id)
            .order_by(Encounter.admission_date.desc())
            .limit(5)
            .all()
        )
        recent_list = [
            {
                "encounter_id": enc.encounter_id,
                "patient_id": pat.patient_id,
                "patient_name": pat.name,
                "admission_date": str(enc.admission_date) if enc.admission_date else None,
                "admission_type": enc.admission_type,
            }
            for enc, pat in recent
        ]

        type_rows = (
            self.db.query(Encounter.admission_type, func.count(Encounter.encounter_id))
            .group_by(Encounter.admission_type)
            .all()
        )
        admission_type_counts = {adm_type: count for adm_type, count in type_rows}

        return DashboardStats(
            total_patients=total_patients,
            total_encounters=total_encounters,
            total_conditions=total_conditions,
            total_hospitals=total_hospitals,
            total_doctors=total_doctors,
            last_import_at=last_batch.import_started_at if last_batch else None,
            last_import_status=last_batch.status if last_batch else None,
            recent_admissions=recent_list,
            admission_type_counts=admission_type_counts,
        )

    def get_materialized_dashboard_stats(self) -> MaterializedDashboardStats:
        """Read cached analytics from the read-only PostgreSQL materialized view
        `mv_dashboard_analytics` (falls back gracefully on SQLite tests).
        """
        bind = self.db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            row = self.db.execute(text("""
                SELECT total_patients, total_encounters, total_conditions,
                       total_hospitals, total_doctors,
                       emergency_encounters, urgent_encounters,
                       elective_encounters, unknown_encounters,
                       avg_billing_amount, total_billing_amount, refreshed_at
                FROM mv_dashboard_analytics
                LIMIT 1
            """)).fetchone()
            if row:
                return MaterializedDashboardStats(
                    source_view="mv_dashboard_analytics",
                    total_patients=row[0],
                    total_encounters=row[1],
                    total_conditions=row[2],
                    total_hospitals=row[3],
                    total_doctors=row[4],
                    emergency_encounters=row[5],
                    urgent_encounters=row[6],
                    elective_encounters=row[7],
                    unknown_encounters=row[8],
                    avg_billing_amount=float(row[9]) if row[9] is not None else None,
                    total_billing_amount=float(row[10]) if row[10] is not None else None,
                    refreshed_at=row[11],
                )

        # Fallback for SQLite unit tests (does not have Postgres materialized views)
        live = self.get_dashboard_stats()
        counts = live.admission_type_counts
        avg_b = self.db.query(func.avg(Encounter.billing_amount)).scalar()
        sum_b = self.db.query(func.sum(Encounter.billing_amount)).scalar()
        return MaterializedDashboardStats(
            source_view="mv_dashboard_analytics (sqlite_live_fallback)",
            total_patients=live.total_patients,
            total_encounters=live.total_encounters,
            total_conditions=live.total_conditions,
            total_hospitals=live.total_hospitals,
            total_doctors=live.total_doctors,
            emergency_encounters=counts.get("Emergency", 0),
            urgent_encounters=counts.get("Urgent", 0),
            elective_encounters=counts.get("Elective", 0),
            unknown_encounters=counts.get("Unknown", 0),
            avg_billing_amount=round(float(avg_b), 2) if avg_b is not None else None,
            total_billing_amount=round(float(sum_b), 2) if sum_b is not None else None,
            refreshed_at=datetime.utcnow(),
        )

    def refresh_materialized_dashboard(self, actor: str = "system") -> MaterializedDashboardStats:
        """Refresh mv_dashboard_analytics via PostgreSQL function refresh_dashboard_analytics()."""
        bind = self.db.get_bind()
        if bind is not None and bind.dialect.name == "postgresql":
            self.db.execute(text("SELECT refresh_dashboard_analytics()"))
        record_audit_log(
            self.db,
            actor=actor,
            action="refresh",
            entity_type="materialized_view",
            entity_id="mv_dashboard_analytics",
            metadata={"view": "mv_dashboard_analytics"},
        )
        self.db.commit()
        return self.get_materialized_dashboard_stats()

    def get_monthly_admissions(self) -> List[AdmissionMonthly]:
        rows = self.db.execute(text("""
            SELECT
                TO_CHAR(DATE_TRUNC('month', admission_date), 'YYYY-MM') AS month,
                COUNT(*) AS admissions,
                ROUND(AVG(billing_amount)::numeric, 2) AS avg_billing,
                COUNT(CASE WHEN admission_type = 'Emergency' THEN 1 END) AS emergency_count
            FROM encounters
            WHERE admission_date IS NOT NULL
            GROUP BY DATE_TRUNC('month', admission_date)
            ORDER BY DATE_TRUNC('month', admission_date)
        """)).fetchall()

        return [
            AdmissionMonthly(
                month=r[0],
                admissions=r[1],
                avg_billing=float(r[2]) if r[2] else None,
                emergency_count=r[3],
            )
            for r in rows
        ]

    def get_condition_frequency(self) -> List[ConditionFrequency]:
        rows = self.db.execute(text("""
            SELECT c.condition_name,
                   COUNT(ec.encounter_id) AS encounter_count,
                   COUNT(DISTINCT e.patient_id) AS patient_count
            FROM conditions c
            JOIN encounter_conditions ec ON ec.condition_id = c.condition_id
            JOIN encounters e ON e.encounter_id = ec.encounter_id
            GROUP BY c.condition_name
            ORDER BY encounter_count DESC
        """)).fetchall()

        return [
            ConditionFrequency(
                condition_name=r[0],
                encounter_count=r[1],
                patient_count=r[2],
            )
            for r in rows
        ]

    def get_query_performance(self) -> List[QueryPerformance]:
        """Run EXPLAIN ANALYZE on representative queries and return results."""
        results = []

        queries = [
            {
                "name": "Patient list with encounter counts",
                "description": "Paginated patient list joined with encounter counts",
                "sql": """
                    EXPLAIN ANALYZE
                    SELECT p.patient_id, p.name, COUNT(e.encounter_id) AS enc_count
                    FROM patients p
                    LEFT JOIN encounters e ON e.patient_id = p.patient_id
                    GROUP BY p.patient_id, p.name
                    ORDER BY p.name
                    LIMIT 20
                """,
            },
            {
                "name": "Admission date range filter",
                "description": "Filter encounters by admission date (uses ix_encounters_admission_date)",
                "sql": """
                    EXPLAIN ANALYZE
                    SELECT * FROM encounters
                    WHERE admission_date >= '2023-01-01'
                    ORDER BY admission_date DESC
                    LIMIT 50
                """,
            },
            {
                "name": "Condition frequency aggregation",
                "description": "Aggregate condition counts using join tables",
                "sql": """
                    EXPLAIN ANALYZE
                    SELECT c.condition_name, COUNT(ec.encounter_id)
                    FROM conditions c
                    JOIN encounter_conditions ec ON ec.condition_id = c.condition_id
                    GROUP BY c.condition_name
                    ORDER BY COUNT(ec.encounter_id) DESC
                """,
            },
        ]

        for q in queries:
            try:
                import time
                start = time.time()
                rows = self.db.execute(text(q["sql"])).fetchall()
                elapsed = (time.time() - start) * 1000

                plan_lines = [r[0] for r in rows]
                plan_text = "\n".join(plan_lines[:5])  # first 5 lines for summary

                # Extract actual time from EXPLAIN ANALYZE output
                exec_time = elapsed
                for line in plan_lines:
                    if "Execution Time:" in line:
                        try:
                            exec_time = float(line.split(":")[1].strip().replace(" ms", ""))
                        except Exception:
                            pass

                has_index = any(
                    "Index" in line for line in plan_lines
                )

                results.append(QueryPerformance(
                    query_name=q["name"],
                    description=q["description"],
                    execution_time_ms=round(exec_time, 3),
                    rows_returned=len(plan_lines),
                    plan_summary=plan_text,
                    has_index=has_index,
                ))
            except Exception as exc:
                results.append(QueryPerformance(
                    query_name=q["name"],
                    description=q["description"],
                    execution_time_ms=0,
                    rows_returned=0,
                    plan_summary=f"Error: {exc}",
                    has_index=False,
                ))

        return results

    def get_import_history(self) -> List[ImportBatch]:
        return (
            self.db.query(ImportBatch)
            .order_by(ImportBatch.import_started_at.desc())
            .limit(20)
            .all()
        )

    def get_audit_logs(self, entity_type: Optional[str] = None, limit: int = 50) -> List[AuditLog]:
        q = self.db.query(AuditLog)
        if entity_type:
            q = q.filter(AuditLog.entity_type == entity_type)
        return q.order_by(AuditLog.timestamp.desc()).limit(limit).all()
