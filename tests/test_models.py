"""Database model tests for Smart Prescription OCR."""

import pytest
from datetime import datetime, timezone

from models.database import (
    Prescription, MedicationEntry, DoctorInfo, PatientInfo, AuditLog,
)


class TestPrescriptionModel:
    """Tests for the Prescription model."""

    def test_create_prescription(self, db_session):
        p = Prescription(
            raw_text="Test prescription text",
            status="draft",
            overall_confidence=0.75,
        )
        db_session.add(p)
        db_session.commit()
        assert p.id is not None
        assert p.status == "draft"
        assert p.overall_confidence == 0.75

    def test_prescription_defaults(self, db_session):
        p = Prescription(raw_text="Test")
        db_session.add(p)
        db_session.commit()
        assert p.status == "draft"
        assert p.overall_confidence == 0.0
        assert p.created_at is not None

    def test_prescription_relationships(self, db_session):
        p = Prescription(raw_text="Test")
        db_session.add(p)
        db_session.flush()

        med = MedicationEntry(
            prescription_id=p.id, drug_name="TestDrug", confidence=0.9
        )
        doc = DoctorInfo(prescription_id=p.id, name="Dr. Test")
        pat = PatientInfo(prescription_id=p.id, name="Patient Test")
        db_session.add_all([med, doc, pat])
        db_session.commit()

        db_session.refresh(p)
        assert len(p.medications) == 1
        assert p.doctor_info is not None
        assert p.patient_info is not None


class TestMedicationEntryModel:
    """Tests for the MedicationEntry model."""

    def test_create_medication(self, db_session):
        p = Prescription(raw_text="Test")
        db_session.add(p)
        db_session.flush()

        med = MedicationEntry(
            prescription_id=p.id,
            drug_name="Amoxicillin",
            strength="500",
            strength_unit="mg",
            route="Oral",
            route_code="PO",
            frequency="Three times daily",
            frequency_code="TID",
            duration="7 days",
            confidence=0.95,
            is_recognized=True,
        )
        db_session.add(med)
        db_session.commit()
        assert med.id is not None
        assert med.drug_name == "Amoxicillin"
        assert med.is_recognized is True


class TestAuditLogModel:
    """Tests for the AuditLog model."""

    def test_create_audit_log(self, db_session):
        p = Prescription(raw_text="Test")
        db_session.add(p)
        db_session.flush()

        log = AuditLog(
            prescription_id=p.id,
            action="prescription_uploaded",
            details="Test upload",
        )
        db_session.add(log)
        db_session.commit()
        assert log.id is not None
        assert log.action == "prescription_uploaded"
        assert log.created_at is not None
