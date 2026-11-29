"""Check the approval gate with files that never enter an APK."""

import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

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
        result = subprocess.run(
            [sys.executable, COMMAND, "generate", self.text, read_aloud.AUDIO / "review.mp3"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("outside the app's audio assets", result.stderr)
        self.assertFalse((read_aloud.AUDIO / "review.mp3").exists())


class Mp3EncodingTest(unittest.TestCase):
    def wav(self, width: int) -> bytes:
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(width)
            output.setframerate(24000)
            output.writeframes(bytes(width * 240))
        return buffer.getvalue()

    def test_qwen_wav_is_encoded_at_the_approved_bitrate(self) -> None:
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
