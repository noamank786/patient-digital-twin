"""Tests for audit logging, materialized view dashboard, AI grounding, and missing-data handling."""
import json
import pytest

from app.models.models import AuditLog, Patient
from app.repositories.patient_repository import PatientRepository
from app.schemas.schemas import PatientCreate, PatientUpdate, EncounterCreate, EncounterUpdate
from app.services.import_service import execute_import


def test_import_writes_audit_logs(db):
    csv_content = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Audit Patient,44,Female,A+,Diabetes,2023-05-10,Dr. Audit,Audit General,Blue Cross,8800.00,204,Urgent,2023-05-14,Metformin,Normal
"""
    res = execute_import(db, csv_content, "audit_test.csv")
    assert res.records_imported == 1

    batch_logs = (
        db.query(AuditLog)
        .filter_by(entity_type="import_batch", entity_id=str(res.batch_id))
        .all()
    )
    assert len(batch_logs) == 1
    assert batch_logs[0].action == "import"

    patient_logs = db.query(AuditLog).filter_by(entity_type="patient", action="create").all()
    encounter_logs = db.query(AuditLog).filter_by(entity_type="encounter", action="create").all()
    assert len(patient_logs) >= 1
    assert len(encounter_logs) >= 1

    # Ensure PHI (patient name) is not leaked into audit metadata_json
    for log in patient_logs:
        assert "Audit Patient" not in (log.metadata_json or "")


def test_patient_and_encounter_changes_write_audit_logs(client, db):
    # Create patient via API
    p_resp = client.post(
        "/api/patients",
        json={"name": "Audited Twin", "age": 39, "gender": "Male", "blood_type": "O-"},
    )
    assert p_resp.status_code == 201
    pid = p_resp.json()["patient_id"]

    # Update patient via API
    u_resp = client.patch(f"/api/patients/{pid}", json={"age": 40})
    assert u_resp.status_code == 200

    # Create encounter via API
    e_resp = client.post(
        f"/api/patients/{pid}/encounters",
        json={
            "admission_date": "2024-02-01",
            "discharge_date": "2024-02-05",
            "admission_type": "Emergency",
            "hospital_name": "Audit Care Hospital",
            "doctor_name": "Dr. Tracer",
            "condition_name": "Hypertension",
            "medication_name": "Lisinopril",
            "billing_amount": "5400.00",
            "test_results": "Abnormal",
        },
    )
    assert e_resp.status_code == 201
    eid = e_resp.json()["encounter_id"]

    # Update encounter via API
    eu_resp = client.patch(
        f"/api/patients/encounters/{eid}",
        json={"room_number": "512"},
    )
    assert eu_resp.status_code == 200

    # Verify audit_logs via API and ORM
    logs_resp = client.get("/api/audit-logs?limit=50")
    assert logs_resp.status_code == 200
    logs = logs_resp.json()

    assert any(l["entity_type"] == "patient" and l["entity_id"] == str(pid) and l["action"] == "create" for l in logs)
    assert any(l["entity_type"] == "patient" and l["entity_id"] == str(pid) and l["action"] == "update" for l in logs)
    assert any(l["entity_type"] == "encounter" and l["entity_id"] == str(eid) and l["action"] == "create" for l in logs)
    assert any(l["entity_type"] == "encounter" and l["entity_id"] == str(eid) and l["action"] == "update" for l in logs)


def test_materialized_dashboard_and_refresh_api(client, db):
    r1 = client.get("/api/analytics/materialized-dashboard")
    assert r1.status_code == 200
    d1 = r1.json()
    assert "total_patients" in d1
    assert "refreshed_at" in d1

    r2 = client.post("/api/analytics/refresh-materialized-view")
    assert r2.status_code == 200
    d2 = r2.json()
    assert "total_encounters" in d2

    mv_log = db.query(AuditLog).filter_by(
        entity_type="materialized_view", action="refresh"
    ).first()
    assert mv_log is not None


def test_ai_grounding_and_no_fabrication(client, db, monkeypatch):
    import app.services.ai_service as ai_svc

    async def no_llm(*args, **kwargs):
        return None

    monkeypatch.setattr(ai_svc, "_ask_ollama", no_llm)
    monkeypatch.setattr(ai_svc, "_ask_openai", no_llm)

    repo = PatientRepository(db)
    p = repo.create_patient(PatientCreate(name="Grounded Patient", age=52, gender="Female", blood_type="B+"))
    enc = repo.create_encounter(
        p.patient_id,
        EncounterCreate(
            admission_date="2024-01-10",
            discharge_date="2024-01-14",
            admission_type="Urgent",
            hospital_name="Mercy Grounded Clinic",
            doctor_name="Dr. Fact",
            condition_name="Asthma",
            medication_name="Albuterol",
            test_results="Normal",
        ),
    )

    # 1. Summary grounded in real PostgreSQL/DB records
    r_sum = client.post(
        f"/api/patients/{p.patient_id}/ask",
        json={"question": "Summarize this patient's medical history"},
    )
    assert r_sum.status_code == 200
    body = r_sum.json()
    assert body["provider"] == "rule_based"
    assert "Asthma" in body["answer"]
    assert "Albuterol" in body["answer"]
    assert "Mercy Grounded Clinic" in body["answer"]
    assert enc.encounter_id in body["referenced_encounters"]
    assert f"PostgreSQL patient_id={p.patient_id}" in body["data_sources"]
    assert "Academic prototype" in body["disclaimer"]

    # 2. Unsupported clinical vitals/labs -> refuses to fabricate
    r_bp = client.post(
        f"/api/patients/{p.patient_id}/ask",
        json={"question": "What is the patient's blood pressure and HbA1c trend?"},
    )
    assert r_bp.status_code == 200
    ans_bp = r_bp.json()["answer"].lower()
    assert "not available" in ans_bp
    assert "vital signs" in ans_bp


def test_ai_missing_data_handling(client, db, monkeypatch):
    import app.services.ai_service as ai_svc

    async def no_llm(*args, **kwargs):
        return None

    monkeypatch.setattr(ai_svc, "_ask_ollama", no_llm)
    monkeypatch.setattr(ai_svc, "_ask_openai", no_llm)

    repo = PatientRepository(db)
    # Create patient with missing age, missing blood_type, zero encounters, zero observations
    p = repo.create_patient(PatientCreate(name="Sparse Patient", age=None, gender="Unknown", blood_type=None))

    detail_resp = client.get(f"/api/patients/{p.patient_id}")
    assert detail_resp.status_code == 200
    comp = detail_resp.json()["data_completeness"]
    assert comp["fields"]["age"] is False
    assert comp["fields"]["blood_type"] is False
    assert comp["fields"]["has_encounters"] is False
    assert comp["fields"]["has_observations"] is False
    assert comp["score"] < 50.0

    ask_resp = client.post(
        f"/api/patients/{p.patient_id}/ask",
        json={"question": "What data is missing from this profile?"},
    )
    assert ask_resp.status_code == 200
    ans = ask_resp.json()["answer"].lower()
    assert "age" in ans
    assert "blood type" in ans
    assert "observations" in ans

    # Missing patient returns 404
    missing_resp = client.post(
        "/api/patients/999999/ask",
        json={"question": "Summarize history"},
    )
    assert missing_resp.status_code == 404
