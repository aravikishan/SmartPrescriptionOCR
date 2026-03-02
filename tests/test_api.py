"""API endpoint tests for Smart Prescription OCR."""

import pytest


class TestParseEndpoint:
    """Tests for POST /api/parse."""

    def test_parse_valid_text(self, client, sample_prescription_text):
        resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        assert resp.status_code == 200
        data = resp.json()
        assert data["prescription_id"] > 0
        assert data["status"] == "draft"
        assert data["overall_confidence"] > 0
        assert len(data["medications"]) > 0

    def test_parse_empty_text(self, client):
        resp = client.post("/api/parse", json={"raw_text": ""})
        assert resp.status_code == 400

    def test_parse_whitespace_only(self, client):
        resp = client.post("/api/parse", json={"raw_text": "   \n  \n  "})
        assert resp.status_code == 400

    def test_parse_minimal_text(self, client, sample_minimal_text):
        resp = client.post("/api/parse", json={"raw_text": sample_minimal_text})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["medications"]) >= 1


class TestUploadEndpoint:
    """Tests for POST /api/upload."""

    def test_upload_text_form(self, client, sample_prescription_text):
        resp = client.post("/api/upload", data={"text": sample_prescription_text})
        assert resp.status_code == 200
        data = resp.json()
        assert data["prescription_id"] > 0

    def test_upload_no_data(self, client):
        resp = client.post("/api/upload")
        assert resp.status_code in (400, 422)


class TestPrescriptionEndpoints:
    """Tests for prescription CRUD endpoints."""

    def test_list_prescriptions(self, client, sample_prescription_text):
        # Create one first
        client.post("/api/parse", json={"raw_text": sample_prescription_text})
        resp = client.get("/api/prescriptions")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) >= 1

    def test_get_prescription_detail(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.get(f"/api/prescriptions/{rx_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["id"] == rx_id
        assert data["doctor_info"] is not None
        assert data["patient_info"] is not None

    def test_get_nonexistent_prescription(self, client):
        resp = client.get("/api/prescriptions/99999")
        assert resp.status_code == 404

    def test_approve_prescription(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.put(f"/api/prescriptions/{rx_id}/approve?action=approve&approved_by=dr_test")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "approved"

    def test_reject_prescription(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.put(f"/api/prescriptions/{rx_id}/approve?action=reject")
        assert resp.status_code == 200
        assert resp.json()["status"] == "rejected"


class TestExportEndpoints:
    """Tests for export endpoints."""

    def test_export_json(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.get(f"/api/export/{rx_id}/json")
        assert resp.status_code == 200
        data = resp.json()
        assert data["format"] == "json"
        assert data["filename"].endswith(".json")

    def test_export_csv(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.get(f"/api/export/{rx_id}/csv")
        assert resp.status_code == 200
        data = resp.json()
        assert data["format"] == "csv"

    def test_export_invalid_format(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.get(f"/api/export/{rx_id}/xml")
        assert resp.status_code == 400


class TestAuditEndpoint:
    """Tests for audit trail."""

    def test_audit_trail_created_on_parse(self, client, sample_prescription_text):
        create_resp = client.post("/api/parse", json={"raw_text": sample_prescription_text})
        rx_id = create_resp.json()["prescription_id"]
        resp = client.get(f"/api/prescriptions/{rx_id}/audit")
        assert resp.status_code == 200
        logs = resp.json()
        assert len(logs) >= 2
        actions = [log["action"] for log in logs]
        assert "prescription_uploaded" in actions
        assert "prescription_parsed" in actions


class TestHealthAndStats:
    """Tests for health and stats endpoints."""

    def test_health_check(self, client):
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "healthy"

    def test_stats(self, client):
        resp = client.get("/api/stats")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_prescriptions" in data
        assert "by_status" in data
