"""FastAPI router – patients endpoints."""
import math
from typing import Optional
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.repositories.patient_repository import PatientRepository
from app.schemas.schemas import (
    PatientListResponse, PatientDetail, EncounterOut,
    TimelineEvent, AskRequest, AskResponse,
    PatientCreate, PatientUpdate, PatientSummary,
    EncounterCreate, EncounterUpdate,
)
from app.services.ai_service import answer_patient_question

router = APIRouter(prefix="/patients", tags=["Patients"])


@router.get("", response_model=PatientListResponse)
def list_patients(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Records per page"),
    search: Optional[str] = Query(None, description="Search by name"),
    gender: Optional[str] = Query(None, description="Filter by gender"),
    blood_type: Optional[str] = Query(None, description="Filter by blood type"),
    sort_by: str = Query("name", description="Sort field"),
    sort_order: str = Query("asc", pattern="^(asc|desc)$"),
    db: Session = Depends(get_db),
):
    repo = PatientRepository(db)
    total, items = repo.list_patients(
        page=page,
        page_size=page_size,
        search=search,
        gender=gender,
        blood_type=blood_type,
        sort_by=sort_by,
        sort_order=sort_order,
    )
    return PatientListResponse(
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
        items=items,
    )


@router.get("/{patient_id}", response_model=PatientDetail)
def get_patient(patient_id: int, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    patient = repo.get_patient_by_id(patient_id)
    if not patient:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")

    completeness = repo.compute_data_completeness(patient)
    encounters_out = [EncounterOut.from_orm_encounter(e) for e in patient.encounters]
    from app.schemas.schemas import ObservationOut
    obs_out = [ObservationOut.model_validate(o) for o in patient.observations]

    return PatientDetail(
        patient_id=patient.patient_id,
        name=patient.name,
        age=patient.age,
        gender=patient.gender,
        blood_type=patient.blood_type,
        created_at=patient.created_at,
        updated_at=patient.updated_at,
        encounters=encounters_out,
        observations=obs_out,
        data_completeness=completeness,
    )


@router.get("/{patient_id}/encounters", response_model=list[EncounterOut])
def get_patient_encounters(patient_id: int, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    # verify patient exists
    if not db.query(__import__("app.models.models", fromlist=["Patient"]).Patient).filter_by(patient_id=patient_id).first():
        raise HTTPException(status_code=404, detail="Patient not found")
    encounters = repo.get_patient_encounters(patient_id)
    return [EncounterOut.from_orm_encounter(e) for e in encounters]


@router.get("/{patient_id}/timeline", response_model=list[TimelineEvent])
def get_patient_timeline(patient_id: int, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    encounters = repo.get_patient_encounters(patient_id)
    if not encounters and not db.query(__import__("app.models.models", fromlist=["Patient"]).Patient).filter_by(patient_id=patient_id).first():
        raise HTTPException(status_code=404, detail="Patient not found")

    events = []
    for enc in encounters:
        if enc.admission_date:
            conds = [ec.condition.condition_name for ec in enc.encounter_conditions]
            meds = [em.medication.medication_name for em in enc.encounter_medications]
            events.append(TimelineEvent(
                event_date=enc.admission_date,
                event_type="admission",
                title=f"{enc.admission_type} Admission",
                description=(
                    f"Admitted to {enc.hospital.hospital_name if enc.hospital else 'unknown hospital'}. "
                    f"Conditions: {', '.join(conds) or 'none recorded'}. "
                    f"Medications: {', '.join(meds) or 'none recorded'}."
                ),
                encounter_id=enc.encounter_id,
                metadata={
                    "hospital": enc.hospital.hospital_name if enc.hospital else None,
                    "doctor": enc.doctor.doctor_name if enc.doctor else None,
                    "billing": str(enc.billing_amount) if enc.billing_amount else None,
                    "test_results": enc.test_results,
                },
            ))
        if enc.discharge_date:
            events.append(TimelineEvent(
                event_date=enc.discharge_date,
                event_type="discharge",
                title="Discharge",
                description=f"Discharged from {enc.hospital.hospital_name if enc.hospital else 'hospital'}.",
                encounter_id=enc.encounter_id,
                metadata={},
            ))

    events.sort(key=lambda e: e.event_date, reverse=True)
    return events


@router.get("/{patient_id}/summary")
def get_patient_summary(patient_id: int, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    ctx = repo.get_patient_context_for_ai(patient_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Patient not found")
    return ctx


@router.post("/{patient_id}/ask", response_model=AskResponse)
async def ask_patient_question(
    patient_id: int,
    request: AskRequest,
    db: Session = Depends(get_db),
):
    repo = PatientRepository(db)
    ctx = repo.get_patient_context_for_ai(patient_id)
    if not ctx:
        raise HTTPException(status_code=404, detail="Patient not found")

    return await answer_patient_question(
        question=request.question,
        patient_context=ctx,
    )


@router.post("", response_model=PatientSummary, status_code=status.HTTP_201_CREATED)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    patient = repo.create_patient(payload)
    return PatientSummary(
        patient_id=patient.patient_id,
        name=patient.name,
        age=patient.age,
        gender=patient.gender,
        blood_type=patient.blood_type,
        total_encounters=0,
        last_admission=None,
    )


@router.patch("/{patient_id}", response_model=PatientSummary)
def update_patient(patient_id: int, payload: PatientUpdate, db: Session = Depends(get_db)):
    repo = PatientRepository(db)
    patient = repo.update_patient(patient_id, payload)
    if not patient:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")
    return PatientSummary(
        patient_id=patient.patient_id,
        name=patient.name,
        age=patient.age,
        gender=patient.gender,
        blood_type=patient.blood_type,
        total_encounters=len(patient.encounters),
        last_admission=max(
            (e.admission_date for e in patient.encounters if e.admission_date),
            default=None,
        ),
    )


@router.post("/{patient_id}/encounters", response_model=EncounterOut, status_code=status.HTTP_201_CREATED)
def create_patient_encounter(
    patient_id: int,
    payload: EncounterCreate,
    db: Session = Depends(get_db),
):
    if payload.admission_date and payload.discharge_date and payload.discharge_date < payload.admission_date:
        raise HTTPException(status_code=400, detail="discharge_date cannot precede admission_date")
    repo = PatientRepository(db)
    encounter = repo.create_encounter(patient_id, payload)
    if not encounter:
        raise HTTPException(status_code=404, detail=f"Patient {patient_id} not found")
    return EncounterOut.from_orm_encounter(encounter)


@router.patch("/encounters/{encounter_id}", response_model=EncounterOut)
def update_encounter(
    encounter_id: int,
    payload: EncounterUpdate,
    db: Session = Depends(get_db),
):
    repo = PatientRepository(db)
    encounter = repo.update_encounter(encounter_id, payload)
    if not encounter:
        raise HTTPException(status_code=404, detail=f"Encounter {encounter_id} not found")
    return EncounterOut.from_orm_encounter(encounter)
