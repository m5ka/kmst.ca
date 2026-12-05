"""Casson citizen ID numbers.

A citizen ID is eleven digits, ``YYMMDDSSSSC``, modelled on the Polish PESEL but
without a sex marker:

- ``YYMMDD`` is the date of birth. The century is encoded by adding a multiple of
  20 to the month: 1800s +80, 1900s +0, 2000s +20, 2100s +40, 2200s +60.
- ``SSSS`` is a serial number distinguishing citizens born on the same day.
- ``C`` is a check digit computed with the PESEL weights.
"""

import re
import secrets
from collections.abc import Callable
from datetime import date

from django.core.exceptions import ValidationError

LENGTH = 11
WEIGHTS = (1, 3, 7, 9, 1, 3, 7, 9, 1, 3)
CENTURY_MONTH_OFFSETS = {1800: 80, 1900: 0, 2000: 20, 2100: 40, 2200: 60}
OFFSET_CENTURIES = {
    offset: century for century, offset in CENTURY_MONTH_OFFSETS.items()
}
SERIAL_SPACE = 10_000

_FORMAT = re.compile(r"^\d{11}$")


def normalise(value: str) -> str:
    """Strip whitespace and common separators a person might type."""
    return re.sub(r"[\s\-.]", "", value or "")


def check_digit(first_ten: str) -> int:
    total = sum(int(digit) * weight for digit, weight in zip(first_ten, WEIGHTS))
    return (10 - total % 10) % 10


def encode_date(value: date) -> str:
    century = value.year // 100 * 100
    if century not in CENTURY_MONTH_OFFSETS:
        raise ValueError(f"Year {value.year} cannot be encoded in a citizen ID")
    month = value.month + CENTURY_MONTH_OFFSETS[century]
    return f"{value.year % 100:02d}{month:02d}{value.day:02d}"


def decode_date(citizen_id: str) -> date:
    """Return the date of birth encoded in a citizen ID.

    Raises ``ValueError`` if the date part is not a real date.
    """
    yy, mm, dd = int(citizen_id[0:2]), int(citizen_id[2:4]), int(citizen_id[4:6])
    offset = mm // 20 * 20
    if offset not in OFFSET_CENTURIES:
        raise ValueError("Invalid century in citizen ID")
    return date(OFFSET_CENTURIES[offset] + yy, mm - offset, dd)


def build(date_of_birth: date, serial: int) -> str:
    if not 0 <= serial < SERIAL_SPACE:
        raise ValueError("Serial out of range")
    first_ten = f"{encode_date(date_of_birth)}{serial:04d}"
    return f"{first_ten}{check_digit(first_ten)}"


def is_valid(citizen_id: str) -> bool:
    if not isinstance(citizen_id, str) or not _FORMAT.match(citizen_id):
        return False
    try:
        decode_date(citizen_id)
    except ValueError:
        return False
    return check_digit(citizen_id[:10]) == int(citizen_id[10])


def validate_citizen_id(value: str) -> None:
    if not is_valid(value):
        raise ValidationError("Enter a valid citizen ID.", code="invalid_citizen_id")


def generate(
    date_of_birth: date, is_taken: Callable[[str], bool], attempts: int = 50
) -> str:
    """Generate an unused citizen ID with a random serial for the given birth date."""
    for _ in range(attempts):
        candidate = build(date_of_birth, secrets.randbelow(SERIAL_SPACE))
        if not is_taken(candidate):
            return candidate
    raise RuntimeError("Could not allocate a free citizen ID for this birth date")
