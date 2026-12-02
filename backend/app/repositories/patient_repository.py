"""Patient repository – all database queries for patients and encounters."""
import hashlib
import uuid
from datetime import date
from typing import List, Optional, Tuple

from sqlalchemy import func, text, select, or_
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.models import (
    Patient, Encounter, Hospital, Doctor,
    Condition, Medication, EncounterCondition, EncounterMedication,
    Observation,
)
from app.schemas.schemas import (
    PatientSummary, PatientDetail, EncounterOut,
    PatientCreate, PatientUpdate, EncounterCreate, EncounterUpdate,
)
from app.services.audit_service import record_audit_log


class PatientRepository:
    def __init__(self, db: Session):
        self.db = db

    # ── list / search ─────────────────────────────────────────

    def list_patients(
        self,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
        gender: Optional[str] = None,
        blood_type: Optional[str] = None,
        sort_by: str = "name",
        sort_order: str = "asc",
    ) -> Tuple[int, List[PatientSummary]]:
        """Return paginated patient list with optional search/filter."""
        q = self.db.query(Patient)

        if search:
            q = q.filter(Patient.name.ilike(f"%{search}%"))
        if gender:
            q = q.filter(Patient.gender == gender)
        if blood_type:
            q = q.filter(Patient.blood_type == blood_type)

        # Sorting
        sort_col = getattr(Patient, sort_by, Patient.name)
        if sort_order == "desc":
            q = q.order_by(sort_col.desc())
        else:
            q = q.order_by(sort_col.asc())

        total = q.count()
        patients = q.offset((page - 1) * page_size).limit(page_size).all()

        summaries = []
        for p in patients:
            enc_count = self.db.query(func.count(Encounter.encounter_id)).filter(
                Encounter.patient_id == p.patient_id
            ).scalar() or 0
            last_adm = self.db.query(func.max(Encounter.admission_date)).filter(
                Encounter.patient_id == p.patient_id
            ).scalar()
            summaries.append(PatientSummary(
                patient_id=p.patient_id,
                name=p.name,
                age=p.age,
                gender=p.gender,
                blood_type=p.blood_type,
                total_encounters=enc_count,
                last_admission=last_adm,
            ))

        return total, summaries

    # ── single patient ────────────────────────────────────────

    def get_patient_by_id(self, patient_id: int) -> Optional[Patient]:
        return (
            self.db.query(Patient)
            .options(
                selectinload(Patient.encounters)
                .selectinload(Encounter.encounter_conditions)
                .selectinload(EncounterCondition.condition),
                selectinload(Patient.encounters)
                .selectinload(Encounter.encounter_medications)
                .selectinload(EncounterMedication.medication),
                selectinload(Patient.encounters).selectinload(Encounter.hospital),
                selectinload(Patient.encounters).selectinload(Encounter.doctor),
                selectinload(Patient.observations),
            )
            .filter(Patient.patient_id == patient_id)
            .first()
        )

    # ── encounters ────────────────────────────────────────────

    def get_patient_encounters(self, patient_id: int) -> List[Encounter]:
        return (
            self.db.query(Encounter)
            .options(
                selectinload(Encounter.encounter_conditions)
                .selectinload(EncounterCondition.condition),
                selectinload(Encounter.encounter_medications)
                .selectinload(EncounterMedication.medication),
                selectinload(Encounter.hospital),
                selectinload(Encounter.doctor),
            )
            .filter(Encounter.patient_id == patient_id)
            .order_by(Encounter.admission_date.desc())
            .all()
        )

    # ── data completeness ────────────────────────────────────

    def compute_data_completeness(self, patient: Patient) -> dict:
        fields = {
            "name": bool(patient.name),
            "age": patient.age is not None,
            "gender": bool(patient.gender),
            "blood_type": bool(patient.blood_type),
            "has_encounters": len(patient.encounters) > 0,
            "has_conditions": any(
                ec.condition for e in patient.encounters for ec in e.encounter_conditions
            ),
            "has_medications": any(
                em.medication for e in patient.encounters for em in e.encounter_medications
            ),
            "has_observations": len(patient.observations) > 0,
            "has_billing": any(e.billing_amount for e in patient.encounters),
            "has_insurance": any(e.insurance_provider for e in patient.encounters),
        }
        score = sum(fields.values()) / len(fields) * 100
        return {"score": round(score, 1), "fields": fields}

    # ── AI context retrieval ──────────────────────────────────

    def get_patient_context_for_ai(self, patient_id: int) -> Optional[dict]:
        """Build a minimal, safe data snapshot for AI prompting."""
        patient = self.get_patient_by_id(patient_id)
        if not patient:
            return None

        encounters_data = []
        for enc in sorted(patient.encounters, key=lambda e: e.admission_date or date.min):
            encounters_data.append({
                "encounter_id": enc.encounter_id,
                "admission_date": str(enc.admission_date) if enc.admission_date else None,
                "discharge_date": str(enc.discharge_date) if enc.discharge_date else None,
                "admission_type": enc.admission_type,
                "hospital": enc.hospital.hospital_name if enc.hospital else None,
                "doctor": enc.doctor.doctor_name if enc.doctor else None,
                "conditions": [ec.condition.condition_name for ec in enc.encounter_conditions],
                "medications": [em.medication.medication_name for em in enc.encounter_medications],
                "test_results": enc.test_results,
                "insurance_provider": enc.insurance_provider,
            })

        return {
            "patient_id": patient.patient_id,
            "name": patient.name,
            "age": patient.age,
            "gender": patient.gender,
            "blood_type": patient.blood_type,
            "total_encounters": len(encounters_data),
            "encounters": encounters_data,
            "observations_count": len(patient.observations),
            "data_source": "PostgreSQL – imported from healthcare dataset",
        }

    # ── Audited mutations (patient & encounter changes) ────────

    def create_patient(self, payload: PatientCreate, actor: str = "system") -> Patient:
        """Create a patient record and write an audit_logs entry."""
        identity_hash = Patient.compute_identity_hash(
            payload.name,
            payload.gender,
            payload.blood_type,
            unique_fallback=uuid.uuid4().hex,
        )
        patient = Patient(
            identity_hash=identity_hash,
            name=payload.name.strip(),
            age=payload.age,
            gender=payload.gender,
            blood_type=payload.blood_type.strip() if payload.blood_type else None,
        )
        self.db.add(patient)
        self.db.flush()

        record_audit_log(
            self.db,
            actor=actor,
            action="create",
            entity_type="patient",
            entity_id=patient.patient_id,
            metadata={"source": "api", "fields": ["name", "age", "gender", "blood_type"]},
        )
        self.db.commit()
        self.db.refresh(patient)
        return patient

    def update_patient(
        self, patient_id: int, payload: PatientUpdate, actor: str = "system"
    ) -> Optional[Patient]:
        """Update patient attributes and record non-PHI change metadata in audit_logs."""
        patient = self.db.query(Patient).filter(Patient.patient_id == patient_id).first()
        if not patient:
            return None

        changed_fields: List[str] = []
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if getattr(patient, field) != value:
                setattr(patient, field, value)
                changed_fields.append(field)

        if changed_fields:
            self.db.flush()
            record_audit_log(
                self.db,
                actor=actor,
                action="update",
                entity_type="patient",
                entity_id=patient.patient_id,
                metadata={"source": "api", "changed_fields": changed_fields},
            )
            self.db.commit()
            self.db.refresh(patient)

        return patient

    def create_encounter(
        self, patient_id: int, payload: EncounterCreate, actor: str = "system"
    ) -> Optional[Encounter]:
        """Create an encounter for an existing patient and write an audit_logs entry."""
        patient = self.db.query(Patient).filter(Patient.patient_id == patient_id).first()
        if not patient:
            return None

        hospital = None
        if payload.hospital_name and payload.hospital_name.strip():
            h_name = payload.hospital_name.strip()
            hospital = self.db.query(Hospital).filter_by(hospital_name=h_name).first()
            if not hospital:
                hospital = Hospital(hospital_name=h_name)
                self.db.add(hospital)
                self.db.flush()

        doctor = None
        if payload.doctor_name and payload.doctor_name.strip():
            d_name = payload.doctor_name.strip()
            doctor = self.db.query(Doctor).filter_by(doctor_name=d_name).first()
            if not doctor:
                doctor = Doctor(doctor_name=d_name)
                self.db.add(doctor)
                self.db.flush()

        source_id = hashlib.sha256(f"manual|{patient_id}|{uuid.uuid4().hex}".encode()).hexdigest()
        encounter = Encounter(
            patient_id=patient_id,
            hospital_id=hospital.hospital_id if hospital else None,
            doctor_id=doctor.doctor_id if doctor else None,
            admission_date=payload.admission_date,
            discharge_date=payload.discharge_date,
            admission_type=payload.admission_type,
            room_number=payload.room_number,
            insurance_provider=payload.insurance_provider,
            billing_amount=payload.billing_amount,
            test_results=payload.test_results,
            source_record_id=source_id,
        )
        self.db.add(encounter)
        self.db.flush()

        if payload.condition_name and payload.condition_name.strip():
            c_name = payload.condition_name.strip()
            cond = self.db.query(Condition).filter_by(condition_name=c_name).first()
            if not cond:
                cond = Condition(condition_name=c_name)
                self.db.add(cond)
                self.db.flush()
            self.db.add(EncounterCondition(encounter_id=encounter.encounter_id, condition_id=cond.condition_id))

        if payload.medication_name and payload.medication_name.strip():
            m_name = payload.medication_name.strip()
            med = self.db.query(Medication).filter_by(medication_name=m_name).first()
            if not med:
                med = Medication(medication_name=m_name)
                self.db.add(med)
                self.db.flush()
            self.db.add(EncounterMedication(encounter_id=encounter.encounter_id, medication_id=med.medication_id))

        record_audit_log(
            self.db,
            actor=actor,
            action="create",
            entity_type="encounter",
            entity_id=encounter.encounter_id,
            metadata={
                "source": "api",
                "patient_id": patient_id,
                "admission_type": encounter.admission_type,
            },
        )
        self.db.commit()
        return self.get_patient_encounters(patient_id)[0]

    def update_encounter(
        self, encounter_id: int, payload: EncounterUpdate, actor: str = "system"
    ) -> Optional[Encounter]:
        """Update encounter fields and record change metadata in audit_logs."""
        encounter = self.db.query(Encounter).filter(Encounter.encounter_id == encounter_id).first()
        if not encounter:
            return None

        changed_fields: List[str] = []
        updates = payload.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if getattr(encounter, field) != value:
                setattr(encounter, field, value)
                changed_fields.append(field)

        if changed_fields:
            self.db.flush()
            record_audit_log(
                self.db,
                actor=actor,
                action="update",
                entity_type="encounter",
                entity_id=encounter.encounter_id,
                metadata={
                    "source": "api",
                    "patient_id": encounter.patient_id,
                    "changed_fields": changed_fields,
                },
            )
            self.db.commit()
            self.db.refresh(encounter)

        return encounter
