"""SQLAlchemy models and database setup for Smart Prescription OCR."""

import os
from datetime import datetime, timezone

from sqlalchemy import (
    create_engine,
    Column,
    Integer,
    String,
    Text,
    Float,
    DateTime,
    ForeignKey,
    Boolean,
    JSON,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

import config

Base = declarative_base()

_db_url = config.SQLALCHEMY_DATABASE_URI
if _db_url.startswith("sqlite"):
    engine = create_engine(_db_url, connect_args={"check_same_thread": False})
else:
    engine = create_engine(_db_url)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """Yield a database session, then close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables if they don't exist."""
    os.makedirs(os.path.join(config.BASE_DIR, "instance"), exist_ok=True)
    Base.metadata.create_all(bind=engine)


# ---- Models ---------------------------------------------------------------


class Prescription(Base):
    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True)
    raw_text = Column(Text, nullable=False)
    source_filename = Column(String(255), nullable=True)
    status = Column(String(50), default="draft", nullable=False)
    overall_confidence = Column(Float, default=0.0)
    notes = Column(Text, nullable=True)
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    approved_at = Column(DateTime, nullable=True)
    approved_by = Column(String(255), nullable=True)

    # Relationships
    medications = relationship(
        "MedicationEntry", back_populates="prescription", cascade="all, delete-orphan"
    )
    doctor_info = relationship(
        "DoctorInfo",
        back_populates="prescription",
        uselist=False,
        cascade="all, delete-orphan",
    )
    patient_info = relationship(
        "PatientInfo",
        back_populates="prescription",
        uselist=False,
        cascade="all, delete-orphan",
    )
    audit_logs = relationship(
        "AuditLog", back_populates="prescription", cascade="all, delete-orphan"
    )


class MedicationEntry(Base):
    __tablename__ = "medication_entries"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(
        Integer, ForeignKey("prescriptions.id"), nullable=False
    )
    drug_name = Column(String(255), nullable=False)
    drug_name_matched = Column(String(255), nullable=True)
    category = Column(String(100), nullable=True)
    strength = Column(String(100), nullable=True)
    strength_unit = Column(String(50), nullable=True)
    route = Column(String(100), nullable=True)
    route_code = Column(String(10), nullable=True)
    frequency = Column(String(100), nullable=True)
    frequency_code = Column(String(10), nullable=True)
    duration = Column(String(100), nullable=True)
    quantity = Column(String(50), nullable=True)
    instructions = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0)
    is_recognized = Column(Boolean, default=False)
    raw_line = Column(Text, nullable=True)
    line_number = Column(Integer, nullable=True)

    prescription = relationship("Prescription", back_populates="medications")


class DoctorInfo(Base):
    __tablename__ = "doctor_info"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(
        Integer, ForeignKey("prescriptions.id"), nullable=False, unique=True
    )
    name = Column(String(255), nullable=True)
    license_number = Column(String(100), nullable=True)
    specialization = Column(String(200), nullable=True)
    clinic_name = Column(String(255), nullable=True)
    clinic_address = Column(Text, nullable=True)
    phone = Column(String(50), nullable=True)
    email = Column(String(255), nullable=True)
    confidence = Column(Float, default=0.0)

    prescription = relationship("Prescription", back_populates="doctor_info")


class PatientInfo(Base):
    __tablename__ = "patient_info"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(
        Integer, ForeignKey("prescriptions.id"), nullable=False, unique=True
    )
    name = Column(String(255), nullable=True)
    age = Column(Integer, nullable=True)
    gender = Column(String(20), nullable=True)
    weight = Column(Float, nullable=True)
    allergies = Column(Text, nullable=True)
    medical_record_number = Column(String(100), nullable=True)
    phone = Column(String(50), nullable=True)
    address = Column(Text, nullable=True)
    confidence = Column(Float, default=0.0)

    prescription = relationship("Prescription", back_populates="patient_info")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    prescription_id = Column(
        Integer, ForeignKey("prescriptions.id"), nullable=False
    )
    action = Column(String(100), nullable=False)
    details = Column(Text, nullable=True)
    field_name = Column(String(100), nullable=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    performed_by = Column(String(255), default="system")
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc), nullable=False
    )

    prescription = relationship("Prescription", back_populates="audit_logs")
