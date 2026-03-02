"""Service layer tests for Smart Prescription OCR."""

import pytest

from services.text_parser import TextParser
from services.medication_parser import MedicationParser


class TestTextParser:
    """Tests for the TextParser service."""

    def test_parse_full_prescription(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert result.doctor.name is not None and len(result.doctor.name) > 0
        assert result.patient.name is not None and len(result.patient.name) > 0
        assert len(result.medication_lines) > 0

    def test_parse_extracts_doctor_name(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert "Johnson" in result.doctor.name or "Sarah" in result.doctor.name

    def test_parse_extracts_patient_info(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert result.patient.age == 62
        assert result.patient.gender in ("Male", "male", "M")

    def test_parse_extracts_license(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert result.doctor.license_number == "MD-98765"

    def test_parse_empty_text(self):
        parser = TextParser()
        result = parser.parse("")
        assert len(result.warnings) > 0

    def test_parse_allergies(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert result.patient.allergies is not None
        assert len(result.patient.allergies) > 0

    def test_doctor_confidence_score(self, sample_prescription_text):
        parser = TextParser()
        result = parser.parse(sample_prescription_text)
        assert result.doctor.confidence > 0


class TestMedicationParser:
    """Tests for the MedicationParser service."""

    def test_parse_simple_medication(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        result = parser.parse_line("Amoxicillin 500mg PO TID for 7 days")
        assert result.drug_name == "Amoxicillin"
        assert result.strength == "500"
        assert result.strength_unit == "mg"
        assert result.frequency_code == "TID"
        assert result.route_code == "PO"
        assert result.is_recognized is True
        assert result.confidence >= 0.85

    def test_parse_recognizes_dictionary_drug(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        result = parser.parse_line("Lisinopril 10mg daily")
        assert result.is_recognized is True
        assert result.category == "Antihypertensives"

    def test_parse_unrecognized_drug(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        result = parser.parse_line("Xyzabaflam 100mg BID")
        assert result.is_recognized is False
        assert result.confidence < 0.85

    def test_parse_frequency_codes(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        cases = [
            ("Aspirin 81mg QD", "QD"),
            ("Metformin 500mg BID", "BID"),
            ("Amoxicillin 250mg TID", "TID"),
            ("Omeprazole 20mg QHS", "QHS"),
            ("Ibuprofen 400mg PRN", "PRN"),
        ]
        for line, expected_code in cases:
            result = parser.parse_line(line)
            assert result.frequency_code == expected_code, (
                f"Expected {expected_code} for '{line}', got {result.frequency_code}"
            )

    def test_parse_duration(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        result = parser.parse_line("Amoxicillin 500mg TID for 7 days")
        assert result.duration == "7 days"

    def test_parse_multiple_lines(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        lines = [
            "Amoxicillin 500mg TID for 7 days",
            "Ibuprofen 400mg BID PRN",
        ]
        results = parser.parse_lines(lines)
        assert len(results) == 2

    def test_confidence_scoring(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        # Well-formed line with recognized drug
        high = parser.parse_line("Amoxicillin 500mg PO TID for 7 days")
        # Unrecognized drug, minimal info
        low = parser.parse_line("SomeUnknownDrug")
        assert high.confidence > low.confidence

    def test_dictionary_size(self, drug_dictionary_path):
        parser = MedicationParser(dictionary_path=drug_dictionary_path)
        assert parser.dictionary_size >= 5
