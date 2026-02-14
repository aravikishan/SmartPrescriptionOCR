"""Text parser service -- extracts structured sections from raw prescription text.

Sections extracted:
  - Doctor header (name, license number, specialization, clinic info)
  - Patient information (name, age, gender, weight, allergies)
  - Medications list (individual medication lines)
  - Special notes / instructions
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class ParsedSection:
    """Represents a parsed section of the prescription."""
    content: str = ""
    confidence: float = 0.0
    line_start: int = 0
    line_end: int = 0


@dataclass
class DoctorHeader:
    name: str = ""
    license_number: str = ""
    specialization: str = ""
    clinic_name: str = ""
    clinic_address: str = ""
    phone: str = ""
    email: str = ""
    confidence: float = 0.0


@dataclass
class PatientBlock:
    name: str = ""
    age: int | None = None
    gender: str = ""
    weight: float | None = None
    allergies: str = ""
    medical_record_number: str = ""
    phone: str = ""
    address: str = ""
    confidence: float = 0.0


@dataclass
class ParsedPrescription:
    doctor: DoctorHeader = field(default_factory=DoctorHeader)
    patient: PatientBlock = field(default_factory=PatientBlock)
    medication_lines: list[str] = field(default_factory=list)
    notes: str = ""
    warnings: list[str] = field(default_factory=list)
    raw_text: str = ""


class TextParser:
    """Extracts structured sections from raw prescription text."""

    # ---- Doctor patterns ---------------------------------------------------
    DR_NAME_PATTERNS = [
        re.compile(r"(?:Dr\.?|Doctor)\s+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})", re.IGNORECASE),
        re.compile(r"(?:Physician|Prescriber)[:\s]+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})", re.IGNORECASE),
        re.compile(r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){1,3}),?\s*M\.?D\.?", re.MULTILINE),
        re.compile(r"^([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){1,3}),?\s*D\.?O\.?", re.MULTILINE),
    ]

    LICENSE_PATTERNS = [
        re.compile(r"(?:License|Lic\.?|License\s*(?:No\.?|Number|#))[:\s#]*([A-Z0-9\-]+)", re.IGNORECASE),
        re.compile(r"(?:DEA|NPI|Registration)[:\s#]*([A-Z0-9\-]+)", re.IGNORECASE),
        re.compile(r"(?:PRC|PTR|S2)\s*(?:No\.?|License)?[:\s#]*([A-Z0-9\-]+)", re.IGNORECASE),
    ]

    SPECIALIZATION_PATTERNS = [
        re.compile(r"(?:Specialization|Specialty|Dept\.?|Department)[:\s]+([A-Za-z\s,&]+?)(?:\n|$)", re.IGNORECASE),
        re.compile(r"(?:Board\s+Certified|Fellow)[:\s]+(?:in\s+)?([A-Za-z\s,&]+?)(?:\n|$)", re.IGNORECASE),
    ]

    CLINIC_PATTERNS = [
        re.compile(r"(?:Clinic|Hospital|Medical\s+Center|Health\s+Center)[:\s]+(.+?)(?:\n|$)", re.IGNORECASE),
        re.compile(r"([A-Z][A-Za-z\s&]+(?:Clinic|Hospital|Medical|Health|Center|Pharmacy))\s*(?:\n|$)"),
    ]

    PHONE_PATTERNS = [
        re.compile(r"(?:Phone|Tel\.?|Contact|Mobile|Cell)[:\s]*(\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4})", re.IGNORECASE),
        re.compile(r"(?:Phone|Tel\.?|Contact)[:\s]*(\+?\d[\d\s\-().]{7,18}\d)", re.IGNORECASE),
    ]

    EMAIL_PATTERNS = [
        re.compile(r"(?:Email|E-mail)[:\s]*([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", re.IGNORECASE),
        re.compile(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)"),
    ]

    ADDRESS_PATTERNS = [
        re.compile(r"(?:Address|Location)[:\s]+(.+?)(?:\n|$)", re.IGNORECASE),
        re.compile(r"(\d+\s+[A-Z][a-zA-Z\s]+(?:St\.?|Street|Ave\.?|Avenue|Blvd\.?|Rd\.?|Road|Dr\.?|Drive|Ln\.?|Lane|Way|Ct\.?|Court).*?)(?:\n|$)", re.IGNORECASE),
    ]

    # ---- Patient patterns --------------------------------------------------
    PATIENT_NAME_PATTERNS = [
        re.compile(r"(?:Patient(?:\s+Name)?|Name(?:\s+of\s+Patient)?)[:\s]+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})", re.IGNORECASE),
        re.compile(r"(?:Pt\.?|Px)[:\s]+([A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+){0,3})", re.IGNORECASE),
    ]

    PATIENT_AGE_PATTERNS = [
        re.compile(r"(?:Age|DOB)[:\s]*(\d{1,3})\s*(?:y(?:ears?\.?|r?s?\.?|o)?)?", re.IGNORECASE),
        re.compile(r"(\d{1,3})\s*(?:years?\s+old|y/?o|yrs?\.?\s+old)", re.IGNORECASE),
    ]

    PATIENT_GENDER_PATTERNS = [
        re.compile(r"(?:Gender|Sex)[:\s]*(Male|Female|M|F|Other|Non-binary)", re.IGNORECASE),
        re.compile(r"\b(Male|Female)\b", re.IGNORECASE),
    ]

    PATIENT_WEIGHT_PATTERNS = [
        re.compile(r"(?:Weight|Wt\.?)[:\s]*(\d+(?:\.\d+)?)\s*(?:kg|lbs?|pounds?)?", re.IGNORECASE),
        re.compile(r"(\d+(?:\.\d+)?)\s*(?:kg|kilograms?)\b", re.IGNORECASE),
    ]

    ALLERGY_PATTERNS = [
        re.compile(r"(?:Allerg(?:y|ies)|Known\s+Allergies)[:\s]+(.+?)(?:\n|$)", re.IGNORECASE),
        re.compile(r"(?:NKDA|No\s+Known\s+(?:Drug\s+)?Allergies)", re.IGNORECASE),
    ]

    MRN_PATTERNS = [
        re.compile(r"(?:MRN|Medical\s+Record|Record\s+(?:No\.?|Number|#)|Patient\s+ID|ID\s*#?)[:\s#]*([A-Z0-9\-]+)", re.IGNORECASE),
    ]

    # ---- Medication section markers ----------------------------------------
    MED_SECTION_PATTERNS = [
        re.compile(r"^\s*(?:Rx|Medications?|Prescription|Prescribed|Treatment|Drug\s*Orders?|Meds)[:\s]*$", re.IGNORECASE | re.MULTILINE),
        re.compile(r"^\s*(?:Rx|R/|Rx:)", re.IGNORECASE | re.MULTILINE),
        re.compile(r"^\s*[-=]{3,}\s*(?:Medications?|Rx)\s*[-=]{3,}\s*$", re.IGNORECASE | re.MULTILINE),
    ]

    # ---- Notes section markers ---------------------------------------------
    NOTES_PATTERNS = [
        re.compile(r"(?:Notes?|Special\s+Instructions?|Remarks?|Sig|Additional)[:\s]+(.+?)$", re.IGNORECASE | re.DOTALL),
        re.compile(r"^\s*(?:Notes?|Instructions?|Remarks?)\s*:\s*$", re.IGNORECASE | re.MULTILINE),
    ]

    def parse(self, raw_text: str) -> ParsedPrescription:
        """Parse raw prescription text into structured sections."""
        result = ParsedPrescription(raw_text=raw_text)
        if not raw_text or not raw_text.strip():
            result.warnings.append("Empty prescription text provided")
            return result

        lines = raw_text.strip().split("\n")
        cleaned = raw_text.strip()

        # Extract doctor information
        result.doctor = self._extract_doctor(cleaned)

        # Extract patient information
        result.patient = self._extract_patient(cleaned)

        # Extract medication lines
        result.medication_lines = self._extract_medication_lines(lines)

        # Extract notes
        result.notes = self._extract_notes(cleaned)

        # Add warnings
        if not result.doctor.name:
            result.warnings.append("Could not identify doctor/prescriber name")
        if not result.patient.name:
            result.warnings.append("Could not identify patient name")
        if not result.medication_lines:
            result.warnings.append("No medication lines found")

        return result

    def _extract_doctor(self, text: str) -> DoctorHeader:
        """Extract doctor header information."""
        doctor = DoctorHeader()
        fields_found = 0
        total_fields = 7

        # Name
        for pattern in self.DR_NAME_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.name = match.group(1).strip()
                fields_found += 1
                break

        # License
        for pattern in self.LICENSE_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.license_number = match.group(1).strip()
                fields_found += 1
                break

        # Specialization
        for pattern in self.SPECIALIZATION_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.specialization = match.group(1).strip()
                fields_found += 1
                break

        # Clinic name
        for pattern in self.CLINIC_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.clinic_name = match.group(1).strip()
                fields_found += 1
                break

        # Address
        for pattern in self.ADDRESS_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.clinic_address = match.group(1).strip()
                fields_found += 1
                break

        # Phone
        for pattern in self.PHONE_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.phone = match.group(1).strip()
                fields_found += 1
                break

        # Email
        for pattern in self.EMAIL_PATTERNS:
            match = pattern.search(text)
            if match:
                doctor.email = match.group(1).strip()
                fields_found += 1
                break

        doctor.confidence = round(fields_found / total_fields, 2)
        return doctor

    def _extract_patient(self, text: str) -> PatientBlock:
        """Extract patient information."""
        patient = PatientBlock()
        fields_found = 0
        total_fields = 7

        # Name
        for pattern in self.PATIENT_NAME_PATTERNS:
            match = pattern.search(text)
            if match:
                patient.name = match.group(1).strip()
                fields_found += 1
                break

        # Age
        for pattern in self.PATIENT_AGE_PATTERNS:
            match = pattern.search(text)
            if match:
                try:
                    age_val = int(match.group(1))
                    if 0 < age_val < 150:
                        patient.age = age_val
                        fields_found += 1
                except (ValueError, IndexError):
                    pass
                break

        # Gender
        for pattern in self.PATIENT_GENDER_PATTERNS:
            match = pattern.search(text)
            if match:
                g = match.group(1).strip().upper()
                if g in ("M", "MALE"):
                    patient.gender = "Male"
                elif g in ("F", "FEMALE"):
                    patient.gender = "Female"
                else:
                    patient.gender = match.group(1).strip().title()
                fields_found += 1
                break

        # Weight
        for pattern in self.PATIENT_WEIGHT_PATTERNS:
            match = pattern.search(text)
            if match:
                try:
                    patient.weight = float(match.group(1))
                    fields_found += 1
                except (ValueError, IndexError):
                    pass
                break

        # Allergies
        for pattern in self.ALLERGY_PATTERNS:
            match = pattern.search(text)
            if match:
                if "NKDA" in match.group(0).upper() or "NO KNOWN" in match.group(0).upper():
                    patient.allergies = "NKDA (No Known Drug Allergies)"
                else:
                    patient.allergies = match.group(1).strip()
                fields_found += 1
                break

        # MRN
        for pattern in self.MRN_PATTERNS:
            match = pattern.search(text)
            if match:
                patient.medical_record_number = match.group(1).strip()
                fields_found += 1
                break

        # Phone (patient)
        for pattern in self.PHONE_PATTERNS:
            # Look specifically in patient section context
            patient_section = re.search(
                r"(?:Patient|Pt\.?).*?(?:Phone|Tel\.?|Contact)[:\s]*(\(?\d{3}\)?[\s\-.]?\d{3}[\s\-.]?\d{4})",
                text, re.IGNORECASE | re.DOTALL
            )
            if patient_section:
                patient.phone = patient_section.group(1).strip()
                fields_found += 1
                break

        patient.confidence = round(fields_found / total_fields, 2)
        return patient

    def _extract_medication_lines(self, lines: list[str]) -> list[str]:
        """Extract medication lines from the prescription."""
        med_lines: list[str] = []
        in_med_section = False
        post_rx_marker = False

        # Common medication indicators
        med_line_pattern = re.compile(
            r"^\s*(?:\d+[.)\s]|[-*\u2022]|#\d+)?\s*"
            r"[A-Z][a-zA-Z]+(?:\s+[A-Za-z]*)*"
            r"\s+\d+\s*(?:mg|mcg|ml|g|units?|iu|meq|%)",
            re.IGNORECASE
        )
        numbered_med = re.compile(r"^\s*\d+[.)\s]+\s*[A-Z]", re.IGNORECASE)
        bullet_med = re.compile(r"^\s*[-*\u2022]\s+[A-Z]", re.IGNORECASE)
        rx_marker = re.compile(r"^\s*(?:Rx|R/|Rx:|Medications?:|Prescribed:|Drug\s*Orders?:)", re.IGNORECASE)
        section_end = re.compile(
            r"^\s*(?:Notes?:|Special\s+Instructions?:|Remarks?:|Signature|"
            r"Pharmacist|Dispensed|Refills?|Follow[- ]?up|Next\s+Visit|"
            r"[-=]{5,}|_{5,})",
            re.IGNORECASE
        )

        for i, line in enumerate(lines):
            stripped = line.strip()
            if not stripped:
                if in_med_section and med_lines:
                    # Blank line after meds might end section
                    continue
                continue

            # Check for section end
            if in_med_section and section_end.match(stripped):
                in_med_section = False
                continue

            # Check for Rx marker
            if rx_marker.match(stripped):
                in_med_section = True
                post_rx_marker = True
                # If marker has content on same line after colon
                colon_split = stripped.split(":", 1)
                if len(colon_split) > 1 and colon_split[1].strip():
                    remainder = colon_split[1].strip()
                    if len(remainder) > 5:
                        med_lines.append(remainder)
                continue

            if in_med_section:
                # In medication section, take most non-empty lines
                if len(stripped) > 3 and not stripped.startswith(("#", "//")):
                    med_lines.append(stripped)
                continue

            # Even outside declared section, detect medication-like lines
            if med_line_pattern.match(stripped):
                med_lines.append(stripped)
                in_med_section = True
            elif numbered_med.match(stripped) and any(
                unit in stripped.lower()
                for unit in ["mg", "mcg", "ml", "tab", "cap", "units"]
            ):
                med_lines.append(stripped)
                in_med_section = True
            elif bullet_med.match(stripped) and any(
                unit in stripped.lower()
                for unit in ["mg", "mcg", "ml", "tab", "cap", "units"]
            ):
                med_lines.append(stripped)
                in_med_section = True

        return med_lines

    def _extract_notes(self, text: str) -> str:
        """Extract special notes or instructions."""
        for pattern in self.NOTES_PATTERNS:
            match = pattern.search(text)
            if match:
                notes = match.group(1).strip() if match.lastindex else ""
                # Clean up captured notes
                if notes:
                    # Stop at common next-section markers
                    for marker in ["Signature", "Pharmacist", "Dispensed", "---"]:
                        idx = notes.find(marker)
                        if idx > 0:
                            notes = notes[:idx].strip()
                    return notes
        return ""
