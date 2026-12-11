#!/usr/bin/env python3
"""
manage_mappings.py — Inspect extracted CSVs and create, edit, diff, or validate
per-dataset column mapping configs in outputs/03_mapping/.

Standard-library only for JSON (default). Optional YAML support when PyYAML is
installed and --format yaml (or a .yaml/.yml path) is specified.

Privacy rule: This script never outputs raw values from columns flagged as PII.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0"
NAMING_CONVENTION = "lowercase_snake_case"
DEFAULT_OUTPUT_DIR = "outputs/03_mapping"

SNAKE_CASE_RE = re.compile(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)*$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
ISO_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?")
INT_RE = re.compile(r"^[+-]?\d+$")
FLOAT_RE = re.compile(r"^[+-]?(?:\d+\.\d*|\.\d+|\d+[eE][+-]?\d+|\d+\.\d*[eE][+-]?\d+)$")

VALID_ROLES = {"transactional", "reference", "metadata"}
VALID_TYPES = {
    "string",
    "integer",
    "float",
    "date",
    "datetime",
    "boolean",
    "categorical",
    "identifier",
    "unknown",
}
VALID_STATUSES = {"confirmed", "auto_proposed", "needs_review"}
VALID_CONFIDENCES = {"high", "medium", "low"}
VALID_REF_CATEGORIES = {
    "geographic",
    "facility",
    "demographic",
    "code_list",
    "epidemiological",
    "metadata",
    "other",
}
VALID_AVAILABILITIES = {"present_in_workspace", "missing_recommended"}

# Common abbreviations -> (proposed_target, is_ambiguous, ambiguity_note, options)
ABBREVIATION_MAP: dict[str, tuple[str, bool, str, list[str]]] = {
    "fname": (
        "first_name",
        True,
        "Abbreviation 'fname' commonly means 'first_name', but could mean 'father_name', 'facility_name', or 'file_name'.",
        ["first_name", "facility_name", "father_name", "file_name"],
    ),
    "f_name": (
        "first_name",
        True,
        "Abbreviation 'f_name' commonly means 'first_name', but could mean 'father_name' or 'facility_name'.",
        ["first_name", "facility_name", "father_name"],
    ),
    "lname": (
        "last_name",
        True,
        "Abbreviation 'lname' commonly means 'last_name', but could mean 'location_name' or 'lab_name'.",
        ["last_name", "location_name", "lab_name"],
    ),
    "l_name": (
        "last_name",
        True,
        "Abbreviation 'l_name' commonly means 'last_name', but could mean 'location_name'.",
        ["last_name", "location_name"],
    ),
    "sname": (
        "surname",
        True,
        "Abbreviation 'sname' could mean 'surname', 'site_name', or 'school_name'.",
        ["surname", "site_name", "school_name"],
    ),
    "dname": (
        "district_name",
        True,
        "Abbreviation 'dname' commonly means 'district_name', but could mean 'department_name', 'doctor_name', or 'disease_name'.",
        ["district_name", "department_name", "doctor_name", "disease_name"],
    ),
    "dist": (
        "district",
        True,
        "Abbreviation 'dist' could mean 'district' or 'distance'.",
        ["district", "district_name", "distance"],
    ),
    "dob": (
        "date_of_birth",
        False,
        "Standard abbreviation for date_of_birth.",
        ["date_of_birth"],
    ),
    "dod": (
        "date_of_death",
        True,
        "Abbreviation 'dod' could mean 'date_of_death' or 'date_of_discharge'.",
        ["date_of_death", "date_of_discharge"],
    ),
    "hz": (
        "health_zone",
        True,
        "Abbreviation 'hz' likely means 'health_zone', confirm expansion.",
        ["health_zone"],
    ),
    "hzone": (
        "health_zone",
        True,
        "Abbreviation 'hzone' likely means 'health_zone', confirm expansion.",
        ["health_zone"],
    ),
    "hosp": (
        "hospital",
        True,
        "Abbreviation 'hosp' could mean 'hospital' (name), 'hospital_id', or 'hospitalised' (boolean).",
        ["hospital", "hospital_name", "hospitalised"],
    ),
    "fac": (
        "facility",
        True,
        "Abbreviation 'fac' could mean 'facility_name' or 'facility_id'.",
        ["facility", "facility_name", "facility_id"],
    ),
    "hf": (
        "health_facility",
        True,
        "Abbreviation 'hf' likely means 'health_facility', confirm expansion.",
        ["health_facility", "health_facility_name", "health_facility_id"],
    ),
    "vax": (
        "vaccination_status",
        True,
        "Abbreviation 'vax' could mean 'vaccination_status', 'vaccinated', or 'vaccine_type'.",
        ["vaccination_status", "vaccinated", "vaccine_type"],
    ),
    "vacc": (
        "vaccination_status",
        True,
        "Abbreviation 'vacc' could mean 'vaccination_status' or 'vaccine_name'.",
        ["vaccination_status", "vaccine_name"],
    ),
    "vac_stat": (
        "vaccination_status",
        True,
        "Abbreviation 'vac_stat' likely means 'vaccination_status', confirm expansion.",
        ["vaccination_status"],
    ),
    "adm_dt": (
        "date_admission",
        True,
        "Abbreviation 'adm_dt' expands to 'date_admission' or 'admission_date'.",
        ["date_admission", "admission_date"],
    ),
    "dt_adm": (
        "date_admission",
        True,
        "Abbreviation 'dt_adm' expands to 'date_admission' or 'admission_date'.",
        ["date_admission", "admission_date"],
    ),
    "ons_dt": (
        "date_onset",
        True,
        "Abbreviation 'ons_dt' expands to 'date_onset' or 'onset_date'.",
        ["date_onset", "onset_date"],
    ),
    "dt_onset": (
        "date_onset",
        True,
        "Abbreviation 'dt_onset' expands to 'date_onset' or 'onset_date'.",
        ["date_onset", "onset_date"],
    ),
    "rep_dt": (
        "date_reporting",
        True,
        "Abbreviation 'rep_dt' expands to 'date_reporting' or 'reporting_date'.",
        ["date_reporting", "reporting_date"],
    ),
    "dt_rep": (
        "date_reporting",
        True,
        "Abbreviation 'dt_rep' expands to 'date_reporting' or 'reporting_date'.",
        ["date_reporting", "reporting_date"],
    ),
    "lat": ("latitude", False, "Standard coordinate abbreviation.", ["latitude"]),
    "lon": ("longitude", False, "Standard coordinate abbreviation.", ["longitude"]),
    "lng": ("longitude", False, "Standard coordinate abbreviation.", ["longitude"]),
    "long": (
        "longitude",
        True,
        "Abbreviation 'long' usually means 'longitude', confirm if geographic.",
        ["longitude"],
    ),
    "pop": (
        "population",
        True,
        "Abbreviation 'pop' usually means 'population', confirm expansion.",
        ["population"],
    ),
    "num": (
        "count",
        True,
        "Generic abbreviation 'num' — clarify what entity is counted or numbered.",
        ["count", "number"],
    ),
    "cnt": (
        "count",
        True,
        "Generic abbreviation 'cnt' — clarify what entity is counted.",
        ["count"],
    ),
    "n": (
        "count",
        True,
        "Single-letter column 'n' — clarify what entity is counted.",
        ["count"],
    ),
}

GENERIC_AMBIGUOUS_COLUMNS: dict[str, str] = {
    "id": "Generic 'id' column — confirm whether to keep 'id' or qualify it (e.g. 'alert_id', 'case_id', 'record_id').",
    "date": "Generic 'date' column — confirm whether to keep 'date' or qualify it (e.g. 'date_vaccination', 'date_alert').",
    "name": "Generic 'name' column — confirm whose/what name this holds.",
    "type": "Generic 'type' column — confirm whether to keep 'type' or qualify it (e.g. 'facility_type', 'case_type').",
    "status": "Generic 'status' column — confirm whether to keep 'status' or qualify it (e.g. 'followup_status').",
    "result": "Generic 'result' column — confirm whether to keep 'result' or qualify it (e.g. 'antibody_test_result').",
    "from": "Generic directional name 'from' — confirm whether to keep 'from' or clarify semantically (e.g. 'naming_case_name', 'source_case_name').",
    "to": "Generic directional name 'to' — confirm whether to keep 'to' or clarify semantically (e.g. 'contact_name').",
    "value": "Generic 'value' column — clarify what measurement or attribute is stored.",
    "code": "Generic 'code' column — clarify what coding system this represents.",
    "flag": "Generic 'flag' column — clarify what condition the flag indicates.",
    "cat": "Opaque abbreviation 'cat' — clarify what category this represents.",
    "grp": "Opaque abbreviation 'grp' — clarify what grouping this represents.",
}

PII_KEYWORDS = {
    "name",
    "fname",
    "f_name",
    "lname",
    "l_name",
    "sname",
    "surname",
    "first_name",
    "last_name",
    "case_name",
    "contact_name",
    "patient_name",
    "named_by",
    "from",
    "to",
    "phone",
    "email",
    "address",
    "dob",
    "date_of_birth",
    "national_id",
    "passport",
    "ssn",
}

GEO_KEYWORDS = {
    "ward",
    "health_zone",
    "district",
    "district_name",
    "region",
    "province",
    "county",
    "municipality",
    "commune",
    "subdistrict",
    "admin",
    "origin",
    "destination",
    "latitude",
    "longitude",
}

FACILITY_KEYWORDS = {
    "hospital",
    "facility",
    "health_facility",
    "clinic",
    "lab",
    "laboratory",
    "site",
}

CODE_LIST_KEYWORDS = {
    "sex",
    "contact_sex",
    "gender",
    "case_type",
    "case_classification",
    "outcome",
    "vaccination_status",
    "status",
    "followup_status",
    "result",
    "test_result",
    "type",
    "facility_type",
    "age_group",
}

METADATA_DATASET_NAMES = {"data_dictionary", "dictionary", "readme", "metadata", "changelog", "notes"}
REFERENCE_DATASET_NAMES = {"facilities", "population", "mobility", "areas", "health_zones", "locations", "wards", "districts"}


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def to_snake_case(raw: str) -> str:
    text = raw.strip()
    # Replace separators with spaces
    text = re.sub(r"[\s\-./\\:;]+", "_", text)
    # Split camelCase / PascalCase boundaries
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    # Remove any non-alphanumeric/underscore chars
    text = re.sub(r"[^a-zA-Z0-9_]", "_", text)
    text = text.lower()
    text = re.sub(r"_+", "_", text).strip("_")
    return text


def is_valid_snake_case(name: str) -> bool:
    return bool(SNAKE_CASE_RE.match(name))


def detect_format(path: Path, explicit_format: str | None = None) -> str:
    if explicit_format:
        return explicit_format.lower()
    suffix = path.suffix.lower()
    if suffix in {".yaml", ".yml"}:
        return "yaml"
    return "json"


def load_config(path: Path) -> dict[str, Any]:
    fmt = detect_format(path)
    raw_text = path.read_text(encoding="utf-8")
    if fmt == "yaml":
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PyYAML is required to read YAML config files. Install pyyaml or use JSON (.json)."
            ) from exc
        data = yaml.safe_load(raw_text)
        if not isinstance(data, dict):
            raise ValueError(f"Expected mapping object at top level of {path}")
        return data
    data = json.loads(raw_text)
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object at top level of {path}")
    return data


def save_config(path: Path, data: dict[str, Any], fmt: str | None = None) -> None:
    chosen_fmt = detect_format(path, fmt)
    path.parent.mkdir(parents=True, exist_ok=True)
    if chosen_fmt == "yaml":
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "PyYAML is required to write YAML config files. Install pyyaml or use JSON (--format json)."
            ) from exc
        serialized = yaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    else:
        serialized = json.dumps(data, indent=2, ensure_ascii=False) + "\n"

    # Atomic write so a failure never leaves a truncated config behind
    fd, tmp_name = tempfile.mkstemp(prefix=".tmp_map_", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(serialized)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def rel_posix(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def parse_bool(value: str) -> bool:
    low = value.strip().lower()
    if low in {"true", "1", "yes", "y"}:
        return True
    if low in {"false", "0", "no", "n"}:
        return False
    raise ValueError(f"Invalid boolean value: {value!r} (expected true/false)")


def load_data_dictionary(folder: Path) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    """Read sibling data_dictionary.csv if present. Returns (table_descs, col_descs)."""
    dd_path = folder / "data_dictionary.csv"
    table_descs: dict[str, str] = {}
    col_descs: dict[tuple[str, str], str] = {}
    if not dd_path.is_file():
        return table_descs, col_descs
    try:
        with dd_path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                return table_descs, col_descs
            fields = {f.strip().lower(): f for f in reader.fieldnames}
            sheet_key = fields.get("sheet") or fields.get("dataset") or fields.get("table")
            col_key = fields.get("column") or fields.get("field") or fields.get("variable")
            desc_key = fields.get("description") or fields.get("definition") or fields.get("notes")
            if not (sheet_key and col_key and desc_key):
                return table_descs, col_descs
            for row in reader:
                sheet = (row.get(sheet_key) or "").strip()
                col = (row.get(col_key) or "").strip()
                desc = (row.get(desc_key) or "").strip()
                if not sheet:
                    continue
                if not col:
                    table_descs[sheet.lower()] = desc
                else:
                    col_descs[(sheet.lower(), col.lower())] = desc
    except OSError:
        pass
    return table_descs, col_descs


def is_likely_pii(source_col: str, target_col: str, dd_desc: str = "") -> bool:
    tokens = set(to_snake_case(source_col).split("_")) | set(target_col.split("_"))
    low_src = source_col.strip().lower()
    low_desc = dd_desc.lower()
    if low_src in PII_KEYWORDS or target_col in PII_KEYWORDS:
        return True
    if any(k in tokens for k in {"surname", "email", "phone", "passport", "ssn"}):
        return True
    if "name" in tokens and not any(
        non_pii in tokens for non_pii in {"district", "ward", "region", "hospital", "facility", "file", "sheet", "column"}
    ):
        return True
    if any(phrase in low_desc for phrase in ("name of the person", "name of the contact", "name of the notified case", "personal data")):
        return True
    return False


def infer_column_type(
    source_col: str,
    target_col: str,
    non_empty_values: list[str],
    distinct_trimmed_lower: set[str],
    row_count: int,
) -> str:
    low_target = target_col.lower()
    if not non_empty_values:
        return "unknown"

    trimmed = [v.strip() for v in non_empty_values]
    bool_vals = {"true", "false", "yes", "no", "t", "f", "0", "1"}

    if low_target == "id" or low_target.endswith("_id"):
        return "identifier"

    if all(v.lower() in {"true", "false", "yes", "no"} for v in trimmed):
        return "boolean"

    if all(ISO_DATE_RE.match(v) for v in trimmed):
        return "date"

    if all(ISO_DATETIME_RE.match(v) for v in trimmed):
        return "datetime"

    if all(INT_RE.match(v) for v in trimmed):
        if low_target.startswith("date_") or low_target.endswith("_date"):
            return "date"
        return "integer"

    if all(INT_RE.match(v) or FLOAT_RE.match(v) for v in trimmed):
        return "float"

    if "date" in low_target.split("_"):
        date_hits = sum(1 for v in trimmed if ISO_DATE_RE.match(v) or ISO_DATETIME_RE.match(v))
        if date_hits / len(trimmed) >= 0.5:
            return "date"

    if low_target in {"age", "contact_age"}:
        # Often numeric with occasional raw units like '2 years'
        return "integer"

    if low_target in {"latitude", "longitude"}:
        return "float"

    # Low cardinality string -> categorical (unless it's clearly a boolean or PII)
    n_distinct = len(distinct_trimmed_lower)
    if (
        low_target in CODE_LIST_KEYWORDS
        or low_target in GEO_KEYWORDS
        or low_target in FACILITY_KEYWORDS
        or (row_count >= 20 and n_distinct <= min(40, max(10, int(row_count * 0.05))))
    ):
        if not all(v.lower() in bool_vals for v in trimmed):
            return "categorical"

    return "string"


def propose_column_mapping(
    dataset_name: str,
    source_col: str,
    dd_desc: str = "",
) -> tuple[str, str, str, list[dict[str, Any]]]:
    """Return (target_column, status, confidence, ambiguities)."""
    ambiguities: list[dict[str, Any]] = []
    raw_clean = source_col.strip()
    low_clean = raw_clean.lower()
    snake = to_snake_case(raw_clean)

    # Check abbreviation table
    if low_clean in ABBREVIATION_MAP:
        proposed, is_ambig, reason, options = ABBREVIATION_MAP[low_clean]
        if is_ambig:
            ambiguities.append(
                {
                    "dataset": dataset_name,
                    "source_column": source_col,
                    "kind": "abbreviation",
                    "reason": reason,
                    "options": options,
                    "recommended": proposed,
                    "data_dictionary": dd_desc or None,
                }
            )
            return proposed, "needs_review", "medium", ambiguities
        return proposed, "auto_proposed", "high", ambiguities

    # Check invalid snake_case after auto conversion
    if not is_valid_snake_case(snake):
        fallback = f"col_{snake}" if snake else "unnamed_column"
        ambiguities.append(
            {
                "dataset": dataset_name,
                "source_column": source_col,
                "kind": "invalid_identifier",
                "reason": f"Column header {source_col!r} cannot cleanly convert to lowercase snake_case without renaming.",
                "options": [fallback],
                "recommended": fallback,
                "data_dictionary": dd_desc or None,
            }
        )
        return fallback, "needs_review", "low", ambiguities

    # Check generic ambiguous names
    if snake in GENERIC_AMBIGUOUS_COLUMNS:
        opts = [snake]
        if snake == "id":
            opts.extend([f"{dataset_name}_id", "alert_id", "record_id"])
        elif snake == "date":
            opts.extend([f"date_{dataset_name}", f"{dataset_name}_date"])
        elif snake == "from":
            opts.extend(["naming_case_name", "source_case_name"])
        elif snake == "to":
            opts.extend(["contact_name", "target_name"])
        elif snake == "type":
            opts.extend([f"{dataset_name}_type"])
        elif snake == "status":
            opts.extend(["followup_status", f"{dataset_name}_status"])
        elif snake == "result":
            opts.extend(["test_result", "antibody_test_result"])
        ambiguities.append(
            {
                "dataset": dataset_name,
                "source_column": source_col,
                "kind": "generic_name",
                "reason": GENERIC_AMBIGUOUS_COLUMNS[snake],
                "options": list(dict.fromkeys(opts)),
                "recommended": opts[0],
                "data_dictionary": dd_desc or None,
            }
        )
        return snake, "needs_review", "medium", ambiguities

    # Column matches dataset name exactly (e.g. alerts.alerts, population.population)
    if snake == dataset_name:
        count_opt = f"{snake}_count" if snake.endswith("s") else f"{snake}_value"
        ambiguities.append(
            {
                "dataset": dataset_name,
                "source_column": source_col,
                "kind": "same_as_dataset_name",
                "reason": f"Column {source_col!r} has the same name as dataset {dataset_name!r}; confirm whether to keep '{snake}' or rename to '{count_opt}'.",
                "options": [snake, count_opt],
                "recommended": snake,
                "data_dictionary": dd_desc or None,
            }
        )
        return snake, "needs_review", "medium", ambiguities

    # Context-dependent semantics surfaced by data dictionary (e.g. naming case's ward)
    if dd_desc and "naming case" in dd_desc.lower() and snake in {"ward", "health_zone"}:
        qualified = f"naming_case_{snake}"
        ambiguities.append(
            {
                "dataset": dataset_name,
                "source_column": source_col,
                "kind": "context_dependent_semantics",
                "reason": f"Data dictionary describes '{source_col}' in '{dataset_name}' as '{dd_desc}', which refers to the naming case rather than the row subject (contact/participant).",
                "options": [snake, qualified],
                "recommended": qualified,
                "data_dictionary": dd_desc,
            }
        )
        return snake, "needs_review", "medium", ambiguities

    # Unambiguous snake_case or clean case/separator normalisation
    confidence = "high" if raw_clean == snake else "medium"
    return snake, "auto_proposed", confidence, ambiguities


def inspect_csv_file(
    csv_path: Path,
    project_root: Path,
    table_descs: dict[str, str],
    col_descs: dict[tuple[str, str], str],
) -> dict[str, Any]:
    dataset_name = to_snake_case(csv_path.stem) or csv_path.stem.lower()
    if dataset_name in METADATA_DATASET_NAMES:
        role = "metadata"
    elif dataset_name in REFERENCE_DATASET_NAMES:
        role = "reference"
    else:
        role = "transactional"

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        try:
            headers = next(reader)
        except StopIteration:
            return {
                "dataset_name": dataset_name,
                "source_file": rel_posix(csv_path, project_root),
                "dataset_role": role,
                "description": table_descs.get(dataset_name, ""),
                "row_count": 0,
                "column_count": 0,
                "columns": [],
                "ambiguities": [
                    {
                        "dataset": dataset_name,
                        "source_column": None,
                        "kind": "empty_file",
                        "reason": "CSV file has no header row.",
                        "options": ["skip"],
                        "recommended": "skip",
                    }
                ],
            }

        n_cols = len(headers)
        non_empty_samples: list[list[str]] = [[] for _ in range(n_cols)]
        null_counts = [0] * n_cols
        ws_counts = [0] * n_cols
        raw_distinct: list[set[str]] = [set() for _ in range(n_cols)]
        norm_distinct: list[set[str]] = [set() for _ in range(n_cols)]
        row_count = 0

        for row in reader:
            row_count += 1
            for i in range(n_cols):
                val = row[i] if i < len(row) else ""
                if val == "":
                    null_counts[i] += 1
                else:
                    if val != val.strip():
                        ws_counts[i] += 1
                    if len(non_empty_samples[i]) < 5000:
                        non_empty_samples[i].append(val)
                    if len(raw_distinct[i]) < 500:
                        raw_distinct[i].add(val)
                    if len(norm_distinct[i]) < 500:
                        norm_distinct[i].add(val.strip().lower())

    columns_info: list[dict[str, Any]] = []
    ambiguities: list[dict[str, Any]] = []
    seen_targets: dict[str, list[str]] = {}

    if role == "metadata":
        ambiguities.append(
            {
                "dataset": dataset_name,
                "source_column": None,
                "kind": "metadata_sheet",
                "reason": f"'{csv_path.name}' appears to be a metadata/documentation sheet rather than a data table.",
                "options": ["skip_mapping", "map_as_metadata"],
                "recommended": "skip_mapping",
            }
        )

    for i, header in enumerate(headers):
        dd_desc = col_descs.get((dataset_name, header.strip().lower()), "")
        target, status, confidence, col_ambigs = propose_column_mapping(dataset_name, header, dd_desc)
        ambiguities.extend(col_ambigs)
        seen_targets.setdefault(target, []).append(header)

        pii = is_likely_pii(header, target, dd_desc)
        inferred_type = infer_column_type(
            header,
            target,
            non_empty_samples[i],
            norm_distinct[i],
            row_count,
        )
        has_case_or_ws_variants = (
            len(raw_distinct[i]) > len(norm_distinct[i]) or ws_counts[i] > 0
        )

        notes_parts: list[str] = []
        if dd_desc:
            notes_parts.append(dd_desc)
        if ws_counts[i] > 0:
            notes_parts.append(f"Observed {ws_counts[i]} value(s) with leading/trailing whitespace.")
        if has_case_or_ws_variants and not pii and inferred_type == "categorical":
            notes_parts.append(
                f"Observed {len(raw_distinct[i])} raw distinct values collapsing to {len(norm_distinct[i])} case/whitespace-normalised values (possible inconsistent coding)."
            )

        columns_info.append(
            {
                "source_column": header,
                "target_column": target,
                "inferred_type": inferred_type,
                "nullable": null_counts[i] > 0,
                "null_count": null_counts[i],
                "distinct_raw_count": len(raw_distinct[i]),
                "distinct_normalised_count": len(norm_distinct[i]),
                "whitespace_issue_count": ws_counts[i],
                "has_case_or_ws_variants": has_case_or_ws_variants,
                "contains_pii": pii,
                "status": status,
                "confidence": confidence,
                "reference_dataset": None,
                "notes": " ".join(notes_parts),
            }
        )

    # Check post-normalisation collisions
    for target, sources in seen_targets.items():
        if len(sources) > 1:
            ambiguities.append(
                {
                    "dataset": dataset_name,
                    "source_column": ", ".join(sources),
                    "kind": "target_collision",
                    "reason": f"Multiple source columns ({sources}) normalise to the same target '{target}'.",
                    "options": [f"Rename one of {sources} explicitly"],
                    "recommended": "Ask user to disambiguate both columns",
                }
            )
            for col_entry in columns_info:
                if col_entry["target_column"] == target:
                    col_entry["status"] = "needs_review"
                    col_entry["confidence"] = "low"

    return {
        "dataset_name": dataset_name,
        "source_file": rel_posix(csv_path, project_root),
        "dataset_role": role,
        "description": table_descs.get(dataset_name, ""),
        "row_count": row_count,
        "column_count": n_cols,
        "columns": columns_info,
        "ambiguities": ambiguities,
    }


def detect_cross_dataset_ambiguities(profiles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ambiguities: list[dict[str, Any]] = []
    by_name = {p["dataset_name"]: p for p in profiles if p["dataset_role"] != "metadata"}

    # Check date naming style consistency (date_* vs *_date)
    date_prefix = []
    date_suffix = []
    for ds, prof in by_name.items():
        for col in prof["columns"]:
            t = col["target_column"]
            if t.startswith("date_"):
                date_prefix.append(f"{ds}.{t}")
            elif t.endswith("_date"):
                date_suffix.append(f"{ds}.{t}")
    if date_prefix and date_suffix:
        ambiguities.append(
            {
                "dataset": "_cross_dataset",
                "source_column": None,
                "kind": "naming_style_mismatch",
                "reason": f"Mixed date naming styles across datasets: prefix 'date_*' ({len(date_prefix)} cols) vs suffix '*_date' ({len(date_suffix)} cols).",
                "options": ["Standardise on date_<event>", "Standardise on <event>_date", "Keep source style"],
                "recommended": "Standardise on date_<event>",
            }
        )

    # Check age/sex vs contact_age/contact_sex across contact/serosurvey-like tables
    has_prefixed = any(
        c["target_column"] in {"contact_age", "contact_sex"}
        for p in by_name.values()
        for c in p["columns"]
    )
    has_unprefixed_with_contact_name = [
        ds
        for ds, p in by_name.items()
        if any(c["target_column"] == "contact_name" for c in p["columns"])
        and any(c["target_column"] in {"age", "sex"} for c in p["columns"])
    ]
    if has_prefixed and has_unprefixed_with_contact_name:
        ambiguities.append(
            {
                "dataset": "_cross_dataset",
                "source_column": "age, sex vs contact_age, contact_sex",
                "kind": "cross_dataset_harmonisation",
                "reason": (
                    f"Datasets {has_unprefixed_with_contact_name} represent contacts with unprefixed 'age'/'sex', "
                    "while another dataset uses 'contact_age'/'contact_sex'."
                ),
                "options": [
                    "Keep 'age'/'sex' and 'contact_age'/'contact_sex' as-is",
                    "Harmonise both to 'contact_age'/'contact_sex'",
                    "Harmonise both to 'age'/'sex'",
                ],
                "recommended": "Keep source distinction or align with downstream cleaning convention",
            }
        )

    # Check case/contact person-name columns across tables
    person_link_cols = []
    for ds, p in by_name.items():
        for c in p["columns"]:
            if c["target_column"] in {"case_name", "from", "named_by", "to", "contact_name"}:
                person_link_cols.append(f"{ds}.{c['source_column']}")
    if len(person_link_cols) >= 3:
        ambiguities.append(
            {
                "dataset": "_cross_dataset",
                "source_column": ", ".join(person_link_cols),
                "kind": "cross_dataset_entity_naming",
                "reason": (
                    "The same entities (cases and contacts) use different column names across sheets "
                    f"({', '.join(person_link_cols)}). Confirm whether to harmonise them across configs or keep sheet-specific names."
                ),
                "options": [
                    "Harmonise naming case column (e.g. 'case_name') and contact column ('contact_name') across sheets",
                    "Keep each sheet's original naming",
                ],
                "recommended": "Ask user whether downstream scripts expect harmonised or sheet-specific names",
            }
        )

    return ambiguities


def discover_sibling_reference_files(csv_dir: Path, raw_dir: Path | None, project_root: Path) -> dict[str, str]:
    """Find supporting reference files (geojson, reference CSVs) near the extract."""
    found: dict[str, str] = {}
    search_dirs: list[Path] = [csv_dir]
    if raw_dir and raw_dir.is_dir():
        search_dirs.append(raw_dir)
    else:
        # Typical layout: <raw_dir>/extracted_files/<workbook_name>/
        if csv_dir.parent.name == "extracted_files" and csv_dir.parent.parent.is_dir():
            search_dirs.append(csv_dir.parent.parent)
        elif csv_dir.parent.is_dir():
            search_dirs.append(csv_dir.parent)

    for folder in search_dirs:
        for item in sorted(folder.iterdir(), key=lambda p: p.name):
            if not item.is_file() or item.name.startswith((".", "_", "~$")):
                continue
            ext = item.suffix.lower()
            stem = to_snake_case(item.stem)
            if ext in {".geojson", ".json"}:
                found[stem] = rel_posix(item, project_root)
            elif ext == ".csv" and (stem in REFERENCE_DATASET_NAMES or stem in METADATA_DATASET_NAMES):
                found[stem] = rel_posix(item, project_root)
    return found


def suggest_reference_datasets(
    profiles: list[dict[str, Any]],
    sibling_refs: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """
    Generate consolidated reference dataset suggestions AND per-dataset suggestions
    based on structural observations in the extracted CSVs.
    """
    consolidated: list[dict[str, Any]] = []
    per_dataset: dict[str, list[dict[str, Any]]] = {p["dataset_name"]: [] for p in profiles}

    geo_links: dict[str, list[str]] = {}
    ward_messy_datasets: list[str] = []
    facility_links: dict[str, list[str]] = {}
    demo_links: dict[str, list[str]] = {}
    code_list_obs: dict[str, list[tuple[str, dict[str, Any]]]] = {}
    mobility_present = False
    pii_join_risk_datasets: list[str] = []

    for prof in profiles:
        ds = prof["dataset_name"]
        if prof["dataset_role"] == "metadata":
            continue
        if ds == "mobility":
            mobility_present = True
        for col in prof["columns"]:
            t = col["target_column"]
            if t in GEO_KEYWORDS:
                geo_links.setdefault(ds, []).append(t)
                if col["has_case_or_ws_variants"] or col["whitespace_issue_count"] > 0:
                    if ds not in ward_messy_datasets:
                        ward_messy_datasets.append(ds)
            if t in FACILITY_KEYWORDS:
                facility_links.setdefault(ds, []).append(t)
            if t in {"age", "contact_age", "age_group", "population", "doses", "alerts"}:
                demo_links.setdefault(ds, []).append(t)
            if t in CODE_LIST_KEYWORDS and ds not in REFERENCE_DATASET_NAMES:
                code_list_obs.setdefault(t, []).append((ds, col))
            if t in {"from", "to", "named_by", "contact_name", "case_name"}:
                if ds not in pii_join_risk_datasets:
                    pii_join_risk_datasets.append(ds)

    # 1. Geographic / administrative boundaries & hierarchy
    if geo_links:
        existing_geo = [
            path for key, path in sibling_refs.items() if key in {"areas", "health_zones", "wards", "districts", "admin_boundaries"}
        ]
        if existing_geo:
            for key, path in sorted(sibling_refs.items()):
                if key in {"areas", "health_zones", "wards", "districts", "admin_boundaries"}:
                    entry = {
                        "name": key,
                        "category": "geographic",
                        "availability": "present_in_workspace",
                        "existing_source": path,
                        "linked_datasets": sorted(geo_links.keys()),
                        "reason": (
                            f"Geographic columns appear in {len(geo_links)} dataset(s) ({', '.join(sorted(geo_links.keys()))}). "
                            f"Use '{path}' to validate canonical administrative unit names, hierarchy, and spatial joins."
                        ),
                        "suggested_fields": ["ward", "health_zone", "population", "area_km2"],
                    }
                    consolidated.append(entry)
                    for ds, cols in geo_links.items():
                        per_dataset[ds].append(
                            {
                                "name": key,
                                "category": "geographic",
                                "availability": "present_in_workspace",
                                "existing_source": path,
                                "linked_columns": sorted(set(cols)),
                                "reason": f"Validates geographic column(s) {', '.join(sorted(set(cols)))} against '{path}'.",
                                "suggested_fields": ["ward", "health_zone", "population", "area_km2"],
                            }
                        )
        else:
            entry = {
                "name": "admin_boundaries",
                "category": "geographic",
                "availability": "missing_recommended",
                "existing_source": None,
                "linked_datasets": sorted(geo_links.keys()),
                "reason": (
                    f"Geographic columns appear in {len(geo_links)} dataset(s) ({', '.join(sorted(geo_links.keys()))}), "
                    "but no boundary or administrative-unit master file was found nearby."
                ),
                "suggested_fields": ["admin_code", "admin_name", "parent_admin_name", "population", "geometry"],
            }
            consolidated.append(entry)
            for ds, cols in geo_links.items():
                per_dataset[ds].append(
                    {
                        "name": "admin_boundaries",
                        "category": "geographic",
                        "availability": "missing_recommended",
                        "existing_source": None,
                        "linked_columns": sorted(set(cols)),
                        "reason": f"Geographic column(s) {', '.join(sorted(set(cols)))} need an authoritative admin-unit lookup.",
                        "suggested_fields": ["admin_code", "admin_name", "parent_admin_name", "population"],
                    }
                )

        if ward_messy_datasets:
            alias_entry = {
                "name": "geographic_name_aliases",
                "category": "code_list",
                "availability": "missing_recommended",
                "existing_source": None,
                "linked_datasets": sorted(ward_messy_datasets),
                "reason": (
                    f"Leading/trailing whitespace or casing/spelling variants were observed in geographic columns of "
                    f"{', '.join(sorted(ward_messy_datasets))}. A raw-to-canonical alias lookup table is recommended for cleaning."
                ),
                "suggested_fields": ["raw_value", "canonical_name", "admin_level"],
            }
            consolidated.append(alias_entry)
            for ds in ward_messy_datasets:
                per_dataset[ds].append(
                    {
                        "name": "geographic_name_aliases",
                        "category": "code_list",
                        "availability": "missing_recommended",
                        "existing_source": None,
                        "linked_columns": sorted(set(geo_links.get(ds, []))),
                        "reason": "Whitespace or casing/spelling variants observed in geographic column(s); alias lookup recommended for cleaning.",
                        "suggested_fields": ["raw_value", "canonical_name", "admin_level"],
                    }
                )

    # 2. Facilities master registry
    if facility_links:
        fac_path = sibling_refs.get("facilities")
        avail = "present_in_workspace" if fac_path else "missing_recommended"
        entry = {
            "name": "facilities",
            "category": "facility",
            "availability": avail,
            "existing_source": fac_path,
            "linked_datasets": sorted(facility_links.keys()),
            "reason": (
                f"Facility/hospital columns appear in {', '.join(sorted(facility_links.keys()))}. "
                + (
                    f"Master list is present at '{fac_path}'."
                    if fac_path
                    else "No master facility registry found; create or source one to validate facility names and capacities."
                )
            ),
            "suggested_fields": ["hospital", "ward", "type", "beds", "longitude", "latitude"],
        }
        consolidated.append(entry)
        for ds, cols in facility_links.items():
            if ds == "facilities":
                continue
            per_dataset[ds].append(
                {
                    "name": "facilities",
                    "category": "facility",
                    "availability": avail,
                    "existing_source": fac_path,
                    "linked_columns": sorted(set(cols)),
                    "reason": f"Validates facility column(s) {', '.join(sorted(set(cols)))} against the facility registry.",
                    "suggested_fields": ["hospital", "ward", "type", "beds"],
                }
            )

    # 3. Population / demographic denominators
    if demo_links:
        pop_path = sibling_refs.get("population")
        avail = "present_in_workspace" if pop_path else "missing_recommended"
        entry = {
            "name": "population",
            "category": "demographic",
            "availability": avail,
            "existing_source": pop_path,
            "linked_datasets": sorted(demo_links.keys()),
            "reason": (
                f"Age, dose, or alert counts appear in {', '.join(sorted(demo_links.keys()))}. "
                + (
                    f"Population denominator sheet is present at '{pop_path}'."
                    if pop_path
                    else "No census/population denominator table found; needed for incidence and coverage rates."
                )
            ),
            "suggested_fields": ["ward", "age_group", "population"],
        }
        consolidated.append(entry)
        for ds, cols in demo_links.items():
            if ds == "population":
                continue
            per_dataset[ds].append(
                {
                    "name": "population",
                    "category": "demographic",
                    "availability": avail,
                    "existing_source": pop_path,
                    "linked_columns": sorted(set(cols)),
                    "reason": "Provides demographic denominators and standard age bands for rates and validation.",
                    "suggested_fields": ["ward", "age_group", "population"],
                }
            )

    # 4. Mobility reference sheet if present
    if mobility_present and "mobility" in sibling_refs:
        consolidated.append(
            {
                "name": "mobility",
                "category": "epidemiological",
                "availability": "present_in_workspace",
                "existing_source": sibling_refs["mobility"],
                "linked_datasets": ["mobility"],
                "reason": "Inter-ward contact/mobility matrix present in the extract; origin and destination keys must match geographic reference names.",
                "suggested_fields": ["origin", "destination", "share_of_contacts"],
            }
        )

    # 5. Controlled vocabulary / code-list lookup tables
    for col_name, observations in sorted(code_list_obs.items()):
        messy = [
            ds
            for ds, c in observations
            if c["has_case_or_ws_variants"] or c["whitespace_issue_count"] > 0 or c["distinct_raw_count"] > 10
        ]
        datasets_list = sorted({ds for ds, _ in observations})
        ref_name = f"{col_name}_code_list"
        detail = (
            f"Messy variants or whitespace issues observed in {', '.join(sorted(set(messy)))}."
            if messy
            else "Controlled categorical domain should be locked to an explicit allowed-values table."
        )
        entry = {
            "name": ref_name,
            "category": "code_list",
            "availability": "missing_recommended",
            "existing_source": None,
            "linked_datasets": datasets_list,
            "reason": f"Categorical column '{col_name}' appears in {', '.join(datasets_list)}. {detail}",
            "suggested_fields": ["raw_value", "standard_code", "label", "notes"],
        }
        consolidated.append(entry)
        for ds in datasets_list:
            per_dataset[ds].append(
                {
                    "name": ref_name,
                    "category": "code_list",
                    "availability": "missing_recommended",
                    "existing_source": None,
                    "linked_columns": [col_name],
                    "reason": f"Standardises allowed values and raw variants for '{col_name}'. {detail}",
                    "suggested_fields": ["raw_value", "standard_code", "label"],
                }
            )

    # 6. Data dictionary metadata
    if "data_dictionary" in sibling_refs:
        consolidated.append(
            {
                "name": "data_dictionary",
                "category": "metadata",
                "availability": "present_in_workspace",
                "existing_source": sibling_refs["data_dictionary"],
                "linked_datasets": sorted(p["dataset_name"] for p in profiles if p["dataset_role"] != "metadata"),
                "reason": "Accompanying data dictionary sheet provides authoritative column definitions and domain constraints.",
                "suggested_fields": ["sheet", "column", "description"],
            }
        )

    # 7. Note on fragile person-name cross-table joins
    if len(pii_join_risk_datasets) >= 2:
        consolidated.append(
            {
                "name": "entity_linkage_rules",
                "category": "metadata",
                "availability": "missing_recommended",
                "existing_source": None,
                "linked_datasets": sorted(pii_join_risk_datasets),
                "reason": (
                    f"Multiple datasets ({', '.join(sorted(pii_join_risk_datasets))}) link individuals by person name rather than a shared stable ID. "
                    "A documented entity-linkage / deduplication reference rule is recommended downstream."
                ),
                "suggested_fields": ["source_dataset", "target_dataset", "join_columns", "matching_rule"],
            }
        )

    return consolidated, per_dataset


def validate_config_dict(
    config: dict[str, Any],
    project_root: Path,
    strict: bool = False,
    check_sources: bool = False,
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings)."""
    errors: list[str] = []
    warnings: list[str] = []

    required_top = [
        "schema_version",
        "dataset_name",
        "source_file",
        "dataset_role",
        "created_at",
        "updated_at",
        "naming_convention",
        "columns",
        "reference_datasets",
        "decisions",
    ]
    for field in required_top:
        if field not in config:
            errors.append(f"Missing required top-level field: '{field}'")

    ds_name = config.get("dataset_name", "")
    if not isinstance(ds_name, str) or not is_valid_snake_case(ds_name):
        errors.append(f"'dataset_name' must be lowercase snake_case, got {ds_name!r}")

    role = config.get("dataset_role")
    if role not in VALID_ROLES:
        errors.append(f"'dataset_role' must be one of {sorted(VALID_ROLES)}, got {role!r}")

    if config.get("naming_convention") != NAMING_CONVENTION:
        warnings.append(
            f"'naming_convention' is {config.get('naming_convention')!r} (expected {NAMING_CONVENTION!r})"
        )

    columns = config.get("columns")
    if not isinstance(columns, list):
        errors.append("'columns' must be a list")
        columns = []

    seen_sources: set[str] = set()
    seen_targets: set[str] = set()
    needs_review_cols: list[str] = []

    for idx, col in enumerate(columns):
        if not isinstance(col, dict):
            errors.append(f"columns[{idx}] must be an object")
            continue
        src = col.get("source_column")
        tgt = col.get("target_column")
        if not isinstance(src, str) or not src:
            errors.append(f"columns[{idx}] missing non-empty 'source_column'")
        else:
            if src in seen_sources:
                errors.append(f"Duplicate 'source_column': {src!r}")
            seen_sources.add(src)

        if not isinstance(tgt, str) or not is_valid_snake_case(tgt):
            errors.append(
                f"columns[{idx}] ('{src}'): 'target_column' {tgt!r} is not valid lowercase snake_case"
            )
        else:
            if tgt in seen_targets:
                errors.append(f"Duplicate 'target_column': {tgt!r}")
            seen_targets.add(tgt)

        ctype = col.get("inferred_type")
        if ctype not in VALID_TYPES:
            errors.append(f"columns[{idx}] ('{src}'): invalid 'inferred_type' {ctype!r}")

        status = col.get("status")
        if status not in VALID_STATUSES:
            errors.append(f"columns[{idx}] ('{src}'): invalid 'status' {status!r}")
        elif status == "needs_review":
            needs_review_cols.append(str(src))

        conf = col.get("confidence")
        if conf not in VALID_CONFIDENCES:
            errors.append(f"columns[{idx}] ('{src}'): invalid 'confidence' {conf!r}")

        if not isinstance(col.get("nullable"), bool):
            errors.append(f"columns[{idx}] ('{src}'): 'nullable' must be boolean")
        if not isinstance(col.get("contains_pii"), bool):
            errors.append(f"columns[{idx}] ('{src}'): 'contains_pii' must be boolean")
        # optional (schema 1.1): what the column means, for the published dataset's schema.json
        role = col.get("semantic_role")
        if role is not None and (not isinstance(role, str) or not re.match(r"^[a-z][a-z0-9_]*$", role)):
            errors.append(f"columns[{idx}] ('{src}'): 'semantic_role' must be a role name from pipeline-harness/references/roles.yaml")
        link = col.get("links_to")
        if link is not None and (not isinstance(link, str) or not re.match(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$", link)):
            errors.append(f"columns[{idx}] ('{src}'): 'links_to' must be '<dataset>.<target_column>'")

    if needs_review_cols:
        msg = f"{len(needs_review_cols)} column(s) still have status 'needs_review': {', '.join(needs_review_cols)}"
        if strict:
            errors.append(msg)
        else:
            warnings.append(msg)

    refs = config.get("reference_datasets", [])
    if not isinstance(refs, list):
        errors.append("'reference_datasets' must be a list")
    else:
        for idx, ref in enumerate(refs):
            if not isinstance(ref, dict):
                errors.append(f"reference_datasets[{idx}] must be an object")
                continue
            if ref.get("category") not in VALID_REF_CATEGORIES:
                errors.append(f"reference_datasets[{idx}]: invalid category {ref.get('category')!r}")
            if ref.get("availability") not in VALID_AVAILABILITIES:
                errors.append(f"reference_datasets[{idx}]: invalid availability {ref.get('availability')!r}")

    if check_sources and isinstance(config.get("source_file"), str) and config["source_file"]:
        src_path = Path(config["source_file"])
        if not src_path.is_absolute():
            src_path = project_root / src_path
        if not src_path.is_file():
            warnings.append(f"Source CSV not found at {config['source_file']!r}")
        else:
            with src_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.reader(handle)
                csv_headers = next(reader, [])
            csv_set = set(csv_headers)
            added = [h for h in csv_headers if h not in seen_sources]
            removed = [s for s in seen_sources if s not in csv_set]
            if added:
                warnings.append(f"Source CSV has unmapped column(s): {', '.join(added)}")
            if removed:
                warnings.append(f"Config has column(s) missing from source CSV: {', '.join(removed)}")

    return errors, warnings


def parse_kv_pairs(pairs: list[str] | None, sep: str = "=") -> dict[str, str]:
    result: dict[str, str] = {}
    if not pairs:
        return result
    for item in pairs:
        if sep not in item:
            raise ValueError(f"Expected KEY{sep}VALUE, got {item!r}")
        k, v = item.split(sep, 1)
        result[k.strip()] = v.strip()
    return result


def parse_decision(raw: str) -> dict[str, str]:
    parts = [p.strip() for p in raw.split("|")]
    if len(parts) == 3:
        topic, ambiguity, decision = parts
    elif len(parts) == 2:
        topic, decision = parts
        ambiguity = "Clarified with user"
    else:
        topic = "general"
        ambiguity = "Clarified with user"
        decision = raw.strip()
    return {
        "decided_at": utc_now(),
        "topic": topic,
        "ambiguity": ambiguity,
        "decision": decision,
    }


# --------------------------- Subcommands ---------------------------


def cmd_inspect(args: argparse.Namespace) -> int:
    target = Path(args.path)
    project_root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    raw_dir = Path(args.raw_dir) if args.raw_dir else None

    if target.is_file():
        csv_files = [target]
        csv_dir = target.parent
    elif target.is_dir():
        csv_dir = target
        csv_files = sorted(
            [
                p
                for p in target.iterdir()
                if p.is_file() and p.suffix.lower() == ".csv" and not p.name.startswith((".", "_"))
            ],
            key=lambda p: p.name,
        )
    else:
        print(f"Error: path not found: {target}", file=sys.stderr)
        return 1

    if not csv_files:
        print(f"Error: no CSV files found in {target}", file=sys.stderr)
        return 1

    table_descs, col_descs = load_data_dictionary(csv_dir)
    sibling_refs = discover_sibling_reference_files(csv_dir, raw_dir, project_root)

    profiles = [inspect_csv_file(p, project_root, table_descs, col_descs) for p in csv_files]
    cross_ambiguities = detect_cross_dataset_ambiguities(profiles)
    consolidated_refs, per_ds_refs = suggest_reference_datasets(profiles, sibling_refs)

    for prof in profiles:
        prof["suggested_reference_datasets"] = per_ds_refs.get(prof["dataset_name"], [])

    report = {
        "inspected_at": utc_now(),
        "source_path": rel_posix(target, project_root),
        "dataset_count": len(profiles),
        "sibling_reference_files": sibling_refs,
        "datasets": profiles,
        "cross_dataset_ambiguities": cross_ambiguities,
        "suggested_reference_datasets": consolidated_refs,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    # Human-readable summary (no PII cell values ever printed)
    print(f"Inspected: {report['source_path']} ({len(profiles)} CSV file(s))")
    print("=" * 72)
    for prof in profiles:
        ambig_n = len(prof["ambiguities"])
        print(
            f"- {prof['dataset_name']} ({prof['dataset_role']}): "
            f"{prof['row_count']} rows, {prof['column_count']} cols, {ambig_n} ambiguity flag(s)"
        )
        for col in prof["columns"]:
            flags = []
            if col["contains_pii"]:
                flags.append("PII")
            if col["status"] == "needs_review":
                flags.append("NEEDS_REVIEW")
            if col["whitespace_issue_count"] > 0:
                flags.append(f"ws:{col['whitespace_issue_count']}")
            flag_str = f" [{' '.join(flags)}]" if flags else ""
            print(
                f"    {col['source_column']} -> {col['target_column']} "
                f"({col['inferred_type']}, nulls:{col['null_count']}){flag_str}"
            )

    all_ambigs = [a for p in profiles for a in p["ambiguities"]] + cross_ambiguities
    print("\nAmbiguities requiring user decision:", len(all_ambigs))
    print("-" * 72)
    for idx, amb in enumerate(all_ambigs, start=1):
        col_label = f".{amb['source_column']}" if amb.get("source_column") else ""
        print(f"{idx}. [{amb['dataset']}{col_label}] ({amb['kind']}) {amb['reason']}")
        if amb.get("options"):
            print(f"   Options: {', '.join(amb['options'])} (recommended: {amb.get('recommended')})")

    print("\nSuggested reference datasets:", len(consolidated_refs))
    print("-" * 72)
    for ref in consolidated_refs:
        loc = f" -> {ref['existing_source']}" if ref.get("existing_source") else ""
        print(
            f"- {ref['name']} [{ref['category']} | {ref['availability']}{loc}]: "
            f"{ref['reason']}"
        )

    return 0


def interactive_edit_columns(config: dict[str, Any]) -> None:
    print(f"\nInteractive editor for dataset '{config['dataset_name']}' (press Enter to keep current value)")
    print("-" * 72)
    new_role = input(f"Dataset role [{config['dataset_role']}] ({'/'.join(sorted(VALID_ROLES))}): ").strip()
    if new_role:
        if new_role not in VALID_ROLES:
            raise ValueError(f"Invalid role: {new_role}")
        config["dataset_role"] = new_role

    new_desc = input(f"Description [{config.get('description', '')}]: ").strip()
    if new_desc:
        config["description"] = new_desc

    for col in config["columns"]:
        print(f"\nSource column: {col['source_column']} (status: {col['status']}, type: {col['inferred_type']})")
        tgt = input(f"  target_column [{col['target_column']}]: ").strip()
        if tgt:
            if not is_valid_snake_case(tgt):
                raise ValueError(f"Invalid snake_case target_column: {tgt!r}")
            if tgt != col["target_column"]:
                col["target_column"] = tgt
                col["status"] = "confirmed"
                col["confidence"] = "high"

        ctype = input(f"  inferred_type [{col['inferred_type']}]: ").strip()
        if ctype:
            if ctype not in VALID_TYPES:
                raise ValueError(f"Invalid type: {ctype!r}")
            col["inferred_type"] = ctype

        pii_raw = input(f"  contains_pii [{'true' if col['contains_pii'] else 'false'}]: ").strip()
        if pii_raw:
            col["contains_pii"] = parse_bool(pii_raw)

        ref_raw = input(f"  reference_dataset [{col.get('reference_dataset') or ''}]: ").strip()
        if ref_raw:
            col["reference_dataset"] = None if ref_raw.lower() == "none" else ref_raw

        st_raw = input(f"  status [{col['status']}] (confirmed/auto_proposed/needs_review): ").strip()
        if st_raw:
            if st_raw not in VALID_STATUSES:
                raise ValueError(f"Invalid status: {st_raw!r}")
            col["status"] = st_raw

        note_raw = input(f"  notes [{col.get('notes', '')}]: ").strip()
        if note_raw:
            col["notes"] = note_raw

    while True:
        add_more = input("\nAdd a new column mapping? [y/N]: ").strip().lower()
        if add_more not in {"y", "yes"}:
            break
        src = input("  source_column: ").strip()
        default_tgt = to_snake_case(src)
        tgt = input(f"  target_column [{default_tgt}]: ").strip() or default_tgt
        if not is_valid_snake_case(tgt):
            raise ValueError(f"Invalid snake_case target_column: {tgt!r}")
        ctype = input("  inferred_type [string]: ").strip() or "string"
        nullable = parse_bool(input("  nullable [true]: ").strip() or "true")
        pii = parse_bool(input("  contains_pii [false]: ").strip() or "false")
        ref_val = input("  reference_dataset [none]: ").strip()
        note_val = input("  notes []: ").strip()
        config["columns"].append(
            {
                "source_column": src,
                "target_column": tgt,
                "inferred_type": ctype,
                "nullable": nullable,
                "contains_pii": pii,
                "status": "confirmed",
                "confidence": "high",
                "reference_dataset": None if not ref_val or ref_val.lower() == "none" else ref_val,
                "notes": note_val,
            }
        )


def cmd_create(args: argparse.Namespace) -> int:
    project_root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    out_dir = Path(args.output_dir)
    fmt = args.format.lower()
    ext = ".yaml" if fmt == "yaml" else ".json"

    map_overrides = parse_kv_pairs(args.map, "=")
    type_overrides = parse_kv_pairs(args.type, "=")
    status_overrides = parse_kv_pairs(args.status, "=")
    pii_overrides = {k: parse_bool(v) for k, v in parse_kv_pairs(args.pii, "=").items()}
    ref_overrides = parse_kv_pairs(args.ref, "=")
    note_overrides = parse_kv_pairs(args.note, "=")

    now = utc_now()
    columns: list[dict[str, Any]] = []
    ref_suggestions: list[dict[str, Any]] = []
    description = args.description or ""
    role = args.role

    if args.from_csv:
        csv_path = Path(args.from_csv)
        if not csv_path.is_file():
            print(f"Error: CSV file not found: {csv_path}", file=sys.stderr)
            return 1
        table_descs, col_descs = load_data_dictionary(csv_path.parent)
        sibling_refs = discover_sibling_reference_files(csv_path.parent, None, project_root)
        prof = inspect_csv_file(csv_path, project_root, table_descs, col_descs)
        _, per_ds_refs = suggest_reference_datasets([prof], sibling_refs)
        dataset_name = to_snake_case(args.dataset) if args.dataset else prof["dataset_name"]
        source_file = rel_posix(csv_path, project_root)
        role = role or prof["dataset_role"]
        description = description or prof["description"]
        ref_suggestions = per_ds_refs.get(prof["dataset_name"], [])

        for c in prof["columns"]:
            src = c["source_column"]
            tgt = map_overrides.get(src, c["target_column"])
            st = status_overrides.get(src, "confirmed" if src in map_overrides else c["status"])
            conf = "high" if src in map_overrides else c["confidence"]
            columns.append(
                {
                    "source_column": src,
                    "target_column": tgt,
                    "inferred_type": type_overrides.get(src, c["inferred_type"]),
                    "nullable": c["nullable"],
                    "contains_pii": pii_overrides.get(src, c["contains_pii"]),
                    "status": st,
                    "confidence": conf,
                    "reference_dataset": ref_overrides.get(src, c["reference_dataset"]),
                    "notes": note_overrides.get(src, c["notes"]),
                }
            )
    else:
        if not args.dataset:
            if args.interactive:
                args.dataset = input("Dataset name (lowercase snake_case): ").strip()
            else:
                print("Error: --dataset is required when --from-csv is not provided.", file=sys.stderr)
                return 1
        dataset_name = to_snake_case(args.dataset)
        source_file = args.source_file or ""
        role = role or "transactional"
        if args.columns:
            for item in args.columns.split(","):
                item = item.strip()
                if not item:
                    continue
                if ":" in item:
                    src, tgt = [x.strip() for x in item.split(":", 1)]
                else:
                    src = item
                    tgt = to_snake_case(src)
                columns.append(
                    {
                        "source_column": src,
                        "target_column": map_overrides.get(src, tgt),
                        "inferred_type": type_overrides.get(src, "string"),
                        "nullable": True,
                        "contains_pii": pii_overrides.get(src, is_likely_pii(src, tgt)),
                        "status": status_overrides.get(src, "confirmed"),
                        "confidence": "high",
                        "reference_dataset": ref_overrides.get(src),
                        "notes": note_overrides.get(src, ""),
                    }
                )

    if not is_valid_snake_case(dataset_name):
        print(f"Error: dataset name {dataset_name!r} is not valid lowercase snake_case.", file=sys.stderr)
        return 1

    if args.add_ref_json:
        for raw_json in args.add_ref_json:
            ref_suggestions.append(json.loads(raw_json))

    decisions = [parse_decision(d) for d in (args.decision or [])]

    config: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset_name": dataset_name,
        "source_file": source_file,
        "dataset_role": role,
        "description": description,
        "created_at": now,
        "updated_at": now,
        "naming_convention": NAMING_CONVENTION,
        "columns": columns,
        "reference_datasets": ref_suggestions,
        "decisions": decisions,
    }

    if args.interactive:
        interactive_edit_columns(config)

    if args.confirm_all:
        for col in config["columns"]:
            col["status"] = "confirmed"
            col["confidence"] = "high"

    out_path = out_dir / f"{dataset_name}{ext}"
    if out_path.exists() and not args.force:
        print(
            f"Error: config already exists at {out_path}. Use 'edit' to modify it or pass --force to overwrite.",
            file=sys.stderr,
        )
        return 1

    errors, warnings = validate_config_dict(config, project_root, strict=False, check_sources=False)
    if errors:
        print("Validation failed; config was NOT written:", file=sys.stderr)
        for err in errors:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1

    save_config(out_path, config, fmt=fmt)
    print(f"Created mapping config: {out_path} ({len(config['columns'])} columns)")
    for warn in warnings:
        print(f"  WARNING: {warn}")
    return 0


def cmd_edit(args: argparse.Namespace) -> int:
    project_root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        print(f"Error: config file not found: {cfg_path}", file=sys.stderr)
        return 1

    config = load_config(cfg_path)
    col_by_src = {c["source_column"]: c for c in config.get("columns", [])}

    if args.set_role:
        config["dataset_role"] = args.set_role
    if args.set_description is not None:
        config["description"] = args.set_description
    if args.set_source_file is not None:
        config["source_file"] = args.set_source_file

    for src, tgt in parse_kv_pairs(args.set_target, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["target_column"] = tgt
        col_by_src[src]["status"] = "confirmed"
        col_by_src[src]["confidence"] = "high"

    for src, tgt in parse_kv_pairs(args.add_column, "=").items():
        if src in col_by_src:
            print(f"Error: source column {src!r} already exists in {cfg_path}", file=sys.stderr)
            return 1
        new_col = {
            "source_column": src,
            "target_column": tgt,
            "inferred_type": "string",
            "nullable": True,
            "contains_pii": is_likely_pii(src, tgt),
            "status": "confirmed",
            "confidence": "high",
            "reference_dataset": None,
            "notes": "",
        }
        config["columns"].append(new_col)
        col_by_src[src] = new_col

    if args.remove_column:
        to_remove = set(args.remove_column)
        missing = [c for c in to_remove if c not in col_by_src]
        if missing:
            print(f"Error: cannot remove unknown column(s): {', '.join(missing)}", file=sys.stderr)
            return 1
        config["columns"] = [c for c in config["columns"] if c["source_column"] not in to_remove]
        col_by_src = {c["source_column"]: c for c in config["columns"]}

    for src, ctype in parse_kv_pairs(args.set_type, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["inferred_type"] = ctype

    for src, st in parse_kv_pairs(args.set_status, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["status"] = st

    for src, pii_val in parse_kv_pairs(args.set_pii, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["contains_pii"] = parse_bool(pii_val)

    for src, ref_val in parse_kv_pairs(args.set_ref, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["reference_dataset"] = None if ref_val.lower() == "none" else ref_val

    for src, note_val in parse_kv_pairs(args.set_note, "=").items():
        if src not in col_by_src:
            print(f"Error: source column {src!r} not found in {cfg_path}", file=sys.stderr)
            return 1
        col_by_src[src]["notes"] = note_val

    if args.add_ref_json:
        for raw_json in args.add_ref_json:
            config.setdefault("reference_datasets", []).append(json.loads(raw_json))

    if args.remove_ref:
        remove_names = set(args.remove_ref)
        config["reference_datasets"] = [
            r for r in config.get("reference_datasets", []) if r.get("name") not in remove_names
        ]

    if args.record_decision:
        for raw_dec in args.record_decision:
            config.setdefault("decisions", []).append(parse_decision(raw_dec))

    if args.confirm_all:
        for col in config["columns"]:
            col["status"] = "confirmed"
            col["confidence"] = "high"

    if args.interactive:
        interactive_edit_columns(config)

    config["updated_at"] = utc_now()

    errors, warnings = validate_config_dict(config, project_root, strict=False, check_sources=False)
    if errors:
        print("Validation failed; edits were NOT saved:", file=sys.stderr)
        for err in errors:
            print(f"  ERROR: {err}", file=sys.stderr)
        return 1

    save_config(cfg_path, config)
    print(f"Updated mapping config: {cfg_path}")
    for warn in warnings:
        print(f"  WARNING: {warn}")
    return 0


def find_config_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return sorted(
        [
            p
            for p in directory.iterdir()
            if p.is_file()
            and p.suffix.lower() in {".json", ".yaml", ".yml"}
            and not p.name.startswith((".", "_"))
        ],
        key=lambda p: p.name,
    )


def cmd_list(args: argparse.Namespace) -> int:
    mapping_dir = Path(args.dir)
    configs = find_config_files(mapping_dir)
    if not configs:
        print(f"No mapping config files found in {mapping_dir}/")
        return 0

    print(f"{'Dataset':<22} {'Role':<14} {'Cols':>4} {'Confirmed':>9} {'Review':>6} {'Refs':>4}  File")
    print("-" * 80)
    for path in configs:
        try:
            cfg = load_config(path)
        except Exception as exc:
            print(f"{path.stem:<22} ERROR reading file: {exc}")
            continue
        cols = cfg.get("columns", [])
        n_conf = sum(1 for c in cols if c.get("status") == "confirmed")
        n_rev = sum(1 for c in cols if c.get("status") == "needs_review")
        n_refs = len(cfg.get("reference_datasets", []))
        print(
            f"{cfg.get('dataset_name', path.stem):<22} "
            f"{cfg.get('dataset_role', '?'):<14} "
            f"{len(cols):>4} {n_conf:>9} {n_rev:>6} {n_refs:>4}  {path.as_posix()}"
        )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config)
    if not cfg_path.is_file():
        print(f"Error: config file not found: {cfg_path}", file=sys.stderr)
        return 1
    cfg = load_config(cfg_path)
    if args.raw:
        print(json.dumps(cfg, indent=2, ensure_ascii=False))
        return 0

    print(f"Dataset:     {cfg.get('dataset_name')} ({cfg.get('dataset_role')})")
    print(f"Source file: {cfg.get('source_file')}")
    if cfg.get("description"):
        print(f"Description: {cfg['description']}")
    print(f"Updated at:  {cfg.get('updated_at')}")
    print("\nColumns:")
    print(f"  {'Source':<22} {'Target':<24} {'Type':<12} {'PII':<5} {'Status':<14} Reference")
    print("  " + "-" * 92)
    for c in cfg.get("columns", []):
        print(
            f"  {c['source_column']:<22} {c['target_column']:<24} "
            f"{c['inferred_type']:<12} {'yes' if c['contains_pii'] else 'no':<5} "
            f"{c['status']:<14} {c.get('reference_dataset') or '-'}"
        )

    refs = cfg.get("reference_datasets", [])
    if refs:
        print("\nReference datasets:")
        for r in refs:
            src = f" ({r['existing_source']})" if r.get("existing_source") else ""
            print(f"  - {r['name']} [{r['category']} | {r['availability']}{src}]: {r['reason']}")

    decisions = cfg.get("decisions", [])
    if decisions:
        print("\nRecorded decisions:")
        for d in decisions:
            print(f"  - [{d.get('decided_at')}] {d.get('topic')}: {d.get('decision')}")
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    project_root = Path(args.root).resolve() if args.root else Path.cwd().resolve()
    target = Path(args.target)
    if target.is_file():
        files = [target]
    elif target.is_dir():
        files = find_config_files(target)
    else:
        print(f"Error: target not found: {target}", file=sys.stderr)
        return 1

    if not files:
        print(f"No mapping config files found in {target}")
        return 1

    failed = 0
    for path in files:
        try:
            cfg = load_config(path)
        except Exception as exc:
            print(f"FAIL {path.as_posix()}: cannot parse ({exc})")
            failed += 1
            continue
        errors, warnings = validate_config_dict(
            cfg,
            project_root,
            strict=args.strict,
            check_sources=args.check_sources,
        )
        if errors:
            failed += 1
            print(f"FAIL {path.as_posix()}: {len(errors)} error(s), {len(warnings)} warning(s)")
            for err in errors:
                print(f"  ERROR: {err}")
        else:
            status_label = "WARN" if warnings else "OK"
            print(f"{status_label:<4} {path.as_posix()}: {len(cfg.get('columns', []))} columns, {len(warnings)} warning(s)")
        for warn in warnings:
            print(f"  WARN:  {warn}")

    return 1 if failed else 0


def cmd_diff(args: argparse.Namespace) -> int:
    cfg_path = Path(args.config)
    csv_path = Path(args.csv)
    if not cfg_path.is_file():
        print(f"Error: config not found: {cfg_path}", file=sys.stderr)
        return 1
    if not csv_path.is_file():
        print(f"Error: CSV not found: {csv_path}", file=sys.stderr)
        return 1

    cfg = load_config(cfg_path)
    mapped_sources = [c["source_column"] for c in cfg.get("columns", [])]
    mapped_set = set(mapped_sources)

    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        csv_headers = next(reader, [])
    csv_set = set(csv_headers)

    added = [h for h in csv_headers if h not in mapped_set]
    removed = [s for s in mapped_sources if s not in csv_set]
    unchanged = [h for h in csv_headers if h in mapped_set]

    result = {
        "config": cfg_path.as_posix(),
        "csv": csv_path.as_posix(),
        "added_in_csv": added,
        "removed_from_csv": removed,
        "unchanged_count": len(unchanged),
    }

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(f"Diff: {cfg_path.as_posix()} vs {csv_path.as_posix()}")
    print(f"  Unchanged columns: {len(unchanged)}")
    print(f"  Added in CSV:      {added if added else 'none'}")
    print(f"  Removed from CSV:  {removed if removed else 'none'}")
    return 0


def cmd_build_ref_index(args: argparse.Namespace) -> int:
    mapping_dir = Path(args.dir)
    configs = find_config_files(mapping_dir)
    if not configs:
        print(f"Error: no mapping configs found in {mapping_dir}/", file=sys.stderr)
        return 1

    merged: dict[str, dict[str, Any]] = {}
    for path in configs:
        cfg = load_config(path)
        ds = cfg.get("dataset_name", path.stem)
        for ref in cfg.get("reference_datasets", []):
            name = ref["name"]
            if name not in merged:
                merged[name] = {
                    "name": name,
                    "category": ref.get("category", "other"),
                    "availability": ref.get("availability", "missing_recommended"),
                    "existing_source": ref.get("existing_source"),
                    "used_by_datasets": [],
                    "linked_columns_by_dataset": {},
                    "reasons": [],
                    "suggested_fields": list(ref.get("suggested_fields", [])),
                }
            entry = merged[name]
            if ds not in entry["used_by_datasets"]:
                entry["used_by_datasets"].append(ds)
            if ref.get("linked_columns"):
                entry["linked_columns_by_dataset"][ds] = sorted(
                    set(entry["linked_columns_by_dataset"].get(ds, []) + list(ref["linked_columns"]))
                )
            if ref.get("reason") and ref["reason"] not in entry["reasons"]:
                entry["reasons"].append(ref["reason"])

    index_data = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": utc_now(),
        "mapping_directory": mapping_dir.as_posix(),
        "reference_dataset_count": len(merged),
        "present_in_workspace": [
            v for v in merged.values() if v["availability"] == "present_in_workspace"
        ],
        "missing_recommended": [
            v for v in merged.values() if v["availability"] == "missing_recommended"
        ],
    }

    out_path = Path(args.out) if args.out else mapping_dir / "_reference_datasets.json"
    save_config(out_path, index_data, fmt="json")
    print(
        f"Wrote reference dataset index: {out_path} "
        f"({len(index_data['present_in_workspace'])} present, "
        f"{len(index_data['missing_recommended'])} missing/recommended)"
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="manage_mappings.py",
        description="Inspect extracted CSVs and create, edit, diff, or validate column mapping configs in outputs/03_mapping/.",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Project root directory for computing relative paths (default: current working directory).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # inspect
    p_insp = sub.add_parser("inspect", help="Inspect extracted CSVs for columns, ambiguities, and reference dataset suggestions.")
    p_insp.add_argument("path", help="Extracted CSV file or folder containing extracted CSVs.")
    p_insp.add_argument("--raw-dir", default=None, help="Optional raw data folder to check for sibling GeoJSON/reference files.")
    p_insp.add_argument("--json", action="store_true", help="Output full structured JSON report to stdout.")
    p_insp.add_argument("--out", default=None, help="Optionally write full JSON inspection report to a file.")
    p_insp.set_defaults(func=cmd_inspect)

    # create
    p_create = sub.add_parser("create", help="Create a new dataset mapping config in outputs/03_mapping/.")
    p_create.add_argument("--dataset", default=None, help="Dataset name (lowercase snake_case; defaults to CSV stem).")
    p_create.add_argument("--from-csv", default=None, help="Bootstrap columns and metadata from an extracted CSV file.")
    p_create.add_argument("--source-file", default=None, help="Source file path when creating without --from-csv.")
    p_create.add_argument("--columns", default=None, help="Comma-separated columns when not using --from-csv, e.g. 'fname:first_name,dname:district_name'.")
    p_create.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help=f"Output folder (default: {DEFAULT_OUTPUT_DIR}).")
    p_create.add_argument("--format", choices=["json", "yaml"], default="json", help="Config format (default: json).")
    p_create.add_argument("--role", choices=sorted(VALID_ROLES), default=None, help="Dataset role.")
    p_create.add_argument("--description", default=None, help="Plain-language dataset description.")
    p_create.add_argument("--map", action="append", help="Override column mapping: raw_col=target_col (repeatable).")
    p_create.add_argument("--type", action="append", help="Override inferred type: raw_col=type (repeatable).")
    p_create.add_argument("--status", action="append", help="Override column status: raw_col=status (repeatable).")
    p_create.add_argument("--pii", action="append", help="Override PII flag: raw_col=true|false (repeatable).")
    p_create.add_argument("--ref", action="append", help="Link column to reference dataset: raw_col=ref_name.col (repeatable).")
    p_create.add_argument("--note", action="append", help="Set column note: raw_col=note text (repeatable).")
    p_create.add_argument("--add-ref-json", action="append", help="Add a reference_datasets entry as a JSON string (repeatable).")
    p_create.add_argument("--decision", action="append", help="Record user decision: 'topic|ambiguity|decision' (repeatable).")
    p_create.add_argument("--confirm-all", action="store_true", help="Mark all columns as confirmed (use only after user approves).")
    p_create.add_argument("--interactive", action="store_true", help="Prompt interactively for each column mapping.")
    p_create.add_argument("--force", action="store_true", help="Overwrite existing config file if present.")
    p_create.set_defaults(func=cmd_create)

    # edit
    p_edit = sub.add_parser("edit", help="Edit an existing mapping config file safely with validation.")
    p_edit.add_argument("config", help="Path to existing mapping config (.json or .yaml).")
    p_edit.add_argument("--set-target", action="append", help="Remap column target: raw_col=new_target (repeatable).")
    p_edit.add_argument("--add-column", action="append", help="Add a new column mapping: raw_col=target_col (repeatable).")
    p_edit.add_argument("--remove-column", action="append", help="Remove a column mapping by source_column (repeatable).")
    p_edit.add_argument("--set-type", action="append", help="Update inferred type: raw_col=type (repeatable).")
    p_edit.add_argument("--set-status", action="append", help="Update status: raw_col=confirmed|auto_proposed|needs_review (repeatable).")
    p_edit.add_argument("--set-pii", action="append", help="Update PII flag: raw_col=true|false (repeatable).")
    p_edit.add_argument("--set-ref", action="append", help="Link or clear reference dataset: raw_col=ref.col or none (repeatable).")
    p_edit.add_argument("--set-note", action="append", help="Update column note: raw_col=text (repeatable).")
    p_edit.add_argument("--set-role", choices=sorted(VALID_ROLES), default=None, help="Update dataset_role.")
    p_edit.add_argument("--set-description", default=None, help="Update dataset description.")
    p_edit.add_argument("--set-source-file", default=None, help="Update source_file path.")
    p_edit.add_argument("--add-ref-json", action="append", help="Add a reference_datasets entry as a JSON string (repeatable).")
    p_edit.add_argument("--remove-ref", action="append", help="Remove reference_datasets entry by name (repeatable).")
    p_edit.add_argument("--record-decision", action="append", help="Append user decision: 'topic|ambiguity|decision' (repeatable).")
    p_edit.add_argument("--confirm-all", action="store_true", help="Mark all columns as confirmed.")
    p_edit.add_argument("--interactive", action="store_true", help="Launch interactive editor for this config.")
    p_edit.set_defaults(func=cmd_edit)

    # list
    p_list = sub.add_parser("list", help="List all mapping config files in outputs/03_mapping/.")
    p_list.add_argument("--dir", default=DEFAULT_OUTPUT_DIR, help=f"Mappings directory (default: {DEFAULT_OUTPUT_DIR}).")
    p_list.set_defaults(func=cmd_list)

    # show
    p_show = sub.add_parser("show", help="Display a mapping config in readable table form or raw JSON.")
    p_show.add_argument("config", help="Path to mapping config file.")
    p_show.add_argument("--raw", action="store_true", help="Print raw JSON instead of a table.")
    p_show.set_defaults(func=cmd_show)

    # validate
    p_val = sub.add_parser("validate", help="Validate one config file or an entire outputs/03_mapping/ folder.")
    p_val.add_argument("target", nargs="?", default=DEFAULT_OUTPUT_DIR, help=f"Config file or folder (default: {DEFAULT_OUTPUT_DIR}).")
    p_val.add_argument("--strict", action="store_true", help="Treat unresolved 'needs_review' columns as validation errors.")
    p_val.add_argument("--check-sources", action="store_true", help="Also compare each config against its source CSV headers.")
    p_val.set_defaults(func=cmd_validate)

    # diff
    p_diff = sub.add_parser("diff", help="Compare an existing mapping config against an extracted CSV for schema drift.")
    p_diff.add_argument("config", help="Path to existing mapping config.")
    p_diff.add_argument("csv", help="Path to extracted CSV.")
    p_diff.add_argument("--json", action="store_true", help="Output JSON.")
    p_diff.set_defaults(func=cmd_diff)

    # build-ref-index
    p_idx = sub.add_parser("build-ref-index", help="Aggregate reference_datasets across all configs into _reference_datasets.json.")
    p_idx.add_argument("--dir", default=DEFAULT_OUTPUT_DIR, help=f"Mappings directory (default: {DEFAULT_OUTPUT_DIR}).")
    p_idx.add_argument("--out", default=None, help="Output file path (default: <dir>/_reference_datasets.json).")
    p_idx.set_defaults(func=cmd_build_ref_index)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
