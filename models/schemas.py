"""Pydantic schemas for Smart Prescription OCR API."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ---- Medication -----------------------------------------------------------


class MedicationEntrySchema(BaseModel):
    id: Optional[int] = None
    drug_name: str = ""
    drug_name_matched: Optional[str] = None
    category: Optional[str] = None
    strength: Optional[str] = None
    strength_unit: Optional[str] = None
    route: Optional[str] = None
    route_code: Optional[str] = None
    frequency: Optional[str] = None
    frequency_code: Optional[str] = None
    duration: Optional[str] = None
    quantity: Optional[str] = None
    instructions: Optional[str] = None
    confidence: float = 0.0
    is_recognized: bool = False
    raw_line: Optional[str] = None
    line_number: Optional[int] = None

    class Config:
        from_attributes = True


# ---- Doctor ---------------------------------------------------------------


class DoctorInfoSchema(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    license_number: Optional[str] = None
    specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None
    confidence: float = 0.0

    class Config:
        from_attributes = True


# ---- Patient --------------------------------------------------------------


class PatientInfoSchema(BaseModel):
    id: Optional[int] = None
    name: Optional[str] = None
    age: Optional[int] = None
    gender: Optional[str] = None
    weight: Optional[float] = None
    allergies: Optional[str] = None
    medical_record_number: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    confidence: float = 0.0

    class Config:
        from_attributes = True


# ---- Audit ----------------------------------------------------------------


class AuditLogResponse(BaseModel):
    id: int
    action: str
    details: Optional[str] = None
    field_name: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    performed_by: str = "system"
    created_at: datetime

    class Config:
        from_attributes = True


# ---- Prescription ----------------------------------------------------------


class PrescriptionCreate(BaseModel):
    raw_text: str
    source_filename: Optional[str] = None
    notes: Optional[str] = None


class PrescriptionUpdate(BaseModel):
    status: Optional[str] = None
    notes: Optional[str] = None
    doctor_info: Optional[DoctorInfoSchema] = None
    patient_info: Optional[PatientInfoSchema] = None
    medications: Optional[list[MedicationEntrySchema]] = None
    approved_by: Optional[str] = None


class PrescriptionResponse(BaseModel):
    id: int
    raw_text: str
    source_filename: Optional[str] = None
    status: str = "draft"
    overall_confidence: float = 0.0
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime] = None
    approved_by: Optional[str] = None
    medications: list[MedicationEntrySchema] = Field(default_factory=list)
    doctor_info: Optional[DoctorInfoSchema] = None
    patient_info: Optional[PatientInfoSchema] = None

    class Config:
        from_attributes = True


class PrescriptionListItem(BaseModel):
    id: int
    source_filename: Optional[str] = None
    status: str
    overall_confidence: float
    medication_count: int = 0
    patient_name: Optional[str] = None
    doctor_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---- Parse -----------------------------------------------------------------


class ParseRequest(BaseModel):
    raw_text: str
    source_filename: Optional[str] = None


class ParseResponse(BaseModel):
    prescription_id: int
    status: str = "draft"
    overall_confidence: float = 0.0
    doctor_info: Optional[DoctorInfoSchema] = None
    patient_info: Optional[PatientInfoSchema] = None
    medications: list[MedicationEntrySchema] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    parsing_stats: dict = Field(default_factory=dict)


# ---- Health / Export -------------------------------------------------------


class HealthResponse(BaseModel):
    status: str = "healthy"
    service: str = "Smart Prescription OCR"
    version: str = "1.0.0"
    database: str = "connected"
    drug_dictionary_size: int = 0


class ExportResponse(BaseModel):
    prescription_id: int
    format: str
    data: str
    filename: str
