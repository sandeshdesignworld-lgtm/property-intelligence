"""Input validation and friendly error reporting.

Responsibility: reusable checks that run before any calculation. Each function
returns the cleaned value on success and raises ``ValidationError`` with a
clear, beginner-friendly message on failure. Nothing is ever silently invented.

Rejects: negative dimensions, zero room dimensions (via positive check),
booleans supplied as numbers, NaN, infinity, unsupported units, wrong data
types and missing mandatory fields. Zero is allowed where logically valid
(use the non-negative check, e.g. an optional expense).

Standard library only.
"""

import math

from . import units


class ValidationError(ValueError):
    """Raised when an input fails validation. Message is user-facing."""


def require_field(data, field):
    """Return data[field]; raise if the mapping or the field is missing."""
    if not isinstance(data, dict):
        raise ValidationError(
            f"Expected a set of fields (a mapping) to read '{field}' from."
        )
    if field not in data:
        raise ValidationError(f"Missing required field: '{field}'. Please provide it.")
    return data[field]


def validate_number(value, field="value"):
    """Return value as float; reject booleans, non-numbers, NaN and infinity."""
    if isinstance(value, bool):
        raise ValidationError(f"'{field}' must be a number, not true/false.")
    if not isinstance(value, (int, float)):
        raise ValidationError(
            f"'{field}' must be a number. Got {type(value).__name__}."
        )
    try:
        number = float(value)
    except OverflowError:
        raise ValidationError(f"'{field}' is too large to process.") from None
    if math.isnan(number):
        raise ValidationError(f"'{field}' must be a real number, not NaN.")
    if math.isinf(number):
        raise ValidationError(f"'{field}' cannot be infinity.")
    return number


def validate_positive(value, field="value"):
    """Return value as float; require it to be greater than 0."""
    number = validate_number(value, field)
    if number <= 0:
        raise ValidationError(f"'{field}' must be greater than 0. Got {number}.")
    return number


def validate_non_negative(value, field="value"):
    """Return value as float; require it to be 0 or greater (zero allowed)."""
    number = validate_number(value, field)
    if number < 0:
        raise ValidationError(f"'{field}' cannot be negative. Got {number}.")
    return number


def validate_positive_integer(value, field="quantity"):
    """Return value as int; require a whole number of at least 1."""
    if isinstance(value, bool):
        raise ValidationError(f"'{field}' must be a whole number, not true/false.")
    if not isinstance(value, int):
        raise ValidationError(
            f"'{field}' must be a whole number (integer). "
            f"Got {type(value).__name__}."
        )
    if value < 1:
        raise ValidationError(f"'{field}' must be at least 1. Got {value}.")
    return value


def validate_unit(value, kind=None, field="unit"):
    """Return the canonical unit name; optionally require 'length' or 'area'."""
    text = validate_non_empty_string(value, field)
    try:
        canonical = units.normalize_unit(text)
    except ValueError as exc:
        raise ValidationError(str(exc)) from None
    if kind is not None:
        if kind not in ("length", "area"):
            raise ValidationError("Unit kind must be 'length' or 'area'.")
        if units.unit_kind(canonical) != kind:
            raise ValidationError(
                f"'{field}' must be a {kind} unit. '{text}' is a "
                f"{units.unit_kind(canonical)} unit."
            )
    return canonical


def validate_non_empty_string(value, field="value"):
    """Return the trimmed string; reject non-strings and blank strings."""
    if not isinstance(value, str):
        raise ValidationError(
            f"'{field}' must be text. Got {type(value).__name__}."
        )
    trimmed = value.strip()
    if trimmed == "":
        raise ValidationError(f"'{field}' must not be empty.")
    return trimmed
