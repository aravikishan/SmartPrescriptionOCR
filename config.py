"""Application configuration for Smart Prescription OCR."""

import os

# Server
HOST = "0.0.0.0"
PORT = int(os.environ.get("PRESCRIPTION_OCR_PORT", 8026))
DEBUG = os.environ.get("PRESCRIPTION_OCR_DEBUG", "false").lower() == "true"

# Database
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "instance", "prescription_ocr.db")
SQLALCHEMY_DATABASE_URI = os.environ.get(
    "DATABASE_URL", f"sqlite:///{DATABASE_PATH}"
)

# Application
APP_NAME = "Smart Prescription OCR"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "Prescription Digitizer with Medication Data Extraction"

# Testing flag
TESTING = False

# Parser settings
CONFIDENCE_HIGH_THRESHOLD = 0.85
CONFIDENCE_MEDIUM_THRESHOLD = 0.55
CONFIDENCE_LOW_THRESHOLD = 0.0

# Prescription statuses
PRESCRIPTION_STATUSES = ["draft", "reviewed", "approved", "rejected"]

# Supported export formats
EXPORT_FORMATS = ["json", "csv"]

# Upload settings
MAX_UPLOAD_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = [".txt"]

# Drug dictionary path
DRUG_DICTIONARY_PATH = os.path.join(BASE_DIR, "seed_data", "drug_dictionary.json")

# Frequency mappings
FREQUENCY_MAP = {
    "QD": "Once daily",
    "BID": "Twice daily",
    "TID": "Three times daily",
    "QID": "Four times daily",
    "QHS": "At bedtime",
    "PRN": "As needed",
    "Q4H": "Every 4 hours",
    "Q6H": "Every 6 hours",
    "Q8H": "Every 8 hours",
    "Q12H": "Every 12 hours",
    "STAT": "Immediately",
    "AC": "Before meals",
    "PC": "After meals",
    "QOD": "Every other day",
    "QW": "Once weekly",
}

# Route mappings
ROUTE_MAP = {
    "PO": "Oral",
    "IV": "Intravenous",
    "IM": "Intramuscular",
    "SC": "Subcutaneous",
    "SL": "Sublingual",
    "TOP": "Topical",
    "INH": "Inhalation",
    "PR": "Rectal",
    "OPH": "Ophthalmic",
    "OT": "Otic",
    "NAS": "Nasal",
    "TD": "Transdermal",
}

# Audit log actions
AUDIT_ACTIONS = [
    "prescription_uploaded",
    "prescription_parsed",
    "prescription_edited",
    "prescription_approved",
    "prescription_rejected",
    "prescription_exported",
    "field_corrected",
]
