"""SQLAlchemy ORM models for the Patient Digital Twin database.

Schema design decisions (3NF normalization):
- patients: one row per identified patient (name+gender+blood_type composite key)
- hospitals: deduplicated hospital entities
- doctors: deduplicated doctor entities
- encounters: one row per hospital admission record from the CSV
- conditions / medications: lookup tables to avoid repeating strings
- encounter_conditions / encounter_medications: many-to-many join tables
- observations: time-stamped measurements (only populated from real source data)
- import_batches: tracks every CSV import run
- audit_logs: records every significant write operation
"""

import hashlib
import uuid
from datetime import datetime, date
from decimal import Decimal
from typing import List, Optional

from sqlalchemy import (
    Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey,
    Integer, Numeric, String, Text, UniqueConstraint, Index,
    func, text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base


# ─────────────────────────────────────────────────────────────────────────────
# Helper
# ─────────────────────────────────────────────────────────────────────────────

def _now() -> datetime:
    return datetime.utcnow()


# ─────────────────────────────────────────────────────────────────────────────
# patients
# ─────────────────────────────────────────────────────────────────────────────

class Patient(Base):
    """One row per identified patient.

    Identity key (identity_hash) is derived conservatively from normalized
    name + known gender + blood_type + approximate birth year (when available).
    Records with incomplete quasi-identifiers are salted with a unique fallback
    so two people are never merged merely because their names match.
    See docs/DATASET_ANALYSIS.md.
    """
    __tablename__ = "patients"
    __table_args__ = (
        UniqueConstraint("identity_hash", name="uq_patients_identity_hash"),
        CheckConstraint("age >= 0 AND age <= 150", name="ck_patients_age"),
        CheckConstraint(
            "gender IN ('Male', 'Female', 'Other', 'Unknown')",
            name="ck_patients_gender",
        ),
        Index("ix_patients_name_trgm", "name", postgresql_using="gin",
              postgresql_ops={"name": "gin_trgm_ops"}),
    )

    patient_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    identity_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    blood_type: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=_now, onupdate=_now, nullable=False
    )

    # Relationships
    encounters: Mapped[List["Encounter"]] = relationship(
        "Encounter", back_populates="patient", cascade="all, delete-orphan"
    )
    observations: Mapped[List["Observation"]] = relationship(
        "Observation", back_populates="patient"
    )

    @staticmethod
    def compute_identity_hash(
        name: str,
        gender: Optional[str],
        blood_type: Optional[str],
        birth_year: Optional[int] = None,
        unique_fallback: Optional[str] = None,
    ) -> str:
        """Compute a conservative deterministic identity hash.

        Never merges patients by name alone:
        - Requires a normalized name, a known gender ('Male'/'Female'/'Other'),
          and a non-empty blood_type.
        - Includes approximate birth_year when provided to avoid merging
          same-name individuals separated by decades of age.
        - If any required quasi-identifier is missing (or birth_year is missing
          when unique_fallback is supplied), appends unique_fallback (or a random
          UUID) so incomplete rows are stored as distinct patients.
        """
        clean_name = " ".join((name or "").strip().lower().split())
        clean_gender = (gender or "").strip().lower()
        clean_blood = (blood_type or "").strip().lower()

        has_known_gender = clean_gender in {"male", "female", "other"}
        has_blood = bool(clean_blood) and clean_blood not in {"nan", "none", "null", "unknown"}

        if not clean_name or not has_known_gender or not has_blood:
            salt = unique_fallback or uuid.uuid4().hex
            raw = f"unmerged|{clean_name}|{clean_gender}|{clean_blood}|{salt}"
            return hashlib.sha256(raw.encode()).hexdigest()

        if birth_year is not None:
            raw = f"{clean_name}|{clean_gender}|{clean_blood}|yob:{birth_year}"
        elif unique_fallback is not None:
            raw = f"unmerged_no_yob|{clean_name}|{clean_gender}|{clean_blood}|{unique_fallback}"
        else:
            raw = f"{clean_name}|{clean_gender}|{clean_blood}"

        return hashlib.sha256(raw.encode()).hexdigest()

    def __repr__(self) -> str:
        return f"<Patient id={self.patient_id} name={self.name!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# hospitals
# ─────────────────────────────────────────────────────────────────────────────

class Hospital(Base):
    __tablename__ = "hospitals"
    __table_args__ = (
        UniqueConstraint("hospital_name", name="uq_hospitals_name"),
    )

    hospital_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    hospital_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)

    encounters: Mapped[List["Encounter"]] = relationship(
        "Encounter", back_populates="hospital"
    )

    def __repr__(self) -> str:
        return f"<Hospital id={self.hospital_id} name={self.hospital_name!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# doctors
# ─────────────────────────────────────────────────────────────────────────────

class Doctor(Base):
    __tablename__ = "doctors"
    __table_args__ = (
        UniqueConstraint("doctor_name", name="uq_doctors_name"),
    )

    doctor_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    doctor_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)

    encounters: Mapped[List["Encounter"]] = relationship(
        "Encounter", back_populates="doctor"
    )

    def __repr__(self) -> str:
        return f"<Doctor id={self.doctor_id} name={self.doctor_name!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# conditions (lookup)
# ─────────────────────────────────────────────────────────────────────────────

class Condition(Base):
    __tablename__ = "conditions"
    __table_args__ = (
        UniqueConstraint("condition_name", name="uq_conditions_name"),
    )

    condition_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    condition_name: Mapped[str] = mapped_column(String(255), nullable=False)

    encounter_conditions: Mapped[List["EncounterCondition"]] = relationship(
        "EncounterCondition", back_populates="condition"
    )


# ─────────────────────────────────────────────────────────────────────────────
# medications (lookup)
# ─────────────────────────────────────────────────────────────────────────────

class Medication(Base):
    __tablename__ = "medications"
    __table_args__ = (
        UniqueConstraint("medication_name", name="uq_medications_name"),
    )

    medication_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    medication_name: Mapped[str] = mapped_column(String(255), nullable=False)

    encounter_medications: Mapped[List["EncounterMedication"]] = relationship(
        "EncounterMedication", back_populates="medication"
    )


# ─────────────────────────────────────────────────────────────────────────────
# encounters
# ─────────────────────────────────────────────────────────────────────────────

class Encounter(Base):
    """One row per hospital admission record sourced from the CSV.

    source_record_id is a hash of the original row to prevent duplicate imports.
    """
    __tablename__ = "encounters"
    __table_args__ = (
        UniqueConstraint("source_record_id", name="uq_encounters_source_record"),
        CheckConstraint(
            "discharge_date IS NULL OR discharge_date >= admission_date",
            name="ck_encounters_dates",
        ),
        CheckConstraint(
            "billing_amount IS NULL OR billing_amount >= 0",
            name="ck_encounters_billing",
        ),
        CheckConstraint(
            "admission_type IN ('Elective', 'Emergency', 'Urgent', 'Unknown')",
            name="ck_encounters_admission_type",
        ),
        Index("ix_encounters_patient_id", "patient_id"),
        Index("ix_encounters_admission_date", "admission_date"),
        Index("ix_encounters_hospital_id", "hospital_id"),
    )

    encounter_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False
    )
    hospital_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("hospitals.hospital_id", ondelete="SET NULL"), nullable=True
    )
    doctor_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("doctors.doctor_id", ondelete="SET NULL"), nullable=True
    )
    import_batch_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("import_batches.batch_id", ondelete="SET NULL"), nullable=True
    )

    admission_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    discharge_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    admission_type: Mapped[str] = mapped_column(String(20), default="Unknown", nullable=False)
    room_number: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    insurance_provider: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    billing_amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    test_results: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    source_record_id: Mapped[str] = mapped_column(String(64), nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)

    # Relationships
    patient: Mapped["Patient"] = relationship("Patient", back_populates="encounters")
    hospital: Mapped[Optional["Hospital"]] = relationship("Hospital", back_populates="encounters")
    doctor: Mapped[Optional["Doctor"]] = relationship("Doctor", back_populates="encounters")
    import_batch: Mapped[Optional["ImportBatch"]] = relationship("ImportBatch")
    encounter_conditions: Mapped[List["EncounterCondition"]] = relationship(
        "EncounterCondition", back_populates="encounter", cascade="all, delete-orphan"
    )
    encounter_medications: Mapped[List["EncounterMedication"]] = relationship(
        "EncounterMedication", back_populates="encounter", cascade="all, delete-orphan"
    )
    observations: Mapped[List["Observation"]] = relationship(
        "Observation", back_populates="encounter"
    )

    def __repr__(self) -> str:
        return f"<Encounter id={self.encounter_id} patient_id={self.patient_id}>"


# ─────────────────────────────────────────────────────────────────────────────
# encounter_conditions (many-to-many join)
# ─────────────────────────────────────────────────────────────────────────────

class EncounterCondition(Base):
    __tablename__ = "encounter_conditions"
    __table_args__ = (
        UniqueConstraint("encounter_id", "condition_id", name="uq_enc_condition"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    encounter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("encounters.encounter_id", ondelete="CASCADE"), nullable=False
    )
    condition_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("conditions.condition_id", ondelete="CASCADE"), nullable=False
    )

    encounter: Mapped["Encounter"] = relationship("Encounter", back_populates="encounter_conditions")
    condition: Mapped["Condition"] = relationship("Condition", back_populates="encounter_conditions")


# ─────────────────────────────────────────────────────────────────────────────
# encounter_medications (many-to-many join)
# ─────────────────────────────────────────────────────────────────────────────

class EncounterMedication(Base):
    __tablename__ = "encounter_medications"
    __table_args__ = (
        UniqueConstraint("encounter_id", "medication_id", name="uq_enc_medication"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    encounter_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("encounters.encounter_id", ondelete="CASCADE"), nullable=False
    )
    medication_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("medications.medication_id", ondelete="CASCADE"), nullable=False
    )

    encounter: Mapped["Encounter"] = relationship("Encounter", back_populates="encounter_medications")
    medication: Mapped["Medication"] = relationship("Medication", back_populates="encounter_medications")


# ─────────────────────────────────────────────────────────────────────────────
# observations
# ─────────────────────────────────────────────────────────────────────────────

class Observation(Base):
    """Time-stamped clinical observations.

    NOTE: This dataset contains ONLY 'Test Results' (Normal/Abnormal/Inconclusive).
    No vital signs, lab values, or longitudinal measurements exist in the source.
    This table can accept future real data. The 'source' column distinguishes
    imported vs. manually entered vs. synthetic data.
    """
    __tablename__ = "observations"
    __table_args__ = (
        Index("ix_observations_patient_id", "patient_id"),
        Index("ix_observations_recorded_at", "recorded_at"),
        CheckConstraint(
            "source IN ('imported', 'manual', 'synthetic')",
            name="ck_observations_source",
        ),
    )

    observation_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    patient_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("patients.patient_id", ondelete="CASCADE"), nullable=False
    )
    encounter_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("encounters.encounter_id", ondelete="SET NULL"), nullable=True
    )
    observation_type: Mapped[str] = mapped_column(String(100), nullable=False)
    value: Mapped[str] = mapped_column(String(255), nullable=False)
    unit: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="imported", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    patient: Mapped["Patient"] = relationship("Patient", back_populates="observations")
    encounter: Mapped[Optional["Encounter"]] = relationship("Encounter", back_populates="observations")


# ─────────────────────────────────────────────────────────────────────────────
# import_batches
# ─────────────────────────────────────────────────────────────────────────────

class ImportBatch(Base):
    __tablename__ = "import_batches"

    batch_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    import_started_at: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)
    import_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    records_processed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_imported: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    records_rejected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="started", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    rejected_rows_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_sample: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    def __repr__(self) -> str:
        return f"<ImportBatch id={self.batch_id} file={self.filename!r} status={self.status!r}>"


# ─────────────────────────────────────────────────────────────────────────────
# audit_logs
# ─────────────────────────────────────────────────────────────────────────────

class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_entity", "entity_type", "entity_id"),
        Index("ix_audit_logs_timestamp", "timestamp"),
    )

    audit_id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    actor: Mapped[str] = mapped_column(String(100), default="system", nullable=False)
    action: Mapped[str] = mapped_column(String(50), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(100), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime, default=_now, nullable=False)
    metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    def __repr__(self) -> str:
        return f"<AuditLog id={self.audit_id} action={self.action!r} entity={self.entity_type}>"
