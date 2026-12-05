"""Strict JSON for app data: read it refusing repeated fields, write it in one canonical form, and
check the shape of what was read. Every failure is a `DataError` naming where the data came from.
"""

import json
from pathlib import Path
from typing import Any


class DataError(Exception):
    """App data that cannot be read or does not have the expected shape."""


def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise DataError(f"Duplicate JSON field {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (OSError, ValueError, DataError) as error:
        raise DataError(f"{path}: {error}") from error


def encoded(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def fields(
    value: Any,
    required: set[str],
    optional: set[str],
    location: object,
    *,
    unsupported_hint: str | None = None,
) -> None:
    if not isinstance(value, dict):
        raise DataError(f"{location}: expected a JSON object")
    for key in sorted(required - value.keys()):
        raise DataError(f"{location}: missing field {key!r}")
    for key in sorted(value.keys() - required - optional):
        message = f"{location}: unsupported field {key!r}"
        if unsupported_hint:
            message += f"; {unsupported_hint}"
        raise DataError(message)


def nonempty(value: Any, location: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise DataError(f"{location}: expected nonempty text")
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise DataError(f"{location}: expected valid UTF-8 text") from error


def text_array(value: Any, location: object, minimum: int) -> None:
    if not isinstance(value, list) or len(value) < minimum:
        raise DataError(f"{location}: expected an array with at least {minimum} entries")
    for index, item in enumerate(value, 1):
        nonempty(item, f"{location}[{index}]")
