"""Input validation for Codeforces handles (rule from the study: letters, digits, _ - . ; 3–24 chars)."""
import re

from django.core.exceptions import ValidationError

# NOTE: we use fullmatch(), not match() with "$". In Python "$" also matches just before a
# trailing newline, so "abc\n" would wrongly pass a "^...$" pattern.
HANDLE_PATTERN = re.compile(r"[A-Za-z0-9_.-]{3,24}")

HANDLE_ERROR = "الـ handle لازم يكون من 3 لـ 24 حرف: حروف إنجليزي وأرقام و _ و - و . بس."


def is_valid_handle(value: object) -> bool:
    return isinstance(value, str) and HANDLE_PATTERN.fullmatch(value) is not None


def validate_cf_handle(value: str) -> None:
    if not is_valid_handle(value):
        raise ValidationError(HANDLE_ERROR, code="invalid_handle")
