"""Pytest fixtures for Smart Prescription OCR tests."""

import os
import sys
import json
import pytest
from unittest.mock import patch

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Override config before any imports
os.environ["DATABASE_URL"] = "sqlite:///file::memory:?cache=shared"
os.environ["PRESCRIPTION_OCR_DEBUG"] = "false"

import config
config.TESTING = True
config.SQLALCHEMY_DATABASE_URI = "sqlite:///file::memory:?cache=shared"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from models.database import Base, get_db
from app import app


@pytest.fixture(scope="session")
def test_engine():
    """Create a test database engine."""
    engine = create_engine(
        "sqlite:///file::memory:?cache=shared",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    """Create a fresh database session for each test."""
    Session = sessionmaker(bind=test_engine)
    session = Session()
    # Clean tables
    for table in reversed(Base.metadata.sorted_tables):
        session.execute(table.delete())
    session.commit()
    yield session
    session.close()


@pytest.fixture
def client(db_session):
    """Create a test client with overridden database."""
    def _get_test_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _get_test_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def sample_prescription_text():
    """Return a sample prescription text for testing."""
    return """Dr. Sarah Johnson, M.D.
License: MD-98765
Specialization: Internal Medicine
Clinic: Riverside Medical Center
Address: 456 Oak Avenue, Suite 200
Phone: (555) 234-5678
Email: dr.johnson@riverside.med

Patient: Robert Williams
Age: 62 years
Gender: Male
Weight: 85 kg
Allergies: Penicillin, Sulfa drugs
MRN: MR-2024-0042

Rx:
1. Lisinopril 10mg PO QD for 30 days
2. Metformin 500mg PO BID for 30 days
3. Atorvastatin 20mg PO QHS for 30 days
4. Aspirin 81mg PO QD for 30 days
5. Omeprazole 20mg PO QD for 14 days

Notes: Take Metformin with meals. Follow up in 4 weeks for blood pressure check.
"""


@pytest.fixture
def sample_minimal_text():
    """Return a minimal prescription text."""
    return """Amoxicillin 500mg TID for 7 days
Ibuprofen 400mg BID PRN"""


@pytest.fixture
def drug_dictionary_path(tmp_path):
    """Create a temporary drug dictionary for testing."""
    drugs = {
        "drugs": [
            {"name": "Amoxicillin", "category": "Antibiotics", "aliases": ["Amoxil", "Trimox"],
             "common_strengths": ["250mg", "500mg"], "routes": ["PO"]},
            {"name": "Lisinopril", "category": "Antihypertensives", "aliases": ["Prinivil", "Zestril"],
             "common_strengths": ["5mg", "10mg", "20mg"], "routes": ["PO"]},
            {"name": "Metformin", "category": "Antidiabetics", "aliases": ["Glucophage"],
             "common_strengths": ["500mg", "850mg", "1000mg"], "routes": ["PO"]},
            {"name": "Atorvastatin", "category": "Statins", "aliases": ["Lipitor"],
             "common_strengths": ["10mg", "20mg", "40mg", "80mg"], "routes": ["PO"]},
            {"name": "Omeprazole", "category": "Proton Pump Inhibitors", "aliases": ["Prilosec"],
             "common_strengths": ["20mg", "40mg"], "routes": ["PO"]},
            {"name": "Ibuprofen", "category": "NSAIDs", "aliases": ["Advil", "Motrin"],
             "common_strengths": ["200mg", "400mg", "600mg", "800mg"], "routes": ["PO"]},
            {"name": "Aspirin", "category": "NSAIDs", "aliases": ["ASA", "Bayer"],
             "common_strengths": ["81mg", "325mg", "500mg"], "routes": ["PO"]},
        ]
    }
    dict_path = tmp_path / "drug_dictionary.json"
    dict_path.write_text(json.dumps(drugs))
    return str(dict_path)
