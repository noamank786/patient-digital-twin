"""Tests for API endpoints."""
import pytest


def test_health_check(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_patients_list_empty(client):
    resp = client.get("/api/patients")
    assert resp.status_code == 200
    data = resp.json()
    assert "items" in data
    assert "total" in data


def test_patients_list_pagination(client):
    resp = client.get("/api/patients?page=1&page_size=5")
    assert resp.status_code == 200
    data = resp.json()
    assert data["page_size"] == 5


def test_patient_not_found(client):
    resp = client.get("/api/patients/99999")
    assert resp.status_code == 404


def test_dashboard_stats(client):
    resp = client.get("/api/dashboard/stats")
    assert resp.status_code == 200
    data = resp.json()
    assert "total_patients" in data
    assert "total_encounters" in data


def test_import_preview_valid_csv(client):
    csv_content = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Alice API,45,Female,A+,Hypertension,2023-01-15,Dr. Smith,Test Hospital,Blue Cross,12345.50,101,Elective,2023-01-22,Lisinopril,Normal
"""
    resp = client.post(
        "/api/import/preview",
        files={"file": ("test.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_rows"] == 1
    assert "Name" in data["columns_found"]


def test_import_preview_rejects_non_csv(client):
    resp = client.post(
        "/api/import/preview",
        files={"file": ("test.txt", b"some text", "text/plain")},
    )
    assert resp.status_code == 400


def test_import_execute_and_patient_appears(client):
    csv_content = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
Zelda ApiTest,33,Female,AB+,Asthma,2023-06-01,Dr. Wilson,API Hospital,Medicare,9999.00,301,Elective,2023-06-05,Albuterol,Normal
"""
    # Import
    resp = client.post(
        "/api/import/execute",
        files={"file": ("api_test.csv", csv_content, "text/csv")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["records_imported"] == 1

    # Patient should now appear in list
    resp2 = client.get("/api/patients?search=Zelda")
    assert resp2.status_code == 200
    items = resp2.json()["items"]
    assert any(p["name"] == "Zelda ApiTest" for p in items)


@pytest.mark.xfail(reason="Uses PostgreSQL-specific SQL (DATE_TRUNC, ::numeric) — run against real PostgreSQL")
def test_analytics_admissions(client):
    resp = client.get("/api/analytics/admissions")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.xfail(reason="Uses PostgreSQL-specific SQL — run against real PostgreSQL")
def test_analytics_conditions(client):
    resp = client.get("/api/analytics/conditions")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_import_history(client):
    resp = client.get("/api/import/history")
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


def test_rejected_rows_download_endpoint(client):
    csv_with_rejected = b"""Name,Age,Gender,Blood Type,Medical Condition,Date of Admission,Doctor,Hospital,Insurance Provider,Billing Amount,Room Number,Admission Type,Discharge Date,Medication,Test Results
,45,Female,A+,Hypertension,2023-01-15,Dr. Smith,Test Hospital,Blue Cross,12345.50,101,Elective,2023-01-22,Lisinopril,Normal
Valid DownloadPatient,30,Male,B+,Asthma,2023-02-01,Dr. Lee,City Hospital,Aetna,2000.00,10,Elective,2023-02-03,Albuterol,Normal
"""
    exec_resp = client.post(
        "/api/import/execute",
        files={"file": ("reject_dl.csv", csv_with_rejected, "text/csv")},
    )
    assert exec_resp.status_code == 200
    batch_id = exec_resp.json()["batch_id"]
    assert exec_resp.json()["records_rejected"] == 1

    dl_json = client.get(f"/api/import/history/{batch_id}/rejected?format=json")
    assert dl_json.status_code == 200
    payload = dl_json.json()
    assert payload["records_rejected"] == 1
    assert len(payload["rejected_rows"]) == 1
    assert "Missing Name" in payload["rejected_rows"][0]["reason"]

    dl_csv = client.get(f"/api/import/history/{batch_id}/rejected?format=csv")
    assert dl_csv.status_code == 200
    assert "Missing Name" in dl_csv.text


def test_upload_size_limit_enforced(client, monkeypatch):
    import app.api.routes.imports as imports_route
    monkeypatch.setattr(imports_route, "MAX_BYTES", 32)
    oversized = b"Name,Age,Gender,Date of Admission\nToo Big Person,30,Male,2023-01-01\n"
    resp = client.post(
        "/api/import/preview",
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert resp.status_code == 413

    resp_exec = client.post(
        "/api/import/execute",
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert resp_exec.status_code == 413
