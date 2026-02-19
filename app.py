"""FastAPI application entry point for Smart Prescription OCR.

NOTE: This file does NOT call uvicorn.run() directly.
      Use: uvicorn app:app --host 0.0.0.0 --port 8026
"""

from contextlib import asynccontextmanager
import json
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware

import config
from models.database import init_db, SessionLocal, Prescription
from routes.api import router as api_router
from routes.views import router as views_router


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Startup / shutdown lifecycle."""
    # Startup
    init_db()
    _seed_if_empty()
    yield
    # Shutdown (nothing needed)


app = FastAPI(
    title=config.APP_NAME,
    description=config.APP_DESCRIPTION,
    version=config.APP_VERSION,
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Static files
_frontend_dir = os.path.join(config.BASE_DIR, "frontend")
_static_dir = os.path.join(_frontend_dir, "static")
if os.path.isdir(_static_dir):
    app.mount("/static", StaticFiles(directory=_static_dir), name="static")

# Routers
app.include_router(api_router)
app.include_router(views_router)


def _seed_if_empty() -> None:
    """Load seed data if the database is empty."""
    db = SessionLocal()
    try:
        count = db.query(Prescription).count()
        if count > 0:
            return
        seed_path = os.path.join(config.BASE_DIR, "seed_data", "data.json")
        if not os.path.exists(seed_path):
            return
        with open(seed_path, "r", encoding="utf-8") as fh:
            seed = json.load(fh)

        from services.text_parser import TextParser
        from services.medication_parser import MedicationParser
        from models.database import DoctorInfo, PatientInfo, MedicationEntry, AuditLog

        tp = TextParser()
        mp = MedicationParser()

        for entry in seed.get("prescriptions", []):
            raw = entry.get("raw_text", "")
            if not raw:
                continue
            parsed = tp.parse(raw)
            meds = mp.parse_lines(parsed.medication_lines)
            confidences = []
            if parsed.doctor.confidence > 0:
                confidences.append(parsed.doctor.confidence)
            if parsed.patient.confidence > 0:
                confidences.append(parsed.patient.confidence)
            for m in meds:
                confidences.append(m.confidence)
            overall = round(sum(confidences) / len(confidences), 2) if confidences else 0.0

            p = Prescription(
                raw_text=raw,
                source_filename=entry.get("filename"),
                status=entry.get("status", "draft"),
                overall_confidence=overall,
                notes=parsed.notes or None,
            )
            db.add(p)
            db.flush()

            doc = parsed.doctor
            db.add(DoctorInfo(
                prescription_id=p.id, name=doc.name or None,
                license_number=doc.license_number or None,
                specialization=doc.specialization or None,
                clinic_name=doc.clinic_name or None,
                clinic_address=doc.clinic_address or None,
                phone=doc.phone or None, email=doc.email or None,
                confidence=doc.confidence,
            ))
            pat = parsed.patient
            db.add(PatientInfo(
                prescription_id=p.id, name=pat.name or None,
                age=pat.age, gender=pat.gender or None,
                weight=pat.weight, allergies=pat.allergies or None,
                medical_record_number=pat.medical_record_number or None,
                phone=pat.phone or None, address=pat.address or None,
                confidence=pat.confidence,
            ))
            for med in meds:
                db.add(MedicationEntry(
                    prescription_id=p.id,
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
                ))
            db.add(AuditLog(
                prescription_id=p.id,
                action="prescription_uploaded",
                details="Loaded from seed data",
            ))
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()
