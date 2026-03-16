# Smart Prescription OCR

> Prescription digitizer that extracts medication data from text input using local NLP/regex parsing.

[![CI](https://github.com/yourusername/smart-prescription-ocr/actions/workflows/ci.yml/badge.svg)](https://github.com/yourusername/smart-prescription-ocr/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.104%2B-009688.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## Overview

Smart Prescription OCR is a healthcare/MedTech application that digitizes prescription text by extracting structured medication data. Instead of relying on actual OCR hardware or external AI APIs, it simulates the OCR workflow: users paste prescription text or upload `.txt` files, and the system uses **local regex/NLP parsing** against a **200-entry drug dictionary** to extract and structure the data.

### Key Features

- **Text Input / File Upload**: Paste prescription text or upload `.txt` files
- **Doctor Information Extraction**: Name, license number, specialization, clinic details
- **Patient Information Extraction**: Name, age, gender, weight, allergies, MRN
- **Medication Parsing**: Drug name, strength, route, frequency, duration per line
- **Drug Dictionary Matching**: 200 common drugs across 30+ categories
- **Confidence Scoring**: High/Medium/Low per field based on dictionary match quality
- **Review & Edit Workflow**: Correct parsed fields before approval
- **Approval Pipeline**: Draft -> Reviewed -> Approved/Rejected
- **Export Formats**: JSON and CSV export for parsed prescriptions
- **Audit Trail**: Every action logged with timestamps and details
- **Modern SPA Frontend**: React-style single page application with hash routing
- **RESTful API**: Full CRUD with filtering, pagination, and statistics

---

## Tech Stack

| Component    | Technology                          |
|-------------|-------------------------------------|
| Backend     | Python 3.11+ / FastAPI              |
| Database    | SQLite + SQLAlchemy ORM             |
| Frontend    | Vanilla JS SPA (React-style)        |
| Styling     | Custom CSS with CSS Variables        |
| Testing     | pytest + httpx + TestClient          |
| Container   | Docker + docker-compose              |
| CI/CD       | GitHub Actions                       |

---

## Project Structure

```
smart-prescription-ocr/
├── app.py                          # FastAPI application entry point
├── config.py                       # Application configuration
├── requirements.txt                # Python dependencies
├── Dockerfile                      # Container definition
├── docker-compose.yml              # Container orchestration
├── start.sh                        # Development start script
├── LICENSE                         # MIT License
├── .gitignore                      # Git ignore patterns
├── .github/
│   └── workflows/
│       └── ci.yml                  # CI/CD pipeline
├── models/
│   ├── __init__.py                 # Model exports
│   ├── database.py                 # SQLAlchemy models & DB setup
│   └── schemas.py                  # Pydantic schemas
├── routes/
│   ├── __init__.py                 # Router exports
│   ├── api.py                      # REST API endpoints
│   └── views.py                    # Frontend serving
├── services/
│   ├── __init__.py                 # Service exports
│   ├── text_parser.py              # Section extraction from raw text
│   └── medication_parser.py        # Per-line medication parsing
├── frontend/
│   ├── index.html                  # SPA entry point
│   └── static/
│       ├── css/
│       │   └── app.css             # Application styles (300+ lines)
│       └── js/
│           └── app.js              # SPA application logic (500+ lines)
├── tests/
│   ├── conftest.py                 # Test fixtures
│   ├── test_api.py                 # API endpoint tests
│   ├── test_models.py              # Database model tests
│   └── test_services.py            # Service layer tests
└── seed_data/
    ├── data.json                   # Sample prescriptions
    └── drug_dictionary.json        # 200 drug entries with categories
```

---

## Quick Start

### Prerequisites

- Python 3.11 or higher
- pip (Python package manager)

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/smart-prescription-ocr.git
cd smart-prescription-ocr

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

# Install dependencies
pip install -r requirements.txt
```

### Running

```bash
# Development mode
uvicorn app:app --host 0.0.0.0 --port 8026 --reload

# Or use the start script
chmod +x start.sh
./start.sh
```

Open your browser at **http://localhost:8026**

### Docker

```bash
# Build and run
docker-compose up --build

# Or manually
docker build -t smart-prescription-ocr .
docker run -p 8026:8026 smart-prescription-ocr
```

---

## API Documentation

### Endpoints

| Method | Endpoint                             | Description                    |
|--------|--------------------------------------|--------------------------------|
| POST   | `/api/upload`                        | Upload text or .txt file       |
| POST   | `/api/parse`                         | Parse raw text (JSON body)     |
| GET    | `/api/prescriptions`                 | List all prescriptions         |
| GET    | `/api/prescriptions/{id}`            | Get prescription details       |
| PUT    | `/api/prescriptions/{id}`            | Update prescription fields     |
| PUT    | `/api/prescriptions/{id}/approve`    | Approve or reject              |
| GET    | `/api/export/{id}/{format}`          | Export as JSON or CSV          |
| GET    | `/api/prescriptions/{id}/audit`      | Get audit trail                |
| GET    | `/api/stats`                         | Dashboard statistics           |
| GET    | `/api/health`                        | Health check                   |

### Example: Parse Prescription

```bash
curl -X POST http://localhost:8026/api/parse \
  -H "Content-Type: application/json" \
  -d '{
    "raw_text": "Dr. John Smith, M.D.\nLicense: MD-12345\n\nPatient: Jane Doe\nAge: 45\nGender: Female\n\nRx:\n1. Amoxicillin 500mg PO TID for 7 days\n2. Ibuprofen 400mg PO BID PRN"
  }'
```

### Example: Upload File

```bash
curl -X POST http://localhost:8026/api/upload \
  -F "file=@prescription.txt"
```

### Interactive API Docs

FastAPI provides automatic interactive documentation:
- **Swagger UI**: http://localhost:8026/docs
- **ReDoc**: http://localhost:8026/redoc

---

## Parsing Pipeline

### Stage 1: Text Parser (`services/text_parser.py`)

Extracts structured sections from raw prescription text:

1. **Doctor Header**: Regex patterns for doctor name (Dr., M.D., D.O.), license numbers (License, DEA, NPI), specialization, clinic info, contact details
2. **Patient Info**: Name, age, gender, weight, allergies (including NKDA), medical record number
3. **Medication Section**: Detects Rx/Medications markers, extracts individual medication lines
4. **Notes**: Special instructions, follow-up notes

### Stage 2: Medication Parser (`services/medication_parser.py`)

Parses each medication line:

1. **Drug Name**: Matched against 200-entry dictionary (exact match, alias match, fuzzy heuristic)
2. **Strength**: Numeric value + unit (mg, mcg, ml, g, units, IU, mEq, %)
3. **Route**: PO (oral), IV, IM, SC, SL, TOP, INH, PR, OPH, OT, NAS, TD
4. **Frequency**: QD, BID, TID, QID, QHS, PRN, Q4H, Q6H, Q8H, Q12H, STAT, AC, PC, QOD, QW
5. **Duration**: "for X days/weeks/months"
6. **Quantity**: Dispense count
7. **Instructions**: Sig/directions

### Confidence Scoring

Each parsed field contributes to an overall confidence score:

| Factor             | Weight | Description                      |
|-------------------|--------|----------------------------------|
| Drug Recognized   | 30%    | Drug found in dictionary         |
| Drug Name Present | 10%    | Any drug name extracted          |
| Strength Parsed   | 20%    | Strength value + unit found      |
| Route Identified  | 10%    | Route of administration found    |
| Frequency Parsed  | 20%    | Dosing frequency identified      |
| Duration Found    | 10%    | Treatment duration extracted     |

**Thresholds**: High >= 85%, Medium >= 55%, Low < 55%

---

## Drug Dictionary

The dictionary contains **200 drugs** across categories including:

- Antibiotics (15 entries)
- NSAIDs & Analgesics (12 entries)
- Antihypertensives & Cardiac (20 entries)
- Antidiabetics & Insulins (10 entries)
- Statins & Cholesterol (6 entries)
- Proton Pump Inhibitors & GI (12 entries)
- Antidepressants & Psychiatry (20 entries)
- Corticosteroids (8 entries)
- Bronchodilators & Respiratory (8 entries)
- Anticoagulants & Antiplatelets (6 entries)
- And 20+ more categories...

Each entry includes: name, category, aliases (brand names), common strengths, routes.

---

## Testing

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ -v --cov=. --cov-report=html

# Run specific test file
pytest tests/test_services.py -v

# Run specific test
pytest tests/test_services.py::TestMedicationParser::test_parse_simple_medication -v
```

### Test Coverage

- **15+ test cases** across 4 test files
- API endpoint tests (parse, upload, CRUD, export, audit)
- Database model tests (creation, defaults, relationships)
- Service layer tests (text parsing, medication parsing, confidence scoring)

---

## Workflow

1. **Upload**: User pastes prescription text or uploads a `.txt` file
2. **Parse**: System extracts doctor, patient, and medication data
3. **Review**: User reviews parsed data with confidence indicators
4. **Edit**: User corrects any incorrectly parsed fields
5. **Approve**: Pharmacist/reviewer approves or rejects the prescription
6. **Export**: Approved prescriptions can be exported as JSON or CSV
7. **Audit**: Every action is logged for compliance and traceability

---

## Configuration

Environment variables:

| Variable                  | Default   | Description              |
|--------------------------|-----------|--------------------------|
| `PRESCRIPTION_OCR_PORT`  | `8026`  | Server port              |
| `PRESCRIPTION_OCR_DEBUG` | `false`   | Debug mode               |
| `DATABASE_URL`           | SQLite    | Database connection URL  |

---

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit changes (`git commit -m 'Add amazing feature'`)
4. Push to branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

---

## Disclaimer

This application is a **demonstration/simulation** of prescription digitization.
It is **NOT** intended for actual medical use. It does not perform real OCR and
should not be used for clinical decision-making. Always consult healthcare
professionals for medical advice.

---

*Built with FastAPI, SQLAlchemy, and vanilla JavaScript.*
