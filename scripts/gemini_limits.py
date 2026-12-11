"""Rate limits and a request budget for every script that calls the Gemini API.

The limits come from Google AI Studio's rate-limit page (<https://aistudio.google.com/rate-limit>),
read for the family's paid Tier 1 project. A script paces its requests below the per-minute limit and
counts them against a share of the per-day limit, so no run of any script can spend the day.
"""

import contextlib
import datetime
import json
import math
import re
import sys
import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

# Update the table and the date together when the page is read again. Past LIMITS_MAX_AGE_DAYS the
# table is stale: scripts then stop and ask for a fresh reading (or an explicit --rpm).
# 11 December 2026: the Tier 1 page showed the same RPMs; it no longer shows requests a day, so
# those are still the 1 December reading.
LIMITS_READ_ON = datetime.date(2026, 12, 11)
LIMITS_MAX_AGE_DAYS = 7
# model: (requests a minute, tokens a minute, requests a day)
GEMINI_LIMITS = {
    "gemini-3.8-flash": (1_000, 2_000_000, 10_000),
    "gemini-3.1-flash-image": (100, 200_000, 1_000),  # Nano Banana 2, the game-art default
    "gemini-3.8-flash-lite-tts": (10, 10_000, 100),
    "gemini-3.8-flash-tts": (10, 10_000, 100),
}
# Run at this share of the per-minute limit, so retries and other callers have room.
PACING_SHARE = 0.6
# Stop after this share of the day's requests. Other callers of the same key (a second agent, the
# AI Studio playground) spend from the same limit and this script cannot see them.
DAILY_SHARE = 0.9
# Google resets the daily limit at midnight Pacific time.
RESET_ZONE = "America/Los_Angeles"
STATE_DIR = Path.home() / ".cache" / "appforkids"


class LimitError(Exception):
    """A Gemini limit would be exceeded, or the stored limits need a fresh reading."""


def known_limits(model: str, today: datetime.date | None = None) -> tuple[int, int, int]:
    """The stored (rpm, tpm, rpd) of `model`, or a LimitError if missing or stale."""
    today = today or datetime.date.today()
    if model not in GEMINI_LIMITS:
        raise LimitError(
            f"No stored rate limit for {model}. Read its row on "
            "https://aistudio.google.com/rate-limit and add it to GEMINI_LIMITS, or pass --rpm."
        )
    age = (today - LIMITS_READ_ON).days
    if age > LIMITS_MAX_AGE_DAYS:
        raise LimitError(
            f"The stored rate limits are {age} days old (read on {LIMITS_READ_ON}). Read "
            "https://aistudio.google.com/rate-limit again and update GEMINI_LIMITS and "
            "LIMITS_READ_ON, or pass --rpm."
        )
    return GEMINI_LIMITS[model]


def default_rpm(model: str, today: datetime.date | None = None) -> int:
    """The requests a minute to run `model` at: PACING_SHARE of its stored limit."""
    return max(1, int(known_limits(model, today)[0] * PACING_SHARE))


def daily_budget(model: str, today: datetime.date | None = None) -> int:
    """The requests a day this machine may send to `model`."""
    return math.floor(known_limits(model, today)[2] * DAILY_SHARE)


def reset_day(now: datetime.datetime | None = None) -> str:
    """The limit's day: the date in Pacific time, as Google resets at midnight there."""
    zone = ZoneInfo(RESET_ZONE)
    return (now or datetime.datetime.now(zone)).astimezone(zone).date().isoformat()


def _state_path(kind: str, model: str) -> Path:
    return STATE_DIR / f"gemini-{kind}-{re.sub(r'[^a-z0-9.-]', '_', model.lower())}"


def _read_usage(model: str) -> dict[str, Any]:
    try:
        data = json.loads(_state_path("usage", model).read_text())
    except (
        OSError,
        ValueError,
    ) as _error:  # `as` keeps the parentheses: python3 on the build is older
        return {}
    return data if isinstance(data, dict) and data.get("day") == reset_day() else {}


def used_today(model: str) -> int:
    """Requests sent to `model` since the last reset, as this machine counted them."""
    return int(_read_usage(model).get("count", 0))


def remaining_today(model: str, today: datetime.date | None = None) -> int:
    """Requests this machine may still send to `model` today (0 once Gemini said it is spent)."""
    if _read_usage(model).get("spent"):
        return 0
    return max(0, daily_budget(model, today) - used_today(model))


def _write_usage(model: str, count: int, spent: bool = False) -> None:
    """Best effort: an unwritable cache must not stop a run that would otherwise work."""
    with contextlib.suppress(OSError):
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        _state_path("usage", model).write_text(
            json.dumps({"day": reset_day(), "count": count, **({"spent": True} if spent else {})})
        )


def record_request(model: str) -> None:
    """Count one request against the day's budget; refuse once the budget is spent.

    A model with no stored limit is not counted: pacing already refuses it.
    """
    if model not in GEMINI_LIMITS:
        return
    if remaining_today(model) <= 0:
        raise LimitError(
            f"The daily budget of {model} is used: {used_today(model)} of "
            f"{daily_budget(model)} requests today (90% of its daily limit, or Gemini said the "
            "limit is spent). It resets at midnight Pacific time."
        )
    _write_usage(model, used_today(model) + 1)


def mark_spent(model: str) -> None:
    """Remember that Gemini itself reported the daily limit spent."""
    if model in GEMINI_LIMITS:
        _write_usage(model, max(used_today(model), GEMINI_LIMITS[model][2]), spent=True)


def seed_usage(model: str, count: int) -> None:
    """Set today's count from the AI Studio dashboard, when this machine missed some requests."""
    _write_usage(model, count)


def wait_for_slot(model: str, interval_seconds: float, next_start: float) -> float:
    """Sleep until the model's next request slot, shared with other runs; return this run's next slot.

    The shared slot is kept in a locked file in wall-clock seconds, so a run started right after
    another waits for it. It is best effort, and one wait never exceeds a minute or the interval.
    """
    cap = max(interval_seconds, 60.0)
    delay = next_start - time.monotonic()
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        with _state_path("pace", model).open("a+") as slot_file:
            if sys.platform == "win32":
                import msvcrt

                slot_file.seek(0)
                msvcrt.locking(slot_file.fileno(), msvcrt.LK_LOCK, 1)
            else:
                import fcntl

                fcntl.flock(slot_file, fcntl.LOCK_EX)
            slot_file.seek(0)
            with contextlib.suppress(ValueError, OverflowError):
                delay = max(delay, float(slot_file.read() or 0) - time.time())
            delay = min(delay, cap)
            if delay > 0:
                time.sleep(delay)
            slot_file.seek(0)
            slot_file.truncate()
            slot_file.write(str(time.time() + interval_seconds))
    except OSError:
        delay = min(delay, cap)
        if delay > 0:
            time.sleep(delay)
    return time.monotonic() + interval_seconds
