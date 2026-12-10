"""Synthetic dataset loading (Stage 3).

Responsibility: load the three bundled synthetic JSON datasets (properties,
rooms, furniture) from the packaged ``space_intel/data/`` folder, validate their structure
and unique IDs, and return plain lists of records. Reads local bundled files
only — no network, no private data, no external services.

Safety:
  * The public loaders accept only known dataset names (whitelist), so there is
    no way to point them at an arbitrary path (directory-traversal safe).
  * Malformed JSON, missing files, duplicate IDs and invalid records all raise
    ``DataError`` with a clear, beginner-friendly message.

All bundled data is fictional and for testing/demonstration only.
"""

import json
import os

from . import validation as v

# Datasets ship inside the package (space_intel/data/), so they are found the
# same way whether running from a source checkout or an installed wheel.
_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

DATASETS = {
    "properties": "sample_properties.json",
    "rooms": "sample_rooms.json",
    "furniture": "furniture_catalog.json",
}

_AREA_FIELDS = ("carpet", "builtup", "super_builtup", "advertised")


class DataError(Exception):
    """Raised when a dataset is missing, malformed or structurally invalid."""


# --- Record validators -------------------------------------------------------
def _validate_property(rec, where):
    v.validate_non_empty_string(rec.get("id"), "id")
    if "unit" in rec:
        v.validate_unit(rec["unit"], kind="area", field="unit")
    present = [f for f in _AREA_FIELDS if f in rec]
    if not present:
        raise v.ValidationError("at least one area field is required")
    for f in present:
        v.validate_positive(rec[f], f)
    if "price" in rec:
        v.validate_positive(rec["price"], "price")
    if "currency" in rec and str(rec["currency"]).upper() != "INR":
        raise v.ValidationError(f"unsupported currency '{rec['currency']}' (INR only)")


def _validate_room(rec, where):
    v.validate_non_empty_string(rec.get("id"), "id")
    v.validate_non_empty_string(rec.get("room_type"), "room_type")
    v.validate_positive(rec.get("length"), "length")
    v.validate_positive(rec.get("width"), "width")
    v.validate_unit(rec.get("unit"), kind="length", field="unit")


def _validate_furniture(rec, where):
    v.validate_non_empty_string(rec.get("id"), "id")
    v.validate_non_empty_string(rec.get("name"), "name")
    v.validate_non_empty_string(rec.get("category"), "category")
    v.validate_positive(rec.get("length"), "length")
    v.validate_positive(rec.get("width"), "width")
    v.validate_unit(rec.get("unit"), kind="length", field="unit")
    if "price_inr" in rec:
        v.validate_non_negative(rec["price_inr"], "price_inr")
    if rec.get("synthetic") is not True:
        raise v.ValidationError("furniture records must be labelled synthetic: true")


_VALIDATORS = {
    "properties": _validate_property,
    "rooms": _validate_room,
    "furniture": _validate_furniture,
}


def _load_and_validate(path, kind):
    """Read, parse and validate one dataset file. Used by the public loaders."""
    if kind not in _VALIDATORS:
        raise DataError(f"Unknown dataset kind '{kind}'.")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            text = fh.read()
    except FileNotFoundError:
        raise DataError(f"Dataset file not found: {path}") from None
    except OSError as exc:
        raise DataError(f"Could not read dataset file {path}: {exc}") from None

    try:
        records = json.loads(text)
    except json.JSONDecodeError as exc:
        raise DataError(f"Malformed JSON in {os.path.basename(path)}: {exc}") from None

    if not isinstance(records, list):
        raise DataError(f"{os.path.basename(path)} must contain a list of records.")
    if not records:
        raise DataError(f"{os.path.basename(path)} contains no records.")

    validate = _VALIDATORS[kind]
    seen = set()
    for i, rec in enumerate(records):
        if not isinstance(rec, dict):
            raise DataError(f"Record {i} in {os.path.basename(path)} is not an object.")
        try:
            validate(rec, i)
        except v.ValidationError as exc:
            rid = rec.get("id", f"index {i}")
            raise DataError(f"Invalid record '{rid}': {exc}") from None
        rid = rec["id"]
        if rid in seen:
            raise DataError(f"Duplicate ID '{rid}' in {os.path.basename(path)}.")
        seen.add(rid)
    return records


def read_json_file(path):
    """Read a user-supplied JSON file safely (traversal-guarded).

    Absolute paths are used as given; relative paths are resolved against the
    current directory and must not escape it. Missing files and malformed JSON
    raise ``DataError`` (no traceback leaks to callers).
    """
    if not isinstance(path, str) or path.strip() == "":
        raise DataError("A file path is required.")
    norm = os.path.normpath(path)
    if os.path.isabs(norm):
        target = norm
    else:
        cwd = os.getcwd()
        target = os.path.normpath(os.path.join(cwd, norm))
        try:
            if os.path.commonpath([target, cwd]) != cwd:
                raise DataError(f"Unsafe path (directory traversal): {path}")
        except ValueError:
            raise DataError(f"Unsafe path: {path}") from None
    try:
        with open(target, "r", encoding="utf-8") as fh:
            text = fh.read()
    except FileNotFoundError:
        raise DataError(f"Input file not found: {path}") from None
    except OSError as exc:
        raise DataError(f"Could not read input file {path}: {exc}") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise DataError(f"Malformed JSON in {os.path.basename(path)}: {exc}") from None


def load(name):
    """Load a bundled dataset by whitelist name ('properties'|'rooms'|'furniture')."""
    if name not in DATASETS:
        raise DataError(
            f"Unknown dataset '{name}'. Choose one of: {', '.join(DATASETS)}."
        )
    path = os.path.join(_DATA_DIR, DATASETS[name])
    return _load_and_validate(path, name)


def load_properties():
    return load("properties")


def load_rooms():
    return load("rooms")


def load_furniture_catalog():
    return load("furniture")
