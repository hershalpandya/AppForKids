"""Tests for scripts/gemini_limits.py: stored limits, the daily budget and the shared pace."""

import ast
import datetime
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import gemini_limits as limits  # noqa: E402
from gemini_credentials import api_key  # noqa: E402
from jsonio import DataError  # noqa: E402

TTS = "gemini-3.8-flash-tts"
LITE = "gemini-3.8-flash-lite-tts"


class GeminiCredentialsTest(unittest.TestCase):
    def test_terminal_key_takes_precedence_over_the_keychain(self) -> None:
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": " sample-key "}, clear=True),
            patch("gemini_credentials.subprocess.run") as run,
        ):
            self.assertEqual(api_key(), "sample-key")
        run.assert_not_called()

    def test_mac_uses_the_named_keychain_item_when_the_terminal_has_no_key(self) -> None:
        with (
            patch.dict(os.environ, {"GEMINI_KEYCHAIN_ITEM": "Custom Gemini key"}, clear=True),
            patch("gemini_credentials.sys.platform", "darwin"),
            patch(
                "gemini_credentials.subprocess.run",
                return_value=subprocess.CompletedProcess([], 0, stdout="sample-key\n"),
            ) as run,
        ):
            self.assertEqual(api_key(), "sample-key")
        run.assert_called_once_with(
            ["security", "find-generic-password", "-s", "Custom Gemini key", "-w"],
            capture_output=True,
            text=True,
            check=True,
        )

    def test_windows_without_a_terminal_key_gets_setup_instructions(self) -> None:
        with (
            patch.dict(os.environ, {}, clear=True),
            patch("gemini_credentials.sys.platform", "win32"),
            self.assertRaisesRegex(DataError, "GEMINI_API_KEY"),
        ):
            api_key()


class AndroidBuildPythonTest(unittest.TestCase):
    def test_scripts_the_build_runs_parse_with_the_build_python(self) -> None:
        # `ruff format` writes the Python 3.14 form `except A, B:`, which the build's python3 rejects.
        for name in ("gemini_limits.py", "read_aloud.py", "game_art.py"):
            path = Path(__file__).resolve().parents[1] / "scripts" / name
            ast.parse(path.read_text(), filename=str(path), feature_version=(3, 13))


class StoredLimitsTest(unittest.TestCase):
    def test_default_rate_is_60_percent_of_the_stored_limit(self) -> None:
        today = limits.LIMITS_READ_ON
        self.assertEqual(6, limits.default_rpm(TTS, today))
        self.assertEqual(6, limits.default_rpm(LITE, today))
        self.assertEqual(600, limits.default_rpm("gemini-3.8-flash", today))

    def test_stale_or_missing_limits_ask_for_a_fresh_reading(self) -> None:
        edge = limits.LIMITS_READ_ON + datetime.timedelta(days=limits.LIMITS_MAX_AGE_DAYS)
        self.assertEqual(6, limits.default_rpm(TTS, edge))
        with self.assertRaisesRegex(limits.LimitError, "days old"):
            limits.default_rpm(TTS, edge + datetime.timedelta(days=1))
        with self.assertRaisesRegex(limits.LimitError, "No stored rate limit"):
            limits.default_rpm("gemini-9-unknown")

    def test_the_day_resets_at_midnight_pacific_time(self) -> None:
        zone = ZoneInfo(limits.RESET_ZONE)
        before = datetime.datetime(2026, 12, 2, 23, 59, tzinfo=zone)
        after = datetime.datetime(2026, 12, 3, 0, 1, tzinfo=zone)
        self.assertEqual("2026-12-02", limits.reset_day(before))
        self.assertEqual("2026-12-03", limits.reset_day(after))
        self.assertEqual(
            "2026-12-03",
            limits.reset_day(before.astimezone(datetime.UTC) + datetime.timedelta(hours=1)),
        )


class BudgetTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(limits, "STATE_DIR", Path(directory.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_requests_are_counted_up_to_90_percent_of_the_daily_limit(self) -> None:
        self.assertEqual(90, limits.daily_budget(TTS, limits.LIMITS_READ_ON))
        limits.seed_usage(TTS, 89)
        with patch.object(limits, "LIMITS_READ_ON", datetime.date.today()):
            limits.record_request(TTS)
            self.assertEqual(90, limits.used_today(TTS))
            with self.assertRaisesRegex(limits.LimitError, "daily budget"):
                limits.record_request(TTS)
            self.assertEqual(0, limits.remaining_today(TTS))

    def test_a_limit_gemini_reported_spent_blocks_the_rest_of_the_day(self) -> None:
        with patch.object(limits, "LIMITS_READ_ON", datetime.date.today()):
            limits.mark_spent(LITE)
            self.assertEqual(0, limits.remaining_today(LITE))
            with self.assertRaises(limits.LimitError):
                limits.record_request(LITE)
            self.assertGreater(limits.remaining_today(TTS), 0)

    def test_yesterdays_count_does_not_carry_over(self) -> None:
        path = limits.STATE_DIR / f"gemini-usage-{TTS}"
        path.write_text(json.dumps({"day": "2020-01-01", "count": 99, "spent": True}))
        self.assertEqual(0, limits.used_today(TTS))

    def test_a_model_without_a_stored_limit_is_not_counted(self) -> None:
        limits.record_request("gemini-9-unknown")
        self.assertEqual(0, limits.used_today("gemini-9-unknown"))


class SharedPaceTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        patcher = patch.object(limits, "STATE_DIR", Path(directory.name))
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_new_run_waits_for_the_previous_runs_slot(self) -> None:
        slot = limits.STATE_DIR / f"gemini-pace-{TTS}"
        slot.write_text("1040")
        with (
            patch("gemini_limits.time.monotonic", return_value=1000),
            patch("gemini_limits.time.time", return_value=1000),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            self.assertEqual(1010, limits.wait_for_slot(TTS, 10, 0))
        sleep.assert_called_once_with(40)
        self.assertEqual("1010", slot.read_text())

    def test_one_wait_never_exceeds_a_minute(self) -> None:
        slot = limits.STATE_DIR / f"gemini-pace-{TTS}"
        slot.write_text(str(10**9))  # a slot far in the future, left by a run at --rpm 0.001
        with (
            patch("gemini_limits.time.monotonic", return_value=0),
            patch("gemini_limits.time.time", return_value=1000),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            limits.wait_for_slot(TTS, 10, 0)
        sleep.assert_called_once_with(60)

    def test_a_garbage_slot_file_is_ignored(self) -> None:
        (limits.STATE_DIR / f"gemini-pace-{TTS}").write_text("not a number")
        with (
            patch("gemini_limits.time.monotonic", return_value=0),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            limits.wait_for_slot(TTS, 10, 0)
        sleep.assert_not_called()

    def test_an_unwritable_cache_does_not_stop_a_run(self) -> None:
        with (
            patch.object(limits, "STATE_DIR", Path("/proc/not-writable/appforkids")),
            patch("gemini_limits.time.monotonic", return_value=5),
            patch("gemini_limits.time.sleep") as sleep,
        ):
            self.assertEqual(15, limits.wait_for_slot(TTS, 10, 0))
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
