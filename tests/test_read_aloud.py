"""Check the approval gate with files that never enter an APK."""

import ast
import datetime
import hashlib
import io
import json
import math
import subprocess
import sys
import tempfile
import unittest
import wave
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import read_aloud  # noqa: E402
from release import ReleaseError  # noqa: E402

COMMAND = Path(__file__).resolve().parents[1] / "scripts/read_aloud.py"
MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)
SETTINGS = read_aloud.SETTINGS


class ReadAloudApprovalTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.audio = Path(directory.name)
        self.clip = self.audio / "welcome.mp3"
        self.clip.write_bytes(MP3_FRAME * 2)
        self.text = "Bienvenue."
        self.approval = {
            "text": self.text,
            "settings": SETTINGS,
            "by": "Fixture Parent",
            "date": "2026-11-29",
            "sha256": hashlib.sha256(self.clip.read_bytes()).hexdigest(),
        }
        self.entry = {
            "text": self.text,
            "settings": SETTINGS,
            "approval": self.approval,
        }

    def write_manifest(self, required: dict[str, str]) -> None:
        (self.audio / "manifest.json").write_text(
            json.dumps({"required": required, "clips": {"welcome": self.entry}}),
            encoding="utf-8",
        )

    def run_check(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, COMMAND, "check", "--audio-dir", self.audio],
            capture_output=True,
            text=True,
        )

    def assert_rejected(self, message: str) -> None:
        result = self.run_check()
        self.assertEqual(1, result.returncode, result.stderr)
        self.assertRegex(result.stderr, message)

    def test_approved_exact_text_and_audio_pass(self) -> None:
        self.write_manifest({"welcome": self.text})
        self.assertEqual(0, self.run_check().returncode)

    def test_approved_flash_recording_passes_with_flash_lite_default(self) -> None:
        flash_settings = {**SETTINGS, "model": read_aloud.FLASH_MODEL}
        self.entry["settings"] = self.approval["settings"] = flash_settings
        self.write_manifest({"welcome": self.text})
        self.assertEqual(0, self.run_check().returncode)

    def test_changing_supported_model_invalidates_approval(self) -> None:
        self.entry["settings"] = {**SETTINGS, "model": read_aloud.FLASH_MODEL}
        self.write_manifest({"welcome": self.text})
        self.assert_rejected("approval does not match")

    def test_changed_text_invalidates_approval(self) -> None:
        self.entry["text"] = "Bonjour."
        self.write_manifest({"welcome": "Bonjour."})
        self.assert_rejected("approval does not match")

    def test_changed_audio_invalidates_approval(self) -> None:
        self.clip.write_bytes(MP3_FRAME * 3)
        self.write_manifest({})
        self.assert_rejected("approval does not match")

    def test_approval_cannot_bundle_a_truncated_recording(self) -> None:
        audio = MP3_FRAME[:-1]
        self.clip.write_bytes(audio)
        self.approval["sha256"] = hashlib.sha256(audio).hexdigest()
        self.write_manifest({})
        self.assert_rejected("truncated MP3 audio")

    def test_missing_clip_for_required_text_fails(self) -> None:
        self.write_manifest({"retry": "Réessaie."})
        self.assert_rejected("retry: required text")

    def test_untracked_recording_cannot_ship(self) -> None:
        self.write_manifest({})
        (self.audio / "preview.mp3").write_bytes(b"ID3 preview")
        self.assert_rejected("Unapproved files.*preview.mp3")

    def test_old_voice_settings_are_rejected(self) -> None:
        old = {"voice": "Roxane", "lang": "fr_be", "audioformat": "mp3", "audiobitrate": "48"}
        self.entry["settings"] = self.approval["settings"] = old
        self.write_manifest({})
        self.assert_rejected("unsupported voice settings")

    def test_generation_never_writes_into_the_app_assets(self) -> None:
        texts = self.audio / "texts.json"
        texts.write_text(json.dumps({"welcome": self.text}), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, COMMAND, "generate", "--rpm", "6", texts, read_aloud.AUDIO / "review"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("outside the app's audio assets", result.stderr)
        self.assertFalse((read_aloud.AUDIO / "review").exists())


class RequestPacingTest(unittest.TestCase):
    def test_script_parses_with_android_build_python(self) -> None:
        ast.parse(COMMAND.read_text(), filename=str(COMMAND), feature_version=(3, 13))

    def test_spaces_requests_by_the_given_rate(self) -> None:
        read_aloud.set_rpm(6)
        with (
            patch.object(read_aloud, "next_request_start", 0),
            patch("read_aloud.time.monotonic", side_effect=[30, 30, 32, 43]),
            patch("read_aloud.time.sleep") as sleep,
        ):
            read_aloud.pace_request()
            read_aloud.pace_request()
        sleep.assert_called_once_with(8)

    def test_a_new_run_waits_for_the_previous_runs_slot(self) -> None:
        read_aloud.set_rpm(6)
        with tempfile.TemporaryDirectory() as directory:
            slot = Path(directory) / "pace"
            slot.write_text("1040")  # the last run's next slot, in wall-clock seconds
            with (
                patch.object(read_aloud, "pace_file", slot),
                patch.object(read_aloud, "next_request_start", 0),
                patch("read_aloud.time.monotonic", side_effect=[1000, 1000]),
                patch("read_aloud.time.time", side_effect=[1000, 1000]),
                patch("read_aloud.time.sleep") as sleep,
            ):
                read_aloud.pace_request()
            sleep.assert_called_once_with(40)
            self.assertEqual("1010.0", slot.read_text())

    def test_a_wait_of_hours_stops_instead_of_sleeping(self) -> None:
        with patch("read_aloud.time.sleep") as sleep, self.assertRaises(ReleaseError):
            read_aloud.wait_to_retry(57_000)
        sleep.assert_not_called()

    def test_default_rate_is_60_percent_of_the_stored_limit(self) -> None:
        today = read_aloud.LIMITS_READ_ON
        self.assertEqual(6, read_aloud.default_rpm("gemini-3.8-flash-tts", today))
        self.assertEqual(6, read_aloud.default_rpm("gemini-3.8-flash-lite-tts", today))
        self.assertEqual(600, read_aloud.default_rpm("gemini-3.8-flash", today))

    def test_stale_or_missing_limits_ask_for_a_fresh_reading(self) -> None:
        week = datetime.timedelta(days=read_aloud.LIMITS_MAX_AGE_DAYS)
        edge = read_aloud.LIMITS_READ_ON + week
        self.assertEqual(6, read_aloud.default_rpm("gemini-3.8-flash-tts", edge))
        with self.assertRaisesRegex(ReleaseError, "days old"):
            read_aloud.default_rpm("gemini-3.8-flash-tts", edge + datetime.timedelta(days=1))
        with self.assertRaisesRegex(ReleaseError, "No stored rate limit"):
            read_aloud.default_rpm("gemini-9-unknown")

    def test_rate_must_be_positive(self) -> None:
        with self.assertRaises(ReleaseError):
            read_aloud.set_rpm(0)

    def test_honors_longer_server_retry_delay(self) -> None:
        headers = Message()
        headers["Retry-After"] = "70"
        response = io.BytesIO(b'{"error":{"details":[{"retryDelay":"90.5s"}]}}')
        with HTTPError("https://example.invalid", 429, "Rate limit", headers, response) as error:
            self.assertEqual(92.5, read_aloud.retry_delay(error))


class Mp3EncodingTest(unittest.TestCase):
    def wav(self, width: int) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(width)
            output.setframerate(24000)
            output.writeframes(bytes(width * 240))
        return buffer.getvalue()

    def test_wav_is_encoded_at_the_approved_bitrate(self) -> None:
        calls: list[tuple[str, object]] = []

        class Encoder:
            def __getattr__(self, name: str) -> object:
                return lambda value: calls.append((name, value))

            def encode(self, frames: bytes) -> bytes:
                return b"mp3:" + bytes([len(frames) // 240])

            def flush(self) -> bytes:
                return b":end"

        self.assertEqual(b"mp3:\x02:end", read_aloud.encode_mp3(Encoder(), self.wav(2)))
        self.assertIn(("set_bit_rate", 48), calls)
        self.assertIn(("set_in_sample_rate", 24000), calls)
        self.assertIn(("set_channels", 1), calls)

    def test_unexpected_audio_is_refused(self) -> None:
        with self.assertRaisesRegex(ReleaseError, "16-bit"):
            read_aloud.encode_mp3(object(), self.wav(1))
        with self.assertRaisesRegex(ReleaseError, "did not return WAV"):
            read_aloud.encode_mp3(object(), b"<html>busy</html>")


def speech(*parts: tuple[str, float]) -> bytes:
    """A 24 kHz WAV of tone ("say") and silence ("pause") parts, in seconds."""
    rate = 24000
    frames = bytearray()
    for kind, seconds in parts:
        for index in range(int(rate * seconds)):
            value = int(8000 * math.sin(index / 4)) if kind == "say" else 0
            frames += value.to_bytes(2, "little", signed=True)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(rate)
        output.writeframes(bytes(frames))
    return buffer.getvalue()


def seconds(clip: bytes) -> float:
    with wave.open(io.BytesIO(clip)) as source:
        frames: int = source.getnframes()
        rate: int = source.getframerate()
        return frames / rate


class SplitSpeechTest(unittest.TestCase):
    """One call reads several texts; the long pauses between them become the cuts."""

    def test_cuts_at_the_long_pauses_and_keeps_a_short_pause_inside_a_text(self) -> None:
        audio = speech(
            ("pause", 0.2),
            ("say", 0.6),
            ("pause", 1.0),
            ("say", 1.0),
            ("pause", 0.4),  # a comma inside the second text
            ("say", 1.0),
            ("pause", 1.0),
            ("say", 0.5),
            ("pause", 0.3),
        )
        pieces = read_aloud.split_speech(audio, ["Jouer", "Touche un mot, puis l'autre.", "Fin"])
        self.assertEqual(3, len(pieces))
        # Each piece is its speech plus 0.15 s of silence at each end.
        for piece, spoken in zip(pieces, (0.6, 2.4, 0.5), strict=True):
            self.assertAlmostEqual(spoken + 0.3, seconds(piece), delta=0.01)

    def test_refuses_when_a_text_has_no_pause_after_it(self) -> None:
        audio = speech(("say", 1.0), ("pause", 1.0), ("say", 1.0))
        with self.assertRaisesRegex(ReleaseError, "pause between every text"):
            read_aloud.split_speech(audio, ["Un", "Deux", "Trois"])

    def test_refuses_a_piece_whose_length_does_not_fit_its_text(self) -> None:
        audio = speech(("say", 0.3), ("pause", 1.0), ("say", 3.0))
        with self.assertRaisesRegex(ReleaseError, "length of its text"):
            read_aloud.split_speech(audio, ["Une phrase bien plus longue que l'autre.", "Oui"])

    def test_a_blank_or_worked_example_is_never_batched(self) -> None:
        texts = ["Un", "Nous … à la mer.", "Deux", "Exemple : a", "Trois", "Quatre"]
        self.assertEqual(
            [["Un"], ["Nous … à la mer."], ["Deux"], ["Exemple : a"], ["Trois", "Quatre"]],
            read_aloud.batches(texts),
        )

    def test_a_batch_that_cannot_be_cut_is_split_in_halves_not_per_text(self) -> None:
        group = ["a", "b", "c", "d"]
        calls = []

        def split(audio: bytes, texts: list[str]) -> list[bytes]:
            if len(texts) > 2:
                raise ReleaseError("A cut piece does not match the length of its text")
            return [audio] * len(texts)

        def synthesize(text: str, key: str, model: str) -> bytes:
            calls.append(text)
            return b"x"

        with (
            patch.object(read_aloud, "synthesize", synthesize),
            patch.object(read_aloud, "split_speech", split),
        ):
            pieces = read_aloud.synthesize_group(group, "key", "model")
        self.assertEqual(4, len(pieces))
        self.assertEqual(3, len(calls))  # the whole batch, then two halves; not four single calls

    def test_short_texts_share_one_call(self) -> None:
        self.assertEqual([["Jouer", "Rejouer"]], read_aloud.batches(["Jouer", "Rejouer"]))
        long = "x" * read_aloud.BATCH_CHARACTERS
        self.assertEqual([["Jouer"], [long]], read_aloud.batches(["Jouer", long]))
