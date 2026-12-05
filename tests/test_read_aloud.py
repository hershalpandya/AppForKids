"""Check the approval gate with files that never enter an APK."""

import ast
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
from typing import Any
from unittest.mock import patch
from urllib.error import HTTPError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import gemini_batch  # noqa: E402
import read_aloud  # noqa: E402
from gemini_limits import LimitError  # noqa: E402
from release import ReleaseError, read_json  # noqa: E402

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

    def test_a_recording_too_long_for_its_text_cannot_ship(self) -> None:
        # 400 frames of 24 ms: 9.6 s, as when a clip also speaks its style line (#137).
        audio = MP3_FRAME * 400
        self.clip.write_bytes(audio)
        self.approval["sha256"] = hashlib.sha256(audio).hexdigest()
        self.write_manifest({})
        self.assert_rejected("welcome: 9.6 s is too long for its text")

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
            [
                sys.executable,
                COMMAND,
                "generate",
                "--rpm",
                "6",
                texts,
                read_aloud.audio_dir() / "review",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)
        self.assertIn("outside the app's audio assets", result.stderr)
        self.assertFalse((read_aloud.audio_dir() / "review").exists())


class RequestPacingTest(unittest.TestCase):
    def test_script_parses_with_android_build_python(self) -> None:
        # The build's Python 3.13 runs read_aloud.py and the gemini_batch module it imports.
        for script in (COMMAND, COMMAND.with_name("gemini_batch.py")):
            ast.parse(script.read_text(), filename=str(script), feature_version=(3, 13))

    def test_a_wait_of_hours_stops_instead_of_sleeping(self) -> None:
        with patch("read_aloud.time.sleep") as sleep, self.assertRaises(ReleaseError):
            read_aloud.wait_to_retry(57_000)
        sleep.assert_not_called()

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

    def test_a_batch_that_cannot_be_cut_is_split_and_every_text_keeps_its_audio(self) -> None:
        group = ["a", "b", "c", "d", "e"]
        calls = []

        def split(audio: bytes, texts: list[str]) -> list[bytes]:
            if len(texts) > 2:
                raise ReleaseError("A cut piece does not match the length of its text")
            return [f"{text}!".encode() for text in texts]

        def synthesize(text: str, key: str, model: str) -> bytes:
            calls.append(text)
            return text.encode()

        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(read_aloud, "synthesize", synthesize),
            patch.object(read_aloud, "split_speech", split),
            patch.object(read_aloud, "remaining_today", return_value=50),
            patch.object(read_aloud, "wav_seconds", return_value=1.0),
        ):
            pieces = read_aloud.synthesize_group(group, "key", chain)
        # The whole batch, then 2 + 3 texts; the 3 split again: 1 alone, then a pair.
        self.assertEqual([b"a!", b"b!", b"c", b"d!", b"e!"], [piece for piece, _model in pieces])
        self.assertIn("long pause", calls[0])
        self.assertEqual({"gemini-3.8-flash-lite-tts"}, {model for _piece, model in pieces})

    def test_a_lone_text_read_with_extra_words_is_retried_then_refused(self) -> None:
        # A clean reading of « Oui ! » lasts about a second; the spoken style line adds ~8 s.
        lengths = iter([9.0, 1.0, 9.0, 9.0])
        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(read_aloud, "synthesize", return_value=b"wav"),
            patch.object(read_aloud, "wav_seconds", side_effect=lambda _audio: next(lengths)),
            patch.object(read_aloud, "remaining_today", return_value=50),
        ):
            self.assertEqual(
                [(b"wav", chain[0])], read_aloud.synthesize_group(["Oui !"], "key", chain)
            )
            with self.assertRaisesRegex(ReleaseError, "more than the text twice"):
                read_aloud.synthesize_group(["Oui !"], "key", chain)

    def test_a_cut_piece_too_long_for_its_text_splits_the_batch(self) -> None:
        calls = []

        def synthesize(text: str, key: str, model: str) -> bytes:
            calls.append(text)
            return text.encode()

        chain = ("gemini-3.8-flash-lite-tts",)
        with (
            patch.object(read_aloud, "synthesize", synthesize),
            patch.object(read_aloud, "split_speech", return_value=[b"Oui", b"Non"]),
            patch.object(read_aloud, "remaining_today", return_value=50),
            # The batch's first piece holds the style line; read alone, each text is short.
            patch.object(read_aloud, "wav_seconds", side_effect=[9.0, 1.0, 1.0, 1.0]),
        ):
            pieces = read_aloud.synthesize_group(["Oui", "Non"], "key", chain)
        self.assertEqual(calls[1:], ["Oui", "Non"])
        self.assertEqual([b"Oui", b"Non"], [piece for piece, _model in pieces])

    def test_a_run_stopped_by_a_spent_limit_keeps_its_clips_and_resumes(self) -> None:
        texts = {"one": "Un … deux.", "two": "Deux … trois.", "three": "Trois … quatre."}
        calls: list[list[str]] = []
        resumed = False

        def group_audio(
            group: list[str], key: str, chain: tuple[str, ...]
        ) -> list[tuple[bytes, str]]:
            calls.append(group)
            if len(calls) == 2 and not resumed:
                raise LimitError("spent")
            return [(b"wav", "gemini-3.8-flash-tts") for _ in group]

        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "review"
            with (
                patch.object(read_aloud, "synthesize_group", group_audio),
                patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
                patch.object(read_aloud, "encode_mp3", return_value=b"mp3"),
                patch.object(read_aloud, "audio_digest", return_value="hash"),
                patch.object(read_aloud, "api_key", return_value="key"),
                patch.object(read_aloud, "remaining_today", return_value=10),
                patch("sys.stdout", new_callable=io.StringIO),
            ):
                with self.assertRaises(LimitError):
                    read_aloud.generate(texts, output)
                saved = json.loads((output / "review.json").read_text())
                self.assertEqual(["one"], list(saved))
                self.assertEqual("gemini-3.8-flash-tts", saved["one"]["settings"]["model"])
                calls.clear()
                resumed = True
                read_aloud.generate(texts, output)  # resumes in the same folder
            self.assertEqual([["Deux … trois."], ["Trois … quatre."]], calls)
            self.assertEqual(
                {"one", "two", "three"}, set(json.loads((output / "review.json").read_text()))
            )

    def test_a_run_that_needs_more_requests_than_are_left_does_not_start(self) -> None:
        texts = {"a": "Un … deux.", "b": "Deux … trois."}
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(read_aloud, "remaining_today", return_value=1),
            patch.object(read_aloud, "mp3_encoder"),
            patch.object(read_aloud, "synthesize_group") as synthesize_group,
            self.assertRaisesRegex(LimitError, "needs at least 2 requests"),
        ):
            read_aloud.generate(texts, Path(directory) / "review", "gemini-3.8-flash-tts")
        synthesize_group.assert_not_called()

    def test_a_request_goes_to_the_first_model_with_requests_left(self) -> None:
        chain = ("first", "second")
        with patch.object(
            read_aloud, "remaining_today", side_effect=lambda m: 0 if m == "first" else 5
        ):
            self.assertEqual("second", read_aloud.pick_model(chain))
        with (
            patch.object(read_aloud, "remaining_today", return_value=0),
            self.assertRaisesRegex(LimitError, "No speech request is left"),
        ):
            read_aloud.pick_model(chain)

    def test_short_texts_share_one_call(self) -> None:
        self.assertEqual([["Jouer", "Rejouer"]], read_aloud.batches(["Jouer", "Rejouer"]))
        long = "x" * read_aloud.BATCH_CHARACTERS
        self.assertEqual([["Jouer"], [long]], read_aloud.batches(["Jouer", long]))


def pcm_row(key: str, samples: bytes = b"\x10\x00" * 2400) -> dict[str, Any]:
    import base64

    data = base64.b64encode(samples).decode()
    part = {"inlineData": {"mimeType": "audio/L16;codec=pcm;rate=24000", "data": data}}
    return {"key": key, "response": {"candidates": [{"content": {"parts": [part]}}]}}


class GeminiBatchTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.review = Path(directory.name) / "review"
        patcher = patch.object(read_aloud, "api_key", return_value="key")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_a_batch_row_carries_only_the_text(self) -> None:
        # A style line before the text is read aloud by the TTS model.
        request = read_aloud.speech_request("Bravo !")
        self.assertEqual(request["contents"], [{"parts": [{"text": "Bravo !"}]}])
        self.assertNotIn("systemInstruction", request)

    def test_a_text_holding_a_voice_instruction_is_never_sent(self) -> None:
        styled = "Parle doucement, à un enfant de six ans. Lis seulement le texte : Oui !"
        for text in (styled, "Lis seulement ce texte : Oui !"):
            with (
                patch.object(gemini_batch, "upload") as upload,
                self.assertRaisesRegex(ReleaseError, "instruction to the voice"),
            ):
                read_aloud.batch_submit({"yes": text}, self.review, read_aloud.DEFAULT_MODEL)
            upload.assert_not_called()

    def test_a_batch_clip_too_long_for_its_text_is_not_kept(self) -> None:
        texts = {"one": "Bravo !", "three": "Encore"}
        with (
            patch.object(gemini_batch, "upload", return_value="files/x"),
            patch.object(gemini_batch, "submit", return_value="batches/x"),
        ):
            read_aloud.batch_submit(texts, self.review, read_aloud.DEFAULT_MODEL)
        display = read_json(self.review / "batch.json")["display"]
        done = {"done": True, "metadata": {"displayName": display}}
        with (
            patch.object(gemini_batch, "status", return_value=done),
            patch.object(gemini_batch, "results", return_value=[pcm_row("one"), pcm_row("three")]),
            patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
            # 400 frames of 24 ms: 9.6 s for « Bravo ! », as with a spoken style line.
            patch.object(read_aloud, "encode_mp3", side_effect=[MP3_FRAME * 400, MP3_FRAME * 2]),
            self.assertRaisesRegex(ReleaseError, "No usable Batch audio for: one"),
        ):
            read_aloud.batch_collect(self.review)
        self.assertEqual(set(read_json(self.review / "review.json")), {"three"})
        self.assertFalse((self.review / "one.mp3").exists())

    def test_duplicate_texts_are_sent_once_and_collected_for_every_key(self) -> None:
        texts = {"one": "Bravo !", "two": "Bravo !", "three": "Encore"}
        with (
            patch.object(gemini_batch, "upload", return_value="files/x") as upload,
            patch.object(gemini_batch, "submit", return_value="batches/x"),
        ):
            read_aloud.batch_submit(texts, self.review, read_aloud.DEFAULT_MODEL)
        rows = list(upload.call_args.args[2])
        self.assertEqual([row["key"] for row in rows], ["one", "three"])
        with self.assertRaises(ReleaseError):
            read_aloud.batch_submit(texts, self.review, read_aloud.DEFAULT_MODEL)

        display = read_json(self.review / "batch.json")["display"]
        done = {
            "done": True,
            "metadata": {"displayName": display, "state": "BATCH_STATE_SUCCEEDED"},
        }
        with (
            patch.object(gemini_batch, "status", return_value=done),
            patch.object(gemini_batch, "results", return_value=[pcm_row("one"), pcm_row("three")]),
            patch.object(read_aloud, "mp3_encoder", return_value=lambda: None),
            patch.object(read_aloud, "encode_mp3", return_value=MP3_FRAME * 2),
        ):
            read_aloud.batch_collect(self.review)
        review = read_json(self.review / "review.json")
        self.assertEqual(set(review), set(texts))
        self.assertEqual(
            review["two"]["settings"],
            {**read_aloud.BATCH_SETTINGS, "model": read_aloud.DEFAULT_MODEL},
        )
        self.assertIn(review["two"]["settings"], read_aloud.VOICE_SETTINGS)


class TranscribeTest(unittest.TestCase):
    def test_a_clip_too_long_for_its_text_is_flagged_despite_a_clean_transcript(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        (review / "short.mp3").write_bytes(MP3_FRAME * 40)
        (review / "styled.mp3").write_bytes(MP3_FRAME * 400)
        expected = {"short": {"text": "Oui !"}, "styled": {"text": "Oui !"}}
        (review / "review.json").write_text(json.dumps(expected))
        (review / "transcripts.json").write_text(json.dumps({"short": "Oui", "styled": "Oui"}))
        self.assertEqual(read_aloud.transcribe(review), ["styled"])

    def test_clips_are_sent_in_groups_and_a_stopped_run_resumes(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        review = Path(directory.name)
        expected = {f"c{n}": {"text": f"mot {n}"} for n in range(10)}
        for key in expected:
            (review / f"{key}.mp3").write_bytes(MP3_FRAME)
        (review / "review.json").write_text(json.dumps(expected))
        (review / "transcripts.json").write_text(json.dumps({"c0": "mot 0", "c1": "mot 1"}))
        groups = []

        def heard(_review: Path, keys: list[str], _model: str, _api: str) -> list[str]:
            groups.append(keys)
            return ["faux" if key == "c9" else expected[key]["text"] for key in keys]

        with (
            patch.object(read_aloud, "transcribe_group", side_effect=heard),
            patch.object(read_aloud, "api_key", return_value="key"),
        ):
            flagged = read_aloud.transcribe(review)
        self.assertEqual([len(group) for group in groups], [8])
        self.assertEqual(flagged, ["c9"])
        self.assertEqual(len(read_json(review / "transcripts.json")), 10)
