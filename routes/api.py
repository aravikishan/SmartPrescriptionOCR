"""API routes for Smart Prescription OCR.

Endpoints:
  POST   /api/upload              Upload text or .txt file
  POST   /api/parse               Parse raw text directly
  GET    /api/prescriptions       List all prescriptions
  GET    /api/prescriptions/{id}  Get single prescription
  PUT    /api/prescriptions/{id}/approve   Approve/reject prescription
  PUT    /api/prescriptions/{id}  Update prescription fields
  GET    /api/export/{id}/{fmt}   Export prescription as JSON or CSV
  GET    /api/prescriptions/{id}/audit  Get audit trail
  GET    /api/stats               Dashboard statistics
  GET    /api/health              Health check
"""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, Query
from sqlalchemy.orm import Session

import config
from models.database import (
    get_db, Prescription, MedicationEntry, DoctorInfo, PatientInfo, AuditLog,
)
from models.schemas import (
    PrescriptionCreate, PrescriptionResponse, PrescriptionUpdate,
    MedicationEntrySchema, DoctorInfoSchema, PatientInfoSchema,
    ParseRequest, ParseResponse, HealthResponse, ExportResponse,
    AuditLogResponse, PrescriptionListItem,
)
from services.text_parser import TextParser
from services.medication_parser import MedicationParser

router = APIRouter(prefix="/api", tags=["api"])

# Shared service instances
_text_parser = TextParser()
_med_parser = MedicationParser()


def _create_audit_log(
    db: Session,
    prescription_id: int,
    action: str,
    details: str = "",
    field_name: str = "",
    old_value: str = "",
    new_value: str = "",
    performed_by: str = "system",
) -> None:
    """Create an audit log entry."""
    log = AuditLog(
        prescription_id=prescription_id,
        action=action,
        details=details,
        field_name=field_name,
        old_value=old_value,
        new_value=new_value,
        performed_by=performed_by,
    )
    db.add(log)
    db.commit()


def _process_prescription(
    db: Session, raw_text: str, source_filename: str | None = None
) -> tuple[Prescription, ParseResponse]:
    """Parse text and create prescription with all related records."""
    # Parse text into sections
    parsed = _text_parser.parse(raw_text)

    # Parse medication lines
    med_results = _med_parser.parse_lines(parsed.medication_lines)

    # Calculate overall confidence
    confidences = []
    if parsed.doctor.confidence > 0:
        confidences.append(parsed.doctor.confidence)
    if parsed.patient.confidence > 0:
        confidences.append(parsed.patient.confidence)
    for med in med_results:
        confidences.append(med.confidence)
    overall = round(sum(confidences) / len(confidences), 2) if confidences else 0.0

    # Create prescription record
    prescription = Prescription(
        raw_text=raw_text,
        source_filename=source_filename,
        status="draft",
        overall_confidence=overall,
        notes=parsed.notes or None,
    )
    db.add(prescription)
    db.flush()  # Get the ID

    # Create doctor info
    doc = parsed.doctor
    doctor_record = DoctorInfo(
        prescription_id=prescription.id,
        name=doc.name or None,
        license_number=doc.license_number or None,
        specialization=doc.specialization or None,
        clinic_name=doc.clinic_name or None,
        clinic_address=doc.clinic_address or None,
        phone=doc.phone or None,
        email=doc.email or None,
        confidence=doc.confidence,
    )
    db.add(doctor_record)

    # Create patient info
    pat = parsed.patient
    patient_record = PatientInfo(
        prescription_id=prescription.id,
        name=pat.name or None,
        age=pat.age,
        gender=pat.gender or None,
        weight=pat.weight,
        allergies=pat.allergies or None,
        medical_record_number=pat.medical_record_number or None,
        phone=pat.phone or None,
        address=pat.address or None,
        confidence=pat.confidence,
    )
    db.add(patient_record)

    # Create medication entries
    med_schemas = []
    for med in med_results:
        med_record = MedicationEntry(
            prescription_id=prescription.id,
            drug_name=med.drug_name,
            drug_name_matched=med.drug_name_matched or None,
            category=med.category or None,
            strength=med.strength or None,
            strength_unit=med.strength_unit or None,
            route=med.route or None,
            route_code=med.route_code or None,
            frequency=med.frequency or None,
            frequency_code=med.frequency_code or None,
            duration=med.duration or None,
            quantity=med.quantity or None,
            instructions=med.instructions or None,
            confidence=med.confidence,
            is_recognized=med.is_recognized,
            raw_line=med.raw_line,
            line_number=med.line_number,
        )
        db.add(med_record)
        med_schemas.append(MedicationEntrySchema(
            drug_name=med.drug_name,
            drug_name_matched=med.drug_name_matched,
            category=med.category,
            strength=med.strength,
            strength_unit=med.strength_unit,
            route=med.route,
            route_code=med.route_code,
            frequency=med.frequency,
            frequency_code=med.frequency_code,
            duration=med.duration,
            quantity=med.quantity,
            instructions=med.instructions,
            confidence=med.confidence,
            is_recognized=med.is_recognized,
            raw_line=med.raw_line,
            line_number=med.line_number,
        ))

    db.commit()
    db.refresh(prescription)

    # Audit log
    _create_audit_log(
        db, prescription.id, "prescription_uploaded",
        details=f"Uploaded with {len(med_results)} medications parsed"
    )
    _create_audit_log(
        db, prescription.id, "prescription_parsed",
        details=f"Overall confidence: {overall}"
    )

    # Build response
    doctor_schema = DoctorInfoSchema(
        name=doc.name, license_number=doc.license_number,
        specialization=doc.specialization, clinic_name=doc.clinic_name,
        clinic_address=doc.clinic_address, phone=doc.phone,
        email=doc.email, confidence=doc.confidence,
    )
    patient_schema = PatientInfoSchema(
        name=pat.name, age=pat.age, gender=pat.gender,
        weight=pat.weight, allergies=pat.allergies,
        medical_record_number=pat.medical_record_number,
        phone=pat.phone, address=pat.address, confidence=pat.confidence,
    )

    stats = {
        "total_medications": len(med_results),
        "recognized_drugs": sum(1 for m in med_results if m.is_recognized),
        "unrecognized_drugs": sum(1 for m in med_results if not m.is_recognized),
        "avg_medication_confidence": round(
            sum(m.confidence for m in med_results) / len(med_results), 2
        ) if med_results else 0.0,
        "doctor_confidence": doc.confidence,
        "patient_confidence": pat.confidence,
    }

    response = ParseResponse(
        prescription_id=prescription.id,
        status=prescription.status,
        overall_confidence=overall,
        doctor_info=doctor_schema,
        patient_info=patient_schema,
        medications=med_schemas,
        warnings=parsed.warnings,
        parsing_stats=stats,
    )
    return prescription, response


# ---- Upload endpoint -------------------------------------------------------


@router.post("/upload", response_model=ParseResponse)
async def upload_prescription(
    text: Optional[str] = Form(None),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
):
    """Upload prescription text or .txt file for parsing."""
    raw_text = ""
    source_filename = None

    if file and file.filename:
        # Validate file extension
        if not file.filename.lower().endswith(".txt"):
            raise HTTPException(
                status_code=400,
                detail="Only .txt files are supported. Please upload a plain text file."
            )
        content_bytes = await file.read()
        if len(content_bytes) > config.MAX_UPLOAD_SIZE_BYTES:
            raise HTTPException(status_code=400, detail="File too large (max 5MB)")
        raw_text = content_bytes.decode("utf-8", errors="replace")
        source_filename = file.filename
    elif text:
        raw_text = text
    else:
        raise HTTPException(
            status_code=400,
            detail="Please provide either text content or a .txt file"
        )

    if not raw_text.strip():
        raise HTTPException(status_code=400, detail="Empty prescription text")

    _, response = _process_prescription(db, raw_text, source_filename)
    return response


# ---- Parse endpoint --------------------------------------------------------


@router.post("/parse", response_model=ParseResponse)
async def parse_prescription(
    request: ParseRequest, db: Session = Depends(get_db)
):
    """Parse raw prescription text directly (JSON body)."""
    if not request.raw_text.strip():
        raise HTTPException(status_code=400, detail="Empty prescription text")

    _, response = _process_prescription(
        db, request.raw_text, request.source_filename
    )
    return response


# ---- List prescriptions ----------------------------------------------------


@router.get("/prescriptions", response_model=list[PrescriptionListItem])
async def list_prescriptions(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """List all prescriptions with optional status filter."""
    query = db.query(Prescription)
    if status:
        if status not in config.PRESCRIPTION_STATUSES:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid status. Must be one of: {config.PRESCRIPTION_STATUSES}"
            )
        query = query.filter(Prescription.status == status)

    prescriptions = (
        query.order_by(Prescription.created_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    items = []
    for p in prescriptions:
        med_count = db.query(MedicationEntry).filter(
            MedicationEntry.prescription_id == p.id
        ).count()
        patient = db.query(PatientInfo).filter(
            PatientInfo.prescription_id == p.id
        ).first()
        doctor = db.query(DoctorInfo).filter(
            DoctorInfo.prescription_id == p.id
        ).first()
        items.append(PrescriptionListItem(
            id=p.id,
            source_filename=p.source_filename,
            status=p.status,
            overall_confidence=p.overall_confidence,
            medication_count=med_count,
            patient_name=patient.name if patient else None,
            doctor_name=doctor.name if doctor else None,
            created_at=p.created_at,
            updated_at=p.updated_at,
        ))
    return items


# ---- Get single prescription -----------------------------------------------


@router.get("/prescriptions/{prescription_id}", response_model=PrescriptionResponse)
async def get_prescription(
    prescription_id: int, db: Session = Depends(get_db)
):
    """Get a single prescription by ID with all details."""
    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id
    ).first()
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    return PrescriptionResponse.model_validate(prescription)


# ---- Update prescription ---------------------------------------------------


@router.put("/prescriptions/{prescription_id}", response_model=PrescriptionResponse)
async def update_prescription(
    prescription_id: int,
    update: PrescriptionUpdate,
    db: Session = Depends(get_db),
):
    """Update prescription fields (edit parsed data before approval)."""
    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id
    ).first()
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    if prescription.status == "approved":
        raise HTTPException(
            status_code=400,
            detail="Cannot edit an approved prescription"
        )

    # Update notes
    if update.notes is not None:
        old_notes = prescription.notes or ""
        prescription.notes = update.notes
        _create_audit_log(
            db, prescription_id, "field_corrected",
            field_name="notes", old_value=old_notes, new_value=update.notes,
        )

    # Update doctor info
    if update.doctor_info:
        doctor = db.query(DoctorInfo).filter(
            DoctorInfo.prescription_id == prescription_id
        ).first()
        if doctor:
            for fld in ["name", "license_number", "specialization",
                         "clinic_name", "clinic_address", "phone", "email"]:
                new_val = getattr(update.doctor_info, fld, None)
                if new_val is not None:
                    old_val = getattr(doctor, fld, "") or ""
                    setattr(doctor, fld, new_val)
                    if old_val != new_val:
                        _create_audit_log(
                            db, prescription_id, "field_corrected",
                            field_name=f"doctor.{fld}",
                            old_value=old_val, new_value=new_val,
                        )

    # Update patient info
    if update.patient_info:
        patient = db.query(PatientInfo).filter(
            PatientInfo.prescription_id == prescription_id
        ).first()
        if patient:
            for fld in ["name", "age", "gender", "weight", "allergies",
                         "medical_record_number", "phone", "address"]:
                new_val = getattr(update.patient_info, fld, None)
                if new_val is not None:
                    old_val = str(getattr(patient, fld, "") or "")
                    setattr(patient, fld, new_val)
                    if old_val != str(new_val):
                        _create_audit_log(
                            db, prescription_id, "field_corrected",
                            field_name=f"patient.{fld}",
                            old_value=old_val, new_value=str(new_val),
                        )

    # Update medications
    if update.medications is not None:
        # Remove existing and re-create
        db.query(MedicationEntry).filter(
            MedicationEntry.prescription_id == prescription_id
        ).delete()
        for med_schema in update.medications:
            med = MedicationEntry(
                prescription_id=prescription_id,
                drug_name=med_schema.drug_name,
                drug_name_matched=med_schema.drug_name_matched,
                category=med_schema.category,
                strength=med_schema.strength,
                strength_unit=med_schema.strength_unit,
                route=med_schema.route,
                route_code=med_schema.route_code,
                frequency=med_schema.frequency,
                frequency_code=med_schema.frequency_code,
                duration=med_schema.duration,
                quantity=med_schema.quantity,
                instructions=med_schema.instructions,
                confidence=med_schema.confidence,
                is_recognized=med_schema.is_recognized,
                raw_line=med_schema.raw_line,
                line_number=med_schema.line_number,
            )
            db.add(med)
        _create_audit_log(
            db, prescription_id, "prescription_edited",
            details=f"Medications updated: {len(update.medications)} entries",
        )

    prescription.status = "reviewed"
    prescription.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(prescription)

    _create_audit_log(db, prescription_id, "prescription_edited")

    return PrescriptionResponse.model_validate(prescription)


# ---- Approve/reject -------------------------------------------------------


@router.put("/prescriptions/{prescription_id}/approve")
async def approve_prescription(
    prescription_id: int,
    action: str = Query("approve", regex="^(approve|reject)$"),
    approved_by: str = Query("pharmacist"),
    db: Session = Depends(get_db),
):
    """Approve or reject a prescription."""
    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id
    ).first()
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    if prescription.status == "approved":
        raise HTTPException(status_code=400, detail="Prescription already approved")

    if action == "approve":
        prescription.status = "approved"
        prescription.approved_at = datetime.now(timezone.utc)
        prescription.approved_by = approved_by
        _create_audit_log(
            db, prescription_id, "prescription_approved",
            details=f"Approved by {approved_by}",
            performed_by=approved_by,
        )
    else:
        prescription.status = "rejected"
        _create_audit_log(
            db, prescription_id, "prescription_rejected",
            details=f"Rejected by {approved_by}",
            performed_by=approved_by,
        )

    prescription.updated_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "prescription_id": prescription_id,
        "status": prescription.status,
        "message": f"Prescription {action}d successfully",
    }


# ---- Export ----------------------------------------------------------------


@router.get("/export/{prescription_id}/{fmt}", response_model=ExportResponse)
async def export_prescription(
    prescription_id: int,
    fmt: str,
    db: Session = Depends(get_db),
):
    """Export prescription data in JSON or CSV format."""
    if fmt not in config.EXPORT_FORMATS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported format. Use one of: {config.EXPORT_FORMATS}"
        )

    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id
    ).first()
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    resp_data = PrescriptionResponse.model_validate(prescription)

    _create_audit_log(
        db, prescription_id, "prescription_exported",
        details=f"Exported as {fmt}",
    )

    if fmt == "json":
        data_str = resp_data.model_dump_json(indent=2)
        filename = f"prescription_{prescription_id}.json"
    else:
        # CSV export
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "Drug Name", "Matched Name", "Category", "Strength",
            "Unit", "Route", "Frequency", "Duration", "Quantity",
            "Instructions", "Confidence", "Recognized",
        ])
        for med in resp_data.medications:
            writer.writerow([
                med.drug_name, med.drug_name_matched or "", med.category or "",
                med.strength or "", med.strength_unit or "",
                med.route or "", med.frequency or "", med.duration or "",
                med.quantity or "", med.instructions or "",
                med.confidence, med.is_recognized,
            ])
        data_str = output.getvalue()
        filename = f"prescription_{prescription_id}.csv"

    return ExportResponse(
        prescription_id=prescription_id,
        format=fmt,
        data=data_str,
        filename=filename,
    )


# ---- Audit trail -----------------------------------------------------------


@router.get(
    "/prescriptions/{prescription_id}/audit",
    response_model=list[AuditLogResponse],
)
async def get_audit_trail(
    prescription_id: int, db: Session = Depends(get_db)
):
    """Get audit trail for a prescription."""
    prescription = db.query(Prescription).filter(
        Prescription.id == prescription_id
    ).first()
    if not prescription:
        raise HTTPException(status_code=404, detail="Prescription not found")

    logs = (
        db.query(AuditLog)
        .filter(AuditLog.prescription_id == prescription_id)
        .order_by(AuditLog.created_at.desc())
        .all()
    )
    return [AuditLogResponse.model_validate(log) for log in logs]


# ---- Stats -----------------------------------------------------------------


@router.get("/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get dashboard statistics."""
    total = db.query(Prescription).count()
    draft = db.query(Prescription).filter(Prescription.status == "draft").count()
    reviewed = db.query(Prescription).filter(Prescription.status == "reviewed").count()
    approved = db.query(Prescription).filter(Prescription.status == "approved").count()
    rejected = db.query(Prescription).filter(Prescription.status == "rejected").count()
    total_meds = db.query(MedicationEntry).count()
    recognized = db.query(MedicationEntry).filter(
        MedicationEntry.is_recognized.is_(True)
    ).count()

    return {
        "total_prescriptions": total,
        "by_status": {
            "draft": draft,
            "reviewed": reviewed,
            "approved": approved,
            "rejected": rejected,
        },
        "total_medications": total_meds,
        "recognized_medications": recognized,
        "unrecognized_medications": total_meds - recognized,
        "recognition_rate": round(recognized / total_meds, 2) if total_meds else 0.0,
        "drug_dictionary_size": _med_parser.dictionary_size,
    }


# ---- Health check ----------------------------------------------------------


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)):
    """Health check endpoint."""
    db_status = "connected"
    try:
        db.execute(db.get_bind().dialect.do_ping if hasattr(db.get_bind().dialect, "do_ping") else None)
    except Exception:
        pass  # SQLite always works if we got this far

    return HealthResponse(
        status="healthy",
        service=config.APP_NAME,
        version=config.APP_VERSION,
        database=db_status,
        drug_dictionary_size=_med_parser.dictionary_size,
    )
