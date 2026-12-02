"""Add audit triggers on patients/encounters, rejected_rows_json, and mv_dashboard_analytics.

Revision ID: 0002_audit_triggers_and_matview
Revises: 0001_initial
Create Date: 2026-12-01
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_audit_triggers_and_matview"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Persist rejected row details on import_batches for historical download
    op.add_column(
        "import_batches",
        sa.Column("rejected_rows_json", sa.Text(), nullable=True),
    )

    # 2. PostgreSQL row-level audit trigger for patients & encounters
    #    Fires automatically for direct SQL writes; skips if the service layer
    #    already recorded an application-level AuditLog in the same transaction.
    op.execute("""
        CREATE OR REPLACE FUNCTION fn_audit_patient_encounter_changes()
        RETURNS TRIGGER AS $$
        DECLARE
            v_entity_id TEXT;
            v_entity_type TEXT;
            v_meta JSONB;
        BEGIN
            IF COALESCE(current_setting('app.audit_source', true), '') = 'service' THEN
                RETURN COALESCE(NEW, OLD);
            END IF;

            IF TG_TABLE_NAME = 'patients' THEN
                v_entity_type := 'patient';
                v_entity_id := COALESCE(NEW.patient_id, OLD.patient_id)::TEXT;
                v_meta := jsonb_build_object(
                    'source', 'db_trigger',
                    'table', 'patients',
                    'operation', LOWER(TG_OP)
                );
            ELSE
                v_entity_type := 'encounter';
                v_entity_id := COALESCE(NEW.encounter_id, OLD.encounter_id)::TEXT;
                v_meta := jsonb_build_object(
                    'source', 'db_trigger',
                    'table', 'encounters',
                    'operation', LOWER(TG_OP),
                    'patient_id', COALESCE(NEW.patient_id, OLD.patient_id)
                );
            END IF;

            INSERT INTO audit_logs (actor, action, entity_type, entity_id, timestamp, metadata_json)
            VALUES (
                current_user,
                LOWER(TG_OP),
                v_entity_type,
                v_entity_id,
                NOW(),
                v_meta::TEXT
            );

            RETURN COALESCE(NEW, OLD);
        END;
        $$ LANGUAGE plpgsql;
    """)

    op.execute("""
        DROP TRIGGER IF EXISTS trg_audit_patients ON patients;
        CREATE TRIGGER trg_audit_patients
        AFTER INSERT OR UPDATE OR DELETE ON patients
        FOR EACH ROW
        EXECUTE FUNCTION fn_audit_patient_encounter_changes();
    """)

    op.execute("""
        DROP TRIGGER IF EXISTS trg_audit_encounters ON encounters;
        CREATE TRIGGER trg_audit_encounters
        AFTER INSERT OR UPDATE OR DELETE ON encounters
        FOR EACH ROW
        EXECUTE FUNCTION fn_audit_patient_encounter_changes();
    """)

    # 3. Read-only materialized view for dashboard analytics + refresh function
    op.execute("""
        CREATE MATERIALIZED VIEW IF NOT EXISTS mv_dashboard_analytics AS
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
    """)

    op.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS ux_mv_dashboard_analytics_id
        ON mv_dashboard_analytics (id);
    """)

    op.execute("""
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
    """)


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS refresh_dashboard_analytics();")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_dashboard_analytics;")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_encounters ON encounters;")
    op.execute("DROP TRIGGER IF EXISTS trg_audit_patients ON patients;")
    op.execute("DROP FUNCTION IF EXISTS fn_audit_patient_encounter_changes();")
    op.drop_column("import_batches", "rejected_rows_json")
