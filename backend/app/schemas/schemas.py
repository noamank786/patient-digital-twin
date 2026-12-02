"""Pydantic schemas for API request/response validation."""
from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


# ─────────────────────────────────────────────────────────────
# Shared base
# ─────────────────────────────────────────────────────────────

class OrmBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ─────────────────────────────────────────────────────────────
# Condition / Medication (lookup)
# ─────────────────────────────────────────────────────────────

class ConditionOut(OrmBase):
    condition_id: int
    condition_name: str


class MedicationOut(OrmBase):
    medication_id: int
    medication_name: str


# ─────────────────────────────────────────────────────────────
# Hospital / Doctor
# ─────────────────────────────────────────────────────────────

class HospitalOut(OrmBase):
    hospital_id: int
    hospital_name: str


class DoctorOut(OrmBase):
    doctor_id: int
    doctor_name: str


# ─────────────────────────────────────────────────────────────
# Observation
# ─────────────────────────────────────────────────────────────

class ObservationOut(OrmBase):
    observation_id: int
    observation_type: str
    value: str
    unit: Optional[str]
    recorded_at: datetime
    source: str
    notes: Optional[str]


# ─────────────────────────────────────────────────────────────
# Encounter
# ─────────────────────────────────────────────────────────────

class EncounterOut(OrmBase):
    encounter_id: int
    admission_date: Optional[date]
    discharge_date: Optional[date]
    admission_type: str
    room_number: Optional[str]
    insurance_provider: Optional[str]
    billing_amount: Optional[Decimal]
    test_results: Optional[str]
    hospital: Optional[HospitalOut]
    doctor: Optional[DoctorOut]
    conditions: List[str] = Field(default_factory=list)
    medications: List[str] = Field(default_factory=list)

    @classmethod
    def from_orm_encounter(cls, enc) -> "EncounterOut":
        return cls(
            encounter_id=enc.encounter_id,
            admission_date=enc.admission_date,
            discharge_date=enc.discharge_date,
            admission_type=enc.admission_type,
            room_number=enc.room_number,
            insurance_provider=enc.insurance_provider,
            billing_amount=enc.billing_amount,
            test_results=enc.test_results,
            hospital=HospitalOut.model_validate(enc.hospital) if enc.hospital else None,
            doctor=DoctorOut.model_validate(enc.doctor) if enc.doctor else None,
            conditions=[ec.condition.condition_name for ec in enc.encounter_conditions],
            medications=[em.medication.medication_name for em in enc.encounter_medications],
        )


# ─────────────────────────────────────────────────────────────
# Patient
# ─────────────────────────────────────────────────────────────

class PatientSummary(OrmBase):
    patient_id: int
    name: str
    age: Optional[int]
    gender: Optional[str]
    blood_type: Optional[str]
    total_encounters: int = 0
    last_admission: Optional[date] = None


class PatientDetail(OrmBase):
    patient_id: int
    name: str
    age: Optional[int]
    gender: Optional[str]
    blood_type: Optional[str]
    created_at: datetime
    updated_at: datetime
    encounters: List[EncounterOut] = Field(default_factory=list)
    observations: List[ObservationOut] = Field(default_factory=list)
    data_completeness: dict = Field(default_factory=dict)


class PatientCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=255)
    age: Optional[int] = Field(None, ge=0, le=150)
    gender: str = Field("Unknown", pattern="^(Male|Female|Other|Unknown)$")
    blood_type: Optional[str] = Field(None, max_length=10)


class PatientUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    age: Optional[int] = Field(None, ge=0, le=150)
    gender: Optional[str] = Field(None, pattern="^(Male|Female|Other|Unknown)$")
    blood_type: Optional[str] = Field(None, max_length=10)


class EncounterCreate(BaseModel):
    admission_date: Optional[date] = None
    discharge_date: Optional[date] = None
    admission_type: str = Field("Unknown", pattern="^(Elective|Emergency|Urgent|Unknown)$")
    room_number: Optional[str] = Field(None, max_length=20)
    insurance_provider: Optional[str] = Field(None, max_length=255)
    billing_amount: Optional[Decimal] = Field(None, ge=0)
    test_results: Optional[str] = Field(None, max_length=50)
    hospital_name: Optional[str] = Field(None, max_length=255)
    doctor_name: Optional[str] = Field(None, max_length=255)
    condition_name: Optional[str] = Field(None, max_length=255)
    medication_name: Optional[str] = Field(None, max_length=255)


class EncounterUpdate(BaseModel):
    admission_date: Optional[date] = None
    discharge_date: Optional[date] = None
    admission_type: Optional[str] = Field(None, pattern="^(Elective|Emergency|Urgent|Unknown)$")
    room_number: Optional[str] = Field(None, max_length=20)
    insurance_provider: Optional[str] = Field(None, max_length=255)
    billing_amount: Optional[Decimal] = Field(None, ge=0)
    test_results: Optional[str] = Field(None, max_length=50)


class PatientListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    pages: int
    items: List[PatientSummary]


# ─────────────────────────────────────────────────────────────
# Timeline
# ─────────────────────────────────────────────────────────────

class TimelineEvent(BaseModel):
    event_date: date
    event_type: str
    title: str
    description: str
    encounter_id: Optional[int] = None
    metadata: dict = Field(default_factory=dict)


# ─────────────────────────────────────────────────────────────
# Dashboard
# ─────────────────────────────────────────────────────────────

class DashboardStats(BaseModel):
    total_patients: int
    total_encounters: int
    total_conditions: int
    total_hospitals: int
    total_doctors: int
    last_import_at: Optional[datetime]
    last_import_status: Optional[str]
    recent_admissions: List[dict]
    admission_type_counts: dict = Field(default_factory=dict)


class MaterializedDashboardStats(BaseModel):
    source_view: str = "mv_dashboard_analytics"
    total_patients: int
    total_encounters: int
    total_conditions: int
    total_hospitals: int
    total_doctors: int
    emergency_encounters: int
    urgent_encounters: int
    elective_encounters: int
    unknown_encounters: int
    avg_billing_amount: Optional[float] = None
    total_billing_amount: Optional[float] = None
    refreshed_at: datetime


class AuditLogOut(OrmBase):
    audit_id: int
    actor: str
    action: str
    entity_type: str
    entity_id: Optional[str]
    timestamp: datetime
    metadata_json: Optional[str]


# ─────────────────────────────────────────────────────────────
# Analytics
# ─────────────────────────────────────────────────────────────

class AdmissionMonthly(BaseModel):
    month: str
    admissions: int
    avg_billing: Optional[float]
    emergency_count: int


class ConditionFrequency(BaseModel):
    condition_name: str
    encounter_count: int
    patient_count: int


class QueryPerformance(BaseModel):
    query_name: str
    description: str
    execution_time_ms: float
    rows_returned: int
    plan_summary: str
    has_index: bool


# ─────────────────────────────────────────────────────────────
# Import
# ─────────────────────────────────────────────────────────────

class ImportPreviewRow(BaseModel):
    row_number: int
    status: str  # "valid" | "warning" | "rejected"
    data: dict
    issues: List[str] = Field(default_factory=list)


class ImportPreviewResponse(BaseModel):
    total_rows: int
    valid_rows: int
    warning_rows: int
    rejected_rows: int
    columns_found: List[str]
    missing_required_columns: List[str]
    preview_rows: List[ImportPreviewRow]
    is_sample_data: bool


class ImportExecuteResponse(BaseModel):
    batch_id: int
    filename: str
    records_processed: int
    records_imported: int
    records_rejected: int
    status: str
    duration_seconds: float
    rejected_rows: List[dict] = Field(default_factory=list)


class ImportBatchOut(OrmBase):
    batch_id: int
    filename: str
    import_started_at: datetime
    import_completed_at: Optional[datetime]
    records_processed: int
    records_imported: int
    records_rejected: int
    status: str
    is_sample: bool


# ─────────────────────────────────────────────────────────────
# AI Assistant
# ─────────────────────────────────────────────────────────────

class AskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=1000)


class AskResponse(BaseModel):
    question: str
    answer: str
    provider: str  # "ollama" | "openai" | "rule_based"
    referenced_encounters: List[int] = Field(default_factory=list)
    disclaimer: str = (
        "⚠️ This is an academic prototype. "
        "Do not use for clinical decisions or medical advice."
    )
    data_sources: List[str] = Field(default_factory=list)
