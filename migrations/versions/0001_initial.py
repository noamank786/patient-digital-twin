"""Initial migration – create all Patient Digital Twin tables.

Revision ID: 0001_initial
Revises: (none)
Create Date: 2024-01-01
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ── patients ─────────────────────────────────────────────
    op.create_table(
        "patients",
        sa.Column("patient_id", sa.Integer(), primary_key=True),
        sa.Column("identity_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("age", sa.Integer(), nullable=True),
        sa.Column("gender", sa.String(20), nullable=True),
        sa.Column("blood_type", sa.String(10), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("age >= 0 AND age <= 150", name="ck_patients_age"),
        sa.CheckConstraint(
            "gender IN ('Male', 'Female', 'Other', 'Unknown')",
            name="ck_patients_gender",
        ),
        sa.UniqueConstraint("identity_hash", name="uq_patients_identity_hash"),
    )
    op.create_index("ix_patients_name", "patients", ["name"])

    # ── hospitals ─────────────────────────────────────────────
    op.create_table(
        "hospitals",
        sa.Column("hospital_id", sa.Integer(), primary_key=True),
        sa.Column("hospital_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("hospital_name", name="uq_hospitals_name"),
    )

    # ── doctors ───────────────────────────────────────────────
    op.create_table(
        "doctors",
        sa.Column("doctor_id", sa.Integer(), primary_key=True),
        sa.Column("doctor_name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("doctor_name", name="uq_doctors_name"),
    )

    # ── conditions ────────────────────────────────────────────
    op.create_table(
        "conditions",
        sa.Column("condition_id", sa.Integer(), primary_key=True),
        sa.Column("condition_name", sa.String(255), nullable=False),
        sa.UniqueConstraint("condition_name", name="uq_conditions_name"),
    )

    # ── medications ───────────────────────────────────────────
    op.create_table(
        "medications",
        sa.Column("medication_id", sa.Integer(), primary_key=True),
        sa.Column("medication_name", sa.String(255), nullable=False),
        sa.UniqueConstraint("medication_name", name="uq_medications_name"),
    )

    # ── import_batches ────────────────────────────────────────
    op.create_table(
        "import_batches",
        sa.Column("batch_id", sa.Integer(), primary_key=True),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("import_started_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("import_completed_at", sa.DateTime(), nullable=True),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_imported", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(20), nullable=False, server_default="started"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_sample", sa.Boolean(), nullable=False, server_default="false"),
    )

    # ── encounters ────────────────────────────────────────────
    op.create_table(
        "encounters",
        sa.Column("encounter_id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False),
        sa.Column("hospital_id", sa.Integer(), sa.ForeignKey("hospitals.hospital_id", ondelete="SET NULL"), nullable=True),
        sa.Column("doctor_id", sa.Integer(), sa.ForeignKey("doctors.doctor_id", ondelete="SET NULL"), nullable=True),
        sa.Column("import_batch_id", sa.Integer(), sa.ForeignKey("import_batches.batch_id", ondelete="SET NULL"), nullable=True),
        sa.Column("admission_date", sa.Date(), nullable=True),
        sa.Column("discharge_date", sa.Date(), nullable=True),
        sa.Column("admission_type", sa.String(20), nullable=False, server_default="Unknown"),
        sa.Column("room_number", sa.String(20), nullable=True),
        sa.Column("insurance_provider", sa.String(255), nullable=True),
        sa.Column("billing_amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("test_results", sa.String(50), nullable=True),
        sa.Column("source_record_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "discharge_date IS NULL OR discharge_date >= admission_date",
            name="ck_encounters_dates",
        ),
        sa.CheckConstraint("billing_amount IS NULL OR billing_amount >= 0", name="ck_encounters_billing"),
        sa.CheckConstraint(
            "admission_type IN ('Elective', 'Emergency', 'Urgent', 'Unknown')",
            name="ck_encounters_admission_type",
        ),
        sa.UniqueConstraint("source_record_id", name="uq_encounters_source_record"),
    )
    op.create_index("ix_encounters_patient_id", "encounters", ["patient_id"])
    op.create_index("ix_encounters_admission_date", "encounters", ["admission_date"])
    op.create_index("ix_encounters_hospital_id", "encounters", ["hospital_id"])

    # ── encounter_conditions ──────────────────────────────────
    op.create_table(
        "encounter_conditions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("encounter_id", sa.Integer(), sa.ForeignKey("encounters.encounter_id", ondelete="CASCADE"), nullable=False),
        sa.Column("condition_id", sa.Integer(), sa.ForeignKey("conditions.condition_id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("encounter_id", "condition_id", name="uq_enc_condition"),
    )

    # ── encounter_medications ─────────────────────────────────
    op.create_table(
        "encounter_medications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("encounter_id", sa.Integer(), sa.ForeignKey("encounters.encounter_id", ondelete="CASCADE"), nullable=False),
        sa.Column("medication_id", sa.Integer(), sa.ForeignKey("medications.medication_id", ondelete="CASCADE"), nullable=False),
        sa.UniqueConstraint("encounter_id", "medication_id", name="uq_enc_medication"),
    )

    # ── observations ──────────────────────────────────────────
    op.create_table(
        "observations",
        sa.Column("observation_id", sa.Integer(), primary_key=True),
        sa.Column("patient_id", sa.Integer(), sa.ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False),
        sa.Column("encounter_id", sa.Integer(), sa.ForeignKey("encounters.encounter_id", ondelete="SET NULL"), nullable=True),
        sa.Column("observation_type", sa.String(100), nullable=False),
        sa.Column("value", sa.String(255), nullable=False),
        sa.Column("unit", sa.String(50), nullable=True),
        sa.Column("recorded_at", sa.DateTime(), nullable=False),
        sa.Column("source", sa.String(20), nullable=False, server_default="imported"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "source IN ('imported', 'manual', 'synthetic')",
            name="ck_observations_source",
        ),
    )
    op.create_index("ix_observations_patient_id", "observations", ["patient_id"])
    op.create_index("ix_observations_recorded_at", "observations", ["recorded_at"])

    # ── audit_logs ────────────────────────────────────────────
    op.create_table(
        "audit_logs",
        sa.Column("audit_id", sa.Integer(), primary_key=True),
        sa.Column("actor", sa.String(100), nullable=False, server_default="system"),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", sa.String(100), nullable=True),
        sa.Column("timestamp", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("metadata_json", sa.Text(), nullable=True),
    )
    op.create_index("ix_audit_logs_entity", "audit_logs", ["entity_type", "entity_id"])
    op.create_index("ix_audit_logs_timestamp", "audit_logs", ["timestamp"])

    # ── database views ────────────────────────────────────────
    op.execute("""
        CREATE OR REPLACE VIEW patient_encounter_summary AS
        SELECT
            p.patient_id,
            p.name,
            p.age,
            p.gender,
            p.blood_type,
            COUNT(DISTINCT e.encounter_id)       AS total_encounters,
            MIN(e.admission_date)                 AS first_admission,
            MAX(e.admission_date)                 AS last_admission,
            SUM(e.billing_amount)                 AS total_billing,
            COUNT(DISTINCT ec.condition_id)       AS distinct_conditions,
            COUNT(DISTINCT em.medication_id)      AS distinct_medications
        FROM patients p
        LEFT JOIN encounters e     ON e.patient_id = p.patient_id
        LEFT JOIN encounter_conditions ec ON ec.encounter_id = e.encounter_id
        LEFT JOIN encounter_medications em ON em.encounter_id = e.encounter_id
        GROUP BY p.patient_id, p.name, p.age, p.gender, p.blood_type;
    """)

    op.execute("""
        CREATE OR REPLACE VIEW admission_monthly_stats AS
        SELECT
            DATE_TRUNC('month', admission_date) AS month,
            COUNT(*)                             AS admissions,
            AVG(billing_amount)                  AS avg_billing,
            COUNT(CASE WHEN admission_type = 'Emergency' THEN 1 END) AS emergency_count
        FROM encounters
        WHERE admission_date IS NOT NULL
        GROUP BY DATE_TRUNC('month', admission_date)
        ORDER BY month;
    """)

    op.execute("""
        CREATE OR REPLACE VIEW condition_frequency AS
        SELECT
            c.condition_name,
            COUNT(ec.encounter_id) AS encounter_count,
            COUNT(DISTINCT e.patient_id) AS patient_count
        FROM conditions c
        JOIN encounter_conditions ec ON ec.condition_id = c.condition_id
        JOIN encounters e ON e.encounter_id = ec.encounter_id
        GROUP BY c.condition_name
        ORDER BY encounter_count DESC;
    """)


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS condition_frequency;")
    op.execute("DROP VIEW IF EXISTS admission_monthly_stats;")
    op.execute("DROP VIEW IF EXISTS patient_encounter_summary;")
    op.drop_table("audit_logs")
    op.drop_table("observations")
    op.drop_table("encounter_medications")
    op.drop_table("encounter_conditions")
    op.drop_table("encounters")
    op.drop_table("import_batches")
    op.drop_table("medications")
    op.drop_table("conditions")
    op.drop_table("doctors")
    op.drop_table("hospitals")
    op.drop_table("patients")
