"""Sample IDs with a Luhn check digit, e.g. ``ZS0001275``.

Format: 1–4 capital letters, a zero-padded sequence number, then one check
digit. The check digit catches every single-digit typo and most swaps of two
neighbouring digits, the commonest errors when IDs are copied by hand from
bags to forms and lab sheets.
"""

from __future__ import annotations

import re

ID_PATTERN = re.compile(r"^([A-Z]{1,4})(\d+)(\d)$")


def luhn_check_digit(number: str) -> str:
    """Luhn (mod 10) check digit for a string of digits."""
    if not number.isdigit():
        raise ValueError(f"not all digits: {number!r}")
    total = 0
    for i, ch in enumerate(reversed(number)):
        d = int(ch)
        if i % 2 == 0:  # doubled positions, counting from the right of the payload
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return str((10 - total % 10) % 10)


def make_sample_id(n: int, prefix: str = "ZS", width: int = 6) -> str:
    """Sample ID number ``n``: prefix + zero-padded number + check digit."""
    if not re.fullmatch(r"[A-Z]{1,4}", prefix):
        raise ValueError("prefix must be 1-4 capital letters")
    if n < 0:
        raise ValueError("sample number must be >= 0")
    digits = f"{n:0{width}d}"
    return f"{prefix}{digits}{luhn_check_digit(digits)}"


def is_valid_sample_id(value) -> bool:
    """True if ``value`` has the right shape and its check digit matches."""
    if not isinstance(value, str):
        return False
    m = ID_PATTERN.match(value.strip().upper())
    return bool(m) and luhn_check_digit(m.group(2)) == m.group(3)


def normalise_sample_id(value) -> str:
    """Upper-case and strip spaces and dashes (scanners and people add them)."""
    return re.sub(r"[\s\-_]", "", str(value)).upper()
