"""CSV import service.

Handles validation, deduplication, and transactional import of the
Kaggle healthcare CSV dataset into the normalized PostgreSQL schema.

Patient identity strategy:
  identity_hash = SHA-256(lowercase name | known gender | blood_type | yob:<year>)
  Two rows are only matched when name, known gender, blood type, and
  approximate birth year (admission_year - age) all match. Records missing
  any quasi-identifier are salted with source_record_id so patients are NEVER
  auto-merged merely by name. See docs/DATASET_ANALYSIS.md.

Source record deduplication:
  source_record_id = SHA-256 of the canonical row string.
  Importing the same file twice will NOT create duplicate encounters.
"""

import hashlib
import io
import json
import math
import os
import time
from datetime import datetime, date
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Optional, Tuple

import pandas as pd
from sqlalchemy.orm import Session

from app.models.models import (
    Patient, Hospital, Doctor, Condition, Medication,
    Encounter, EncounterCondition, EncounterMedication,
    Observation, ImportBatch, AuditLog,
)
from app.schemas.schemas import (
    ImportPreviewResponse, ImportPreviewRow, ImportExecuteResponse,
)
from app.services.audit_service import mark_service_audited, record_audit_log


# ── Expected columns ──────────────────────────────────────────────────────────

REQUIRED_COLUMNS = {"Name", "Age", "Gender", "Date of Admission"}
OPTIONAL_COLUMNS = {
    "Blood Type", "Medical Condition", "Doctor", "Hospital",
    "Insurance Provider", "Billing Amount", "Room Number",
    "Admission Type", "Discharge Date", "Medication", "Test Results",
}
ALL_EXPECTED = REQUIRED_COLUMNS | OPTIONAL_COLUMNS

VALID_ADMISSION_TYPES = {"Elective", "Emergency", "Urgent"}
VALID_TEST_RESULTS = {"Normal", "Abnormal", "Inconclusive"}
VALID_GENDERS = {"Male", "Female", "Other"}


def _sha256(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _clean_str(val) -> str:
    if val is None or pd.isna(val):
        return ""
    s = str(val).strip()
    return "" if s.lower() == "nan" else s


def _parse_date(val) -> Optional[date]:
    if pd.isna(val) or val == "":
        return None
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(str(val).strip(), fmt).date()
        except ValueError:
            continue
    return None


def _parse_decimal(val) -> Optional[Decimal]:
    if pd.isna(val) or val == "":
        return None
    try:
        return Decimal(str(val).strip().replace(",", ""))
    except InvalidOperation:
        return None


def _canonicalize_admission_type(val: str) -> str:
    v = str(val).strip().title()
    return v if v in VALID_ADMISSION_TYPES else "Unknown"


# ─────────────────────────────────────────────────────────────────────────────
# Preview (no DB writes)
# ─────────────────────────────────────────────────────────────────────────────

def preview_csv(file_content: bytes, filename: str) -> ImportPreviewResponse:
    """Validate CSV and return a preview without writing to the database."""
    try:
        df = pd.read_csv(io.BytesIO(file_content))
    except Exception as exc:
        return ImportPreviewResponse(
            total_rows=0,
            valid_rows=0,
            warning_rows=0,
            rejected_rows=0,
            columns_found=[],
            missing_required_columns=list(REQUIRED_COLUMNS),
            preview_rows=[],
            is_sample_data=False,
        )

    df.columns = [c.strip() for c in df.columns]
    columns_found = list(df.columns)
    missing_required = [c for c in REQUIRED_COLUMNS if c not in df.columns]

    is_sample = "sample" in filename.lower() or len(df) <= 100

    preview_rows: List[ImportPreviewRow] = []
    valid_count = 0
    warning_count = 0
    rejected_count = 0

    for i, row in df.head(50).iterrows():
        issues = []
        status = "valid"
        row_data = row.where(pd.notna(row), other=None).to_dict()

        # Name
        name_raw = row.get("Name")
        name = "" if (name_raw is None or (isinstance(name_raw, float) and pd.isna(name_raw))) else str(name_raw).strip()
        if not name or name.lower() == 'nan':
            issues.append("Missing required field: Name")
            status = "rejected"

        # Age
        age_raw = row.get("Age")
        if age_raw is not None and not pd.isna(age_raw):
            try:
                age = int(age_raw)
                if not (0 <= age <= 150):
                    issues.append(f"Age out of range: {age}")
                    status = "warning" if status == "valid" else status
            except (ValueError, TypeError):
                issues.append(f"Invalid age: {age_raw}")
                status = "warning" if status == "valid" else status

        # Admission date
        adm_raw = row.get("Date of Admission", "")
        adm_date = _parse_date(adm_raw)
        if not adm_date:
            issues.append(f"Could not parse admission date: {adm_raw!r}")
            status = "warning" if status == "valid" else status

        # Discharge date
        dis_raw = row.get("Discharge Date", "")
        dis_date = _parse_date(dis_raw)
        if adm_date and dis_date and dis_date < adm_date:
            issues.append("Discharge date before admission date")
            status = "warning" if status == "valid" else status

        # Admission type
        adm_type = str(row.get("Admission Type", "")).strip()
        if adm_type and adm_type not in VALID_ADMISSION_TYPES:
            issues.append(f"Unknown admission type: {adm_type!r}")
            status = "warning" if status == "valid" else status

        # Billing
        billing_raw = row.get("Billing Amount")
        if billing_raw is not None and not pd.isna(billing_raw):
            try:
                b = float(billing_raw)
                if b < 0:
                    issues.append("Billing amount is negative")
                    status = "warning" if status == "valid" else status
            except (ValueError, TypeError):
                issues.append(f"Invalid billing amount: {billing_raw}")

        if status == "rejected":
            rejected_count += 1
        elif status == "warning":
            warning_count += 1
        else:
            valid_count += 1

        preview_rows.append(ImportPreviewRow(
            row_number=int(i) + 1,
            status=status,
            data={str(k): (str(v) if v is not None else None) for k, v in row_data.items()},
            issues=issues,
        ))

    # For rows beyond the 50-row preview, do a quick count
    for i, row in df.iloc[50:].iterrows():
        name = str(row.get("Name", "")).strip()
        if not name:
            rejected_count += 1
        else:
            valid_count += 1

    return ImportPreviewResponse(
        total_rows=len(df),
        valid_rows=valid_count,
        warning_rows=warning_count,
        rejected_rows=rejected_count,
        columns_found=columns_found,
        missing_required_columns=missing_required,
        preview_rows=preview_rows,
        is_sample_data=is_sample,
    )


# ─────────────────────────────────────────────────────────────────────────────
# Execute import (transactional)
# ─────────────────────────────────────────────────────────────────────────────

def execute_import(
    db: Session,
    file_content: bytes,
    filename: str,
) -> ImportExecuteResponse:
    """Import CSV into the database transactionally.

    Uses get-or-create for patients, hospitals, doctors, conditions,
    and medications to avoid duplicates across repeated imports.
    """
    start_time = time.time()

    # Parse CSV
    df = pd.read_csv(io.BytesIO(file_content))
    df.columns = [c.strip() for c in df.columns]
    is_sample = "sample" in filename.lower() or len(df) <= 100

    mark_service_audited(db)

    try:
        # Create import batch record
        batch = ImportBatch(
            filename=filename,
            import_started_at=datetime.utcnow(),
            status="running",
            is_sample=is_sample,
        )
        db.add(batch)
        db.flush()  # get batch_id without committing

        records_processed = 0
        records_imported = 0
        rejected_rows: List[dict] = []

        # ── Caches to avoid repeated DB lookups within a single import ────────
        existing_sources: set = set(r[0] for r in db.query(Encounter.source_record_id).all())
        hospital_cache: Dict[str, Hospital] = {h.hospital_name: h for h in db.query(Hospital).all()}
        doctor_cache: Dict[str, Doctor] = {d.doctor_name: d for d in db.query(Doctor).all()}
        condition_cache: Dict[str, Condition] = {c.condition_name: c for c in db.query(Condition).all()}
        medication_cache: Dict[str, Medication] = {m.medication_name: m for m in db.query(Medication).all()}
        patient_cache: Dict[str, Patient] = {p.identity_hash: p for p in db.query(Patient).all()}

        # ── Pre-seed reference lookup tables in bulk ──────────────────────────
        if "Hospital" in df.columns:
            raw_h = [str(h).strip() for h in df["Hospital"].dropna().unique() if str(h).strip() and str(h).strip().lower() != "nan"]
            new_h = [Hospital(hospital_name=h) for h in raw_h if h not in hospital_cache]
            if new_h:
                for i in range(0, len(new_h), 2000):
                    db.add_all(new_h[i:i+2000])
                    db.flush()
                for h in new_h:
                    hospital_cache[h.hospital_name] = h

        if "Doctor" in df.columns:
            raw_d = [str(d).strip() for d in df["Doctor"].dropna().unique() if str(d).strip() and str(d).strip().lower() != "nan"]
            new_d = [Doctor(doctor_name=d) for d in raw_d if d not in doctor_cache]
            if new_d:
                for i in range(0, len(new_d), 2000):
                    db.add_all(new_d[i:i+2000])
                    db.flush()
                for d in new_d:
                    doctor_cache[d.doctor_name] = d

        if "Medical Condition" in df.columns:
            raw_c = [str(c).strip() for c in df["Medical Condition"].dropna().unique() if str(c).strip() and str(c).strip().lower() != "nan"]
            new_c = [Condition(condition_name=c) for c in raw_c if c not in condition_cache]
            if new_c:
                db.add_all(new_c)
                db.flush()
                for c in new_c:
                    condition_cache[c.condition_name] = c

        if "Medication" in df.columns:
            raw_m = [str(m).strip() for m in df["Medication"].dropna().unique() if str(m).strip() and str(m).strip().lower() != "nan"]
            new_m = [Medication(medication_name=m) for m in raw_m if m not in medication_cache]
            if new_m:
                db.add_all(new_m)
                db.flush()
                for m in new_m:
                    medication_cache[m.medication_name] = m

        def get_or_create_hospital(name: str) -> Optional[Hospital]:
            key = name.strip()
            if not key:
                return None
            if key not in hospital_cache:
                obj = Hospital(hospital_name=key)
                db.add(obj)
                db.flush([obj])
                hospital_cache[key] = obj
            return hospital_cache[key]

        def get_or_create_doctor(name: str) -> Optional[Doctor]:
            key = name.strip()
            if not key:
                return None
            if key not in doctor_cache:
                obj = Doctor(doctor_name=key)
                db.add(obj)
                db.flush([obj])
                doctor_cache[key] = obj
            return doctor_cache[key]

        def get_or_create_condition(name: str) -> Optional[Condition]:
            key = name.strip()
            if not key:
                return None
            if key not in condition_cache:
                obj = Condition(condition_name=key)
                db.add(obj)
                db.flush([obj])
                condition_cache[key] = obj
            return condition_cache[key]

        def get_or_create_medication(name: str) -> Optional[Medication]:
            key = name.strip()
            if not key:
                return None
            if key not in medication_cache:
                obj = Medication(medication_name=key)
                db.add(obj)
                db.flush([obj])
                medication_cache[key] = obj
            return medication_cache[key]

        created_patient_ids: List[int] = []
        updated_patient_ids: set = set()
        pending_patients: List[Patient] = []

        def get_or_stage_patient(
            name: str,
            gender: str,
            blood_type: str,
            age: Optional[int],
            approx_yob: Optional[int],
            source_record_id: str,
        ) -> Patient:
            g_val = gender if gender in VALID_GENDERS else "Unknown"
            b_val = blood_type or None
            identity_hash = Patient.compute_identity_hash(
                name,
                g_val,
                b_val,
                birth_year=approx_yob,
                unique_fallback=source_record_id,
            )
            if identity_hash not in patient_cache:
                obj = Patient(
                    identity_hash=identity_hash,
                    name=name.strip(),
                    age=age,
                    gender=g_val,
                    blood_type=b_val,
                )
                patient_cache[identity_hash] = obj
                pending_patients.append(obj)
            else:
                obj = patient_cache[identity_hash]
                if age is not None and obj.age is None:
                    obj.age = age
                    if obj.patient_id is not None:
                        updated_patient_ids.add(obj.patient_id)
            return obj

        # Chunk buffer for batch encounter insertion
        pending_encounters = []

        def flush_pending_encounters():
            nonlocal pending_encounters, pending_patients, records_imported
            if not pending_encounters:
                return

            audit_entries: List[AuditLog] = []

            # First flush any newly staged patients in this chunk so patient_ids exist
            if pending_patients:
                db.add_all(pending_patients)
                db.flush()
                for pat in pending_patients:
                    created_patient_ids.append(pat.patient_id)
                    audit_entries.append(AuditLog(
                        actor="system",
                        action="create",
                        entity_type="patient",
                        entity_id=str(pat.patient_id),
                        metadata_json=json.dumps({
                            "batch_id": batch.batch_id,
                            "source": "csv_import",
                        }),
                    ))
                pending_patients = []

            # Build and flush encounters with resolved patient_ids
            enc_list: List[Encounter] = []
            for item in pending_encounters:
                pat_obj, enc_kwargs, cond_name, med_name, t_results, a_date = item
                enc = Encounter(patient_id=pat_obj.patient_id, **enc_kwargs)
                enc_list.append(enc)

            db.add_all(enc_list)
            db.flush()

            # Add conditions, medications, observations, and encounter audit logs
            secondary_objects = []
            for enc, item in zip(enc_list, pending_encounters):
                pat_obj, _, cond_name, med_name, t_results, a_date = item
                if cond_name:
                    cond = get_or_create_condition(cond_name)
                    if cond:
                        secondary_objects.append(EncounterCondition(
                            encounter_id=enc.encounter_id,
                            condition_id=cond.condition_id,
                        ))
                if med_name:
                    med = get_or_create_medication(med_name)
                    if med:
                        secondary_objects.append(EncounterMedication(
                            encounter_id=enc.encounter_id,
                            medication_id=med.medication_id,
                        ))
                if t_results and a_date:
                    secondary_objects.append(Observation(
                        patient_id=pat_obj.patient_id,
                        encounter_id=enc.encounter_id,
                        observation_type="Test Results",
                        value=t_results,
                        unit=None,
                        recorded_at=datetime.combine(a_date, datetime.min.time()),
                        source="imported",
                        notes="Sourced from dataset Test Results column",
                    ))
                audit_entries.append(AuditLog(
                    actor="system",
                    action="create",
                    entity_type="encounter",
                    entity_id=str(enc.encounter_id),
                    metadata_json=json.dumps({
                        "batch_id": batch.batch_id,
                        "patient_id": pat_obj.patient_id,
                        "admission_type": enc.admission_type,
                    }),
                ))
                records_imported += 1

            if secondary_objects:
                db.add_all(secondary_objects)
            if audit_entries:
                db.add_all(audit_entries)
            db.flush()
            pending_encounters = []

        for idx, row in df.iterrows():
            records_processed += 1
            row_issues = []

            try:
                # ── Parse fields ──────────────────────────────────────────────
                name = _clean_str(row.get("Name"))
                if not name:
                    raise ValueError("Missing Name")

                age_raw = row.get("Age")
                age: Optional[int] = None
                if age_raw is not None and not pd.isna(age_raw):
                    try:
                        age = int(float(age_raw))
                        if not (0 <= age <= 150):
                            row_issues.append(f"Age {age} clamped to null (out of range)")
                            age = None
                    except (ValueError, TypeError):
                        row_issues.append(f"Invalid age: {age_raw}")

                gender = _clean_str(row.get("Gender"))
                blood_type = _clean_str(row.get("Blood Type"))
                condition_name = _clean_str(row.get("Medical Condition"))
                hospital_name = _clean_str(row.get("Hospital"))
                doctor_name = _clean_str(row.get("Doctor"))
                insurance = _clean_str(row.get("Insurance Provider"))
                medication_name = _clean_str(row.get("Medication"))
                test_results_raw = _clean_str(row.get("Test Results"))
                room_number = _clean_str(row.get("Room Number"))

                adm_date = _parse_date(row.get("Date of Admission"))
                dis_date = _parse_date(row.get("Discharge Date"))
                billing = _parse_decimal(row.get("Billing Amount"))
                if billing is not None and billing < 0:
                    row_issues.append(f"Negative billing amount ({billing}) clamped to null")
                    billing = None
                adm_type = _canonicalize_admission_type(_clean_str(row.get("Admission Type")))
                test_results = test_results_raw if test_results_raw in VALID_TEST_RESULTS else None

                # Date validation
                if adm_date and dis_date and dis_date < adm_date:
                    row_issues.append("Discharge before admission – discharge set to null")
                    dis_date = None

                # ── Compute source record ID ──────────────────────────────────
                canonical = (
                    f"{name.lower()}|{age}|{gender}|{blood_type}|{condition_name}|"
                    f"{str(adm_date)}|{hospital_name}|{doctor_name}"
                )
                source_record_id = _sha256(canonical)

                # ── Fast Skip duplicate encounters (O(1) memory lookup) ────────
                if source_record_id in existing_sources:
                    continue
                existing_sources.add(source_record_id)

                # ── Approximate birth year for safe identity resolution ───────
                approx_yob: Optional[int] = None
                if age is not None and adm_date is not None:
                    approx_yob = adm_date.year - age

                # ── Get or stage reference entities ───────────────────────────
                patient = get_or_stage_patient(
                    name, gender, blood_type, age, approx_yob, source_record_id
                )
                hospital = get_or_create_hospital(hospital_name) if hospital_name else None
                doctor = get_or_create_doctor(doctor_name) if doctor_name else None

                enc_kwargs = {
                    "hospital_id": hospital.hospital_id if hospital else None,
                    "doctor_id": doctor.doctor_id if doctor else None,
                    "import_batch_id": batch.batch_id,
                    "admission_date": adm_date,
                    "discharge_date": dis_date,
                    "admission_type": adm_type,
                    "room_number": room_number or None,
                    "insurance_provider": insurance or None,
                    "billing_amount": billing,
                    "test_results": test_results,
                    "source_record_id": source_record_id,
                }

                pending_encounters.append((patient, enc_kwargs, condition_name, medication_name, test_results, adm_date))
                if len(pending_encounters) >= 1000:
                    flush_pending_encounters()

            except Exception as exc:
                rejected_rows.append({
                    "row_number": int(idx) + 1,
                    "reason": str(exc),
                    "data": {k: str(v) for k, v in row.items() if not pd.isna(v)},
                })

        flush_pending_encounters()

        # Log any updated patients
        for pid in updated_patient_ids:
            db.add(AuditLog(
                actor="system",
                action="update",
                entity_type="patient",
                entity_id=str(pid),
                metadata_json=json.dumps({
                    "batch_id": batch.batch_id,
                    "field": "age",
                }),
            ))

        # ── Finalize batch ────────────────────────────────────────────────────
        batch.records_processed = records_processed
        batch.records_imported = records_imported
        batch.records_rejected = len(rejected_rows)
        batch.import_completed_at = datetime.utcnow()
        batch.status = "completed"
        if rejected_rows:
            batch.notes = f"{len(rejected_rows)} rows rejected. See rejected rows report."
            batch.rejected_rows_json = json.dumps(rejected_rows[:500], default=str)

        # Audit log for import batch
        record_audit_log(
            db,
            actor="system",
            action="import",
            entity_type="import_batch",
            entity_id=str(batch.batch_id),
            metadata={
                "filename": filename,
                "imported": records_imported,
                "rejected": len(rejected_rows),
                "patients_created": len(created_patient_ids),
            },
        )
        db.commit()

        elapsed = time.time() - start_time
        return ImportExecuteResponse(
            batch_id=batch.batch_id,
            filename=filename,
            records_processed=records_processed,
            records_imported=records_imported,
            records_rejected=len(rejected_rows),
            status="completed",
            duration_seconds=round(elapsed, 2),
            rejected_rows=rejected_rows[:100],  # cap response size
        )
    except Exception:
        db.rollback()
        raise
