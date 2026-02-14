"""Medication parser service -- parses individual medication lines.

For each medication line extracts:
  - Drug name (matched against a 200-entry drug dictionary)
  - Strength (value + unit, e.g. 500mg)
  - Route (oral, IV, topical, etc.)
  - Frequency (BID, TID, QD, PRN, etc.)
  - Duration (e.g. 7 days, 2 weeks)
  - Quantity
  - Special instructions

Confidence scoring:
  - HIGH  (>=0.85): drug name found in dictionary, strength+frequency parsed
  - MEDIUM (>=0.55): partial match or some fields missing
  - LOW   (<0.55): unrecognized drug or minimal parse
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from typing import Any

import config


@dataclass
class ParsedMedication:
    """Result of parsing a single medication line."""
    drug_name: str = ""
    drug_name_matched: str = ""
    category: str = ""
    strength: str = ""
    strength_unit: str = ""
    route: str = ""
    route_code: str = ""
    frequency: str = ""
    frequency_code: str = ""
    duration: str = ""
    quantity: str = ""
    instructions: str = ""
    confidence: float = 0.0
    is_recognized: bool = False
    raw_line: str = ""
    line_number: int = 0
    warnings: list[str] = field(default_factory=list)


class MedicationParser:
    """Parses medication lines using regex + drug dictionary lookup."""

    # Strength pattern: number + unit
    STRENGTH_PATTERN = re.compile(
        r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml|mL|units?|iu|IU|meq|mEq|%|"
        r"mg/ml|mg/mL|mcg/ml|mg/5ml|mg/5mL|mmol|ug)",
        re.IGNORECASE
    )

    # Frequency patterns
    FREQUENCY_PATTERNS = [
        (re.compile(r"\bBID\b|\bb\.?i\.?d\.?\b|\btwice\s+(?:a\s+)?daily\b", re.IGNORECASE), "BID", "Twice daily"),
        (re.compile(r"\bTID\b|\bt\.?i\.?d\.?\b|\bthree\s+times\s+(?:a\s+)?daily\b|\bthrice\s+daily\b", re.IGNORECASE), "TID", "Three times daily"),
        (re.compile(r"\bQID\b|\bq\.?i\.?d\.?\b|\bfour\s+times\s+(?:a\s+)?daily\b", re.IGNORECASE), "QID", "Four times daily"),
        (re.compile(r"\bQD\b|\bq\.?d\.?\b|\bonce\s+(?:a\s+)?daily\b|\bdaily\b", re.IGNORECASE), "QD", "Once daily"),
        (re.compile(r"\bQHS\b|\bq\.?h\.?s\.?\b|\bat\s+bedtime\b|\bbedtime\b|\bh\.?s\.?\b", re.IGNORECASE), "QHS", "At bedtime"),
        (re.compile(r"\bPRN\b|\bp\.?r\.?n\.?\b|\bas\s+needed\b", re.IGNORECASE), "PRN", "As needed"),
        (re.compile(r"\bQ4H\b|\bevery\s+4\s*(?:hrs?|hours?)\b", re.IGNORECASE), "Q4H", "Every 4 hours"),
        (re.compile(r"\bQ6H\b|\bevery\s+6\s*(?:hrs?|hours?)\b", re.IGNORECASE), "Q6H", "Every 6 hours"),
        (re.compile(r"\bQ8H\b|\bevery\s+8\s*(?:hrs?|hours?)\b", re.IGNORECASE), "Q8H", "Every 8 hours"),
        (re.compile(r"\bQ12H\b|\bevery\s+12\s*(?:hrs?|hours?)\b", re.IGNORECASE), "Q12H", "Every 12 hours"),
        (re.compile(r"\bSTAT\b|\bimmediately\b", re.IGNORECASE), "STAT", "Immediately"),
        (re.compile(r"\bAC\b|\bbefore\s+meals?\b", re.IGNORECASE), "AC", "Before meals"),
        (re.compile(r"\bPC\b|\bafter\s+meals?\b", re.IGNORECASE), "PC", "After meals"),
        (re.compile(r"\bQOD\b|\bevery\s+other\s+day\b", re.IGNORECASE), "QOD", "Every other day"),
        (re.compile(r"\bQW\b|\bonce\s+(?:a\s+)?week(?:ly)?\b|\bweekly\b", re.IGNORECASE), "QW", "Once weekly"),
    ]

    # Route patterns
    ROUTE_PATTERNS = [
        (re.compile(r"\bPO\b|\boral(?:ly)?\b|\bby\s+mouth\b", re.IGNORECASE), "PO", "Oral"),
        (re.compile(r"\bIV\b|\bintravenous(?:ly)?\b", re.IGNORECASE), "IV", "Intravenous"),
        (re.compile(r"\bIM\b|\bintramuscular(?:ly)?\b", re.IGNORECASE), "IM", "Intramuscular"),
        (re.compile(r"\bSC\b|\bSQ\b|\bsubcutaneous(?:ly)?\b|\bsubQ\b", re.IGNORECASE), "SC", "Subcutaneous"),
        (re.compile(r"\bSL\b|\bsublingual(?:ly)?\b", re.IGNORECASE), "SL", "Sublingual"),
        (re.compile(r"\btopical(?:ly)?\b|\bapply\b|\bTOP\b", re.IGNORECASE), "TOP", "Topical"),
        (re.compile(r"\bINH\b|\binhal(?:ation|ed?)?\b|\bnebuliz(?:er|ed)\b", re.IGNORECASE), "INH", "Inhalation"),
        (re.compile(r"\bPR\b|\brectal(?:ly)?\b", re.IGNORECASE), "PR", "Rectal"),
        (re.compile(r"\bophthalmic\b|\beye\s+drops?\b|\bOPH\b", re.IGNORECASE), "OPH", "Ophthalmic"),
        (re.compile(r"\botic\b|\bear\s+drops?\b|\bOT\b", re.IGNORECASE), "OT", "Otic"),
        (re.compile(r"\bnasal(?:ly)?\b|\bNAS\b|\bnose\s+spray\b", re.IGNORECASE), "NAS", "Nasal"),
        (re.compile(r"\btransdermal(?:ly)?\b|\bpatch\b|\bTD\b", re.IGNORECASE), "TD", "Transdermal"),
    ]

    # Duration patterns
    DURATION_PATTERNS = [
        re.compile(r"(?:for|x|\u00d7)\s*(\d+)\s*(days?|weeks?|months?|d|w|wk|mo)", re.IGNORECASE),
        re.compile(r"(\d+)\s*(?:-|to)\s*(?:\d+\s*)?(days?|weeks?|months?)", re.IGNORECASE),
        re.compile(r"duration[:\s]*(\d+)\s*(days?|weeks?|months?)", re.IGNORECASE),
    ]

    # Quantity patterns
    QUANTITY_PATTERNS = [
        re.compile(r"(?:Qty|Quantity|Disp(?:ense)?|#)[:\s]*(\d+(?:\s*(?:tabs?|capsules?|caps?|bottles?|tubes?|vials?|packets?))?)", re.IGNORECASE),
        re.compile(r"(\d+)\s*(?:tabs?|tablets?|capsules?|caps?|pills?)\s*(?:total|supply)", re.IGNORECASE),
    ]

    # Instruction patterns (take X tablet(s)...)
    INSTRUCTION_PATTERNS = [
        re.compile(r"(?:take|give|administer|apply|use|inject|inhale)\s+(.+?)(?:$|\bfor\b)", re.IGNORECASE),
        re.compile(r"(?:Sig|Directions?)[:\s]+(.+?)(?:$)", re.IGNORECASE),
    ]

    def __init__(self, dictionary_path: str | None = None):
        """Initialize with drug dictionary."""
        self._drug_dict: dict[str, dict[str, Any]] = {}
        self._drug_names_lower: dict[str, str] = {}
        dict_path = dictionary_path or config.DRUG_DICTIONARY_PATH
        self._load_dictionary(dict_path)

    def _load_dictionary(self, path: str) -> None:
        """Load drug dictionary from JSON file."""
        if not os.path.exists(path):
            return
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and "drugs" in data:
                drugs = data["drugs"]
            elif isinstance(data, list):
                drugs = data
            else:
                drugs = []
            for entry in drugs:
                name = entry.get("name", "").strip()
                if name:
                    self._drug_dict[name.lower()] = entry
                    self._drug_names_lower[name.lower()] = name
                # Also index aliases
                for alias in entry.get("aliases", []):
                    alias_lower = alias.strip().lower()
                    if alias_lower:
                        self._drug_dict[alias_lower] = entry
                        self._drug_names_lower[alias_lower] = name
        except (json.JSONDecodeError, OSError):
            pass

    @property
    def dictionary_size(self) -> int:
        """Return number of unique drugs in dictionary."""
        unique = set()
        for entry in self._drug_dict.values():
            unique.add(entry.get("name", "").lower())
        return len(unique)

    def parse_line(self, line: str, line_number: int = 0) -> ParsedMedication:
        """Parse a single medication line."""
        result = ParsedMedication(raw_line=line, line_number=line_number)

        if not line or not line.strip():
            return result

        cleaned = self._clean_line(line)

        # Extract drug name
        self._extract_drug_name(cleaned, result)

        # Extract strength
        self._extract_strength(cleaned, result)

        # Extract route
        self._extract_route(cleaned, result)

        # Extract frequency
        self._extract_frequency(cleaned, result)

        # Extract duration
        self._extract_duration(cleaned, result)

        # Extract quantity
        self._extract_quantity(cleaned, result)

        # Extract instructions
        self._extract_instructions(cleaned, result)

        # Calculate confidence
        result.confidence = self._calculate_confidence(result)

        return result

    def parse_lines(self, lines: list[str]) -> list[ParsedMedication]:
        """Parse multiple medication lines."""
        results = []
        for i, line in enumerate(lines, start=1):
            if line.strip():
                parsed = self.parse_line(line, line_number=i)
                if parsed.drug_name:
                    results.append(parsed)
        return results

    def _clean_line(self, line: str) -> str:
        """Clean a medication line for parsing."""
        cleaned = line.strip()
        # Remove leading numbering (1. or 1) or bullets)
        cleaned = re.sub(r"^\s*\d+[.)\s]+", "", cleaned)
        cleaned = re.sub(r"^\s*[-*\u2022]\s+", "", cleaned)
        cleaned = re.sub(r"^\s*#\d+\s*", "", cleaned)
        return cleaned.strip()

    def _extract_drug_name(self, text: str, result: ParsedMedication) -> None:
        """Extract drug name by matching against dictionary and heuristics."""
        text_lower = text.lower()

        # Strategy 1: Direct dictionary lookup -- try longest prefix match
        best_match = ""
        best_key = ""
        words = text.split()
        for length in range(min(4, len(words)), 0, -1):
            candidate = " ".join(words[:length]).strip()
            candidate_clean = re.sub(r"[,;:]+$", "", candidate)
            candidate_lower = candidate_clean.lower()
            if candidate_lower in self._drug_names_lower:
                best_match = self._drug_names_lower[candidate_lower]
                best_key = candidate_lower
                break

        # Strategy 2: Search for any dictionary drug name within the line
        if not best_match:
            for drug_lower, drug_proper in self._drug_names_lower.items():
                pattern = re.compile(r"\b" + re.escape(drug_lower) + r"\b", re.IGNORECASE)
                if pattern.search(text):
                    if not best_match or len(drug_lower) > len(best_key):
                        best_match = drug_proper
                        best_key = drug_lower

        if best_match:
            result.drug_name = best_match
            result.drug_name_matched = best_match
            result.is_recognized = True
            entry = self._drug_dict.get(best_key, {})
            result.category = entry.get("category", "")
        else:
            # Heuristic: first word(s) before strength pattern are likely the drug name
            strength_match = self.STRENGTH_PATTERN.search(text)
            if strength_match:
                name_part = text[:strength_match.start()].strip()
                name_part = re.sub(r"[,;:]+$", "", name_part).strip()
                if name_part and len(name_part) > 1:
                    result.drug_name = name_part.title()
            else:
                # Take first word(s) that look like a drug name
                name_match = re.match(r"([A-Za-z][A-Za-z\-]+(?:\s+[A-Za-z][A-Za-z\-]+)?)", text)
                if name_match:
                    result.drug_name = name_match.group(1).strip().title()

    def _extract_strength(self, text: str, result: ParsedMedication) -> None:
        """Extract strength (value + unit) from text."""
        match = self.STRENGTH_PATTERN.search(text)
        if match:
            result.strength = match.group(1)
            result.strength_unit = match.group(2).lower()

    def _extract_route(self, text: str, result: ParsedMedication) -> None:
        """Extract route of administration."""
        for pattern, code, label in self.ROUTE_PATTERNS:
            if pattern.search(text):
                result.route = label
                result.route_code = code
                return
        # Default to oral if not specified but drug is a tablet/capsule
        if re.search(r"\b(?:tab(?:let)?s?|caps?(?:ule)?s?|pills?)\b", text, re.IGNORECASE):
            result.route = "Oral"
            result.route_code = "PO"

    def _extract_frequency(self, text: str, result: ParsedMedication) -> None:
        """Extract dosing frequency."""
        for pattern, code, label in self.FREQUENCY_PATTERNS:
            if pattern.search(text):
                result.frequency = label
                result.frequency_code = code
                return

    def _extract_duration(self, text: str, result: ParsedMedication) -> None:
        """Extract treatment duration."""
        for pattern in self.DURATION_PATTERNS:
            match = pattern.search(text)
            if match:
                number = match.group(1)
                unit = match.group(2).lower()
                # Normalize
                if unit.startswith("d"):
                    unit = "days" if int(number) > 1 else "day"
                elif unit.startswith("w"):
                    unit = "weeks" if int(number) > 1 else "week"
                elif unit.startswith("mo"):
                    unit = "months" if int(number) > 1 else "month"
                result.duration = f"{number} {unit}"
                return

    def _extract_quantity(self, text: str, result: ParsedMedication) -> None:
        """Extract dispensing quantity."""
        for pattern in self.QUANTITY_PATTERNS:
            match = pattern.search(text)
            if match:
                result.quantity = match.group(1).strip()
                return

    def _extract_instructions(self, text: str, result: ParsedMedication) -> None:
        """Extract dosing instructions / sig."""
        for pattern in self.INSTRUCTION_PATTERNS:
            match = pattern.search(text)
            if match:
                instr = match.group(1).strip()
                # Trim to reasonable length
                if len(instr) > 200:
                    instr = instr[:200].rsplit(" ", 1)[0] + "..."
                result.instructions = instr
                return

    def _calculate_confidence(self, result: ParsedMedication) -> float:
        """Calculate overall confidence score for parsed medication."""
        score = 0.0
        weights = {
            "drug_recognized": 0.30,
            "drug_name": 0.10,
            "strength": 0.20,
            "route": 0.10,
            "frequency": 0.20,
            "duration": 0.10,
        }

        if result.is_recognized:
            score += weights["drug_recognized"]
        if result.drug_name:
            score += weights["drug_name"]
        if result.strength:
            score += weights["strength"]
        if result.route:
            score += weights["route"]
        if result.frequency:
            score += weights["frequency"]
        if result.duration:
            score += weights["duration"]

        return round(score, 2)
