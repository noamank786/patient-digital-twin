"""Tests for CSV import service."""
import io
import pytest

from app.services.import_service import preview_csv, execute_import


VALID_CSV = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Alice Test,45,Female,A+,Hypertension,2023-01-15,Dr. Smith,Test Hospital,Blue Cross,12345.50,101,Elective,2023-01-22,Lisinopril,Normal
Bob Test,62,Male,O-,Diabetes,2023-02-01,Dr. Jones,Test Hospital,Aetna,23456.75,205,Emergency,2023-02-10,Metformin,Abnormal
"""

MISSING_NAME_CSV = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
,45,Female,A+,Hypertension,2023-01-15,Dr. Smith,Test Hospital,Blue Cross,12345.50,101,Elective,2023-01-22,Lisinopril,Normal
"""

BAD_DATE_CSV = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Alice Test,45,Female,A+,Hypertension,not-a-date,Dr. Smith,Test Hospital,Blue Cross,12345.50,101,Elective,2023-01-22,Lisinopril,Normal
"""


def test_preview_valid_csv():
    result = preview_csv(VALID_CSV, "test.csv")
    assert result.total_rows == 2
    assert result.rejected_rows == 0
    assert "Name" in result.columns_found


def test_preview_missing_name_flagged():
    result = preview_csv(MISSING_NAME_CSV, "test.csv")
    assert result.rejected_rows >= 1


def test_preview_bad_date_flagged():
    result = preview_csv(BAD_DATE_CSV, "test.csv")
    assert result.warning_rows >= 1 or result.rejected_rows >= 1


def test_import_executes_without_duplicates(db):
    result1 = execute_import(db, VALID_CSV, "test_import.csv")
    assert result1.records_imported == 2

    # Import same data again – should produce 0 new records
    result2 = execute_import(db, VALID_CSV, "test_import.csv")
    assert result2.records_imported == 0


def test_import_creates_patients(db):
    execute_import(db, VALID_CSV, "test_import2.csv")
    from app.models.models import Patient
    patients = db.query(Patient).filter(Patient.name.in_(["Alice Test", "Bob Test"])).all()
    assert len(patients) == 2


def test_import_creates_encounters(db):
    execute_import(db, VALID_CSV, "test_import3.csv")
    from app.models.models import Patient, Encounter
    alice = db.query(Patient).filter_by(name="Alice Test").first()
    if alice:
        encs = db.query(Encounter).filter_by(patient_id=alice.patient_id).all()
        assert len(encs) >= 1


def test_import_rejected_row_missing_name(db):
    result = execute_import(db, MISSING_NAME_CSV, "test_reject.csv")
    assert result.records_rejected >= 1


def test_import_sample_flag(db):
    result = execute_import(db, VALID_CSV, "sample_test.csv")
    from app.models.models import ImportBatch
    batch = db.query(ImportBatch).filter_by(batch_id=result.batch_id).first()
    assert batch is not None
    assert batch.is_sample is True


def test_intra_csv_duplicate_handling(db):
    dup_csv = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Intra Dup,40,Male,O+,Asthma,2023-03-01,Dr. Who,City Clinic,Aetna,5000.00,12,Elective,2023-03-03,Albuterol,Normal
Intra Dup,40,Male,O+,Asthma,2023-03-01,Dr. Who,City Clinic,Aetna,5000.00,12,Elective,2023-03-03,Albuterol,Normal
"""
    res = execute_import(db, dup_csv, "intra_dup.csv")
    assert res.records_processed == 2
    assert res.records_imported == 1


def test_safe_identity_does_not_merge_by_name_alone(db):
    from app.models.models import Patient, Encounter
    csv_diff_people = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
John Collision,25,Male,O+,Asthma,2023-05-01,Dr. A,Hospital X,Aetna,1000.00,10,Elective,2023-05-02,Albuterol,Normal
John Collision,70,Male,O+,Diabetes,2023-06-01,Dr. B,Hospital Y,Medicare,2000.00,20,Urgent,2023-06-04,Metformin,Abnormal
Sam Incomplete,35,, ,Obesity,2023-07-01,Dr. C,Hospital Z,Cigna,3000.00,30,Elective,2023-07-02,Orlistat,Normal
Sam Incomplete,35,, ,Hypertension,2023-08-01,Dr. D,Hospital Z,Cigna,3200.00,31,Elective,2023-08-03,Lisinopril,Normal
Alice Longitudinal,40,Female,A+,Asthma,2022-03-01,Dr. E,Hospital X,Blue Cross,4000.00,40,Elective,2022-03-05,Albuterol,Normal
Alice Longitudinal,41,Female,A+,Asthma,2023-04-01,Dr. E,Hospital X,Blue Cross,4200.00,41,Elective,2023-04-05,Albuterol,Normal
"""
    res = execute_import(db, csv_diff_people, "identity_safety.csv")
    assert res.records_imported == 6

    johns = db.query(Patient).filter_by(name="John Collision").all()
    assert len(johns) == 2, "Must not merge same-name patients separated by decades of age"

    sams = db.query(Patient).filter_by(name="Sam Incomplete").all()
    assert len(sams) == 2, "Must not auto-merge patients missing gender/blood_type"

    alices = db.query(Patient).filter_by(name="Alice Longitudinal").all()
    assert len(alices) == 1, "Same name/gender/blood_type/birth-year should link to 1 twin"
    alice_encs = db.query(Encounter).filter_by(patient_id=alices[0].patient_id).all()
    assert len(alice_encs) == 2


def test_import_rollback_on_failure(db, monkeypatch):
    from app.models.models import Patient, Encounter, ImportBatch
    import app.services.import_service as svc

    before_patients = db.query(Patient).count()
    before_encounters = db.query(Encounter).count()
    before_batches = db.query(ImportBatch).count()

    def failing_audit(*args, **kwargs):
        raise RuntimeError("Simulated mid-transaction failure")

    monkeypatch.setattr(svc, "record_audit_log", failing_audit)

    rollback_csv = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Rollback Patient,50,Female,AB-,Cancer,2023-09-01,Dr. Fail,Rollback Hosp,Aetna,5555.00,99,Emergency,2023-09-05,Tamoxifen,Abnormal
"""
    with pytest.raises(RuntimeError, match="Simulated mid-transaction failure"):
        execute_import(db, rollback_csv, "rollback_test.csv")

    assert db.query(Patient).count() == before_patients
    assert db.query(Encounter).count() == before_encounters
    assert db.query(ImportBatch).count() == before_batches
