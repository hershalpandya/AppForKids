import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
import read_aloud  # noqa: E402
from language_packs.en import INDIAN_ENGLISH  # noqa: E402
from language_packs.fr import FRENCH  # noqa: E402
from language_packs.nl import DUTCH  # noqa: E402
from languages import speech_for_app as for_app  # noqa: E402
from release import ReleaseError  # noqa: E402

MP3_FRAME = bytes.fromhex("fff364c4") + bytes(140)


class SpeechLanguageTest(unittest.TestCase):
    def test_each_app_speaks_its_own_registered_language(self) -> None:
        self.assertIs(for_app("petits-pas"), FRENCH)
        self.assertIs(for_app("kleine-stapjes"), DUTCH)
        self.assertIs(for_app("little-steps"), INDIAN_ENGLISH)

    def test_french_adapter_keeps_the_read_aloud_names(self) -> None:
        self.assertIs(read_aloud.LANGUAGE, FRENCH)
        self.assertEqual(read_aloud.SETTINGS["style"], FRENCH.style)
        self.assertEqual(read_aloud.VOICE_SETTINGS, read_aloud.voice_settings(FRENCH))
        self.assertEqual(FRENCH.comparable("trois quarts"), FRENCH.comparable("3/4"))

    def test_dutch_transcripts_match_spellings_that_sound_alike(self) -> None:
        same = DUTCH.comparable
        self.assertEqual(same("Drie plus vier is zeven."), same("3 + 4 = 7"))
        self.assertEqual(same("één"), same("een"))
        self.assertEqual(same("Drie kwart"), same("3/4"))
        self.assertNotEqual(same("Vijf"), same("Zes"))

    def test_indian_english_compares_spoken_maths_and_checks_voice_instructions(self) -> None:
        same = INDIAN_ENGLISH.comparable
        self.assertEqual(same("Twenty-four plus six equals thirty."), same("24 + 6 = 30"))
        self.assertEqual(same("Three quarters."), same("3/4"))
        self.assertEqual(same("One quarter."), same("1/4"))
        self.assertEqual(same("Ten minus two."), same("10 - 2"))
        self.assertNotEqual(same("10 - 2"), same("10 2"))
        self.assertEqual(same("Choose minus four."), same("Choose -4."))
        self.assertNotEqual(same("Choose -4."), same("Choose 4."))
        self.assertEqual(same("Choose minus point five."), same("Choose -.5."))
        self.assertNotEqual(same("Choose -.5."), same("Choose .5."))
        self.assertNotEqual(same("2.5"), same("2 5"))
        self.assertNotEqual(same("3/5"), same("3 5"))
        self.assertNotEqual(same("3/.5"), same("3 .5"))
        self.assertEqual(same("1,23,456"), same("123456"))
        self.assertNotEqual(same("4,5"), same("45"))
        self.assertNotEqual(same("one quarter"), same("one quarters"))
        self.assertNotEqual(same("Name the letter A."), same("Name the letter one."))
        self.assertNotEqual(same("forty-five"), same("fifty-four"))
        self.assertNotEqual(same("forty or five"), same("forty-five"))
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search("Speak slowly in Indian English."))
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search(INDIAN_ENGLISH.style))
        self.assertTrue(
            INDIAN_ENGLISH.voice_instruction.search(
                "Speak slowly in a gentle voice to a young child. Tap the answer."
            )
        )
        self.assertTrue(INDIAN_ENGLISH.voice_instruction.search("Speak gently. Tap the answer."))
        self.assertTrue(
            INDIAN_ENGLISH.voice_instruction.search("Read slowly and clearly. Tap the answer.")
        )
        for prompt in (
            "Tap the number with four tens.",
            "Say only the number in the tens place.",
            "Read the story in Indian English.",
            "Read the line in a soft voice.",
            "Say the answer in a clear voice.",
        ):
            with self.subTest(prompt=prompt):
                self.assertFalse(INDIAN_ENGLISH.voice_instruction.search(prompt))

    def test_voice_instructions_are_refused_in_each_language(self) -> None:
        self.assertTrue(DUTCH.voice_instruction.search("Spreek rustig, tegen een kind."))
        self.assertTrue(DUTCH.voice_instruction.search("Voor een kind van zes jaar"))
        self.assertFalse(DUTCH.voice_instruction.search("Tel de sterren. Tik op het getal."))
        self.assertTrue(FRENCH.voice_instruction.search("Parle doucement."))
        with tempfile.TemporaryDirectory() as directory:
            texts = {"hint": "Spreek duidelijk: tel verder."}
            try:
                read_aloud.use_language(DUTCH)
                with self.assertRaisesRegex(ReleaseError, "instruction to the voice"):
                    read_aloud.validate_request(texts, Path(directory) / "review")
            finally:
                read_aloud.use_language(FRENCH)

    def test_dutch_clips_are_generated_and_checked_with_the_dutch_style(self) -> None:
        self.assertEqual(read_aloud.settings(DUTCH)["style"], DUTCH.style)
        self.assertNotIn(read_aloud.settings(DUTCH), read_aloud.voice_settings(FRENCH))
        self.assertIn(read_aloud.settings(DUTCH), read_aloud.voice_settings(DUTCH))
        try:
            read_aloud.use_language(DUTCH)
            self.assertTrue(read_aloud.has_inner_pause("Voorbeeld: 3 en 2 is 5."))
            with tempfile.TemporaryDirectory() as directory:
                review = Path(directory)
                expected = {"sum": {"text": "3 + 4 = 7"}, "noise": {"text": "Tel verder."}}
                heard = {"sum": "Drie plus vier is zeven.", "noise": "Tel verder. [PROBLEEM: ruis]"}
                for key in expected:
                    (review / f"{key}.mp3").write_bytes(MP3_FRAME * 40)
                (review / "review.json").write_text(json.dumps(expected), encoding="utf-8")
                (review / "transcripts.json").write_text(json.dumps(heard), encoding="utf-8")
                self.assertEqual(read_aloud.transcribe(review), ["noise"])
        finally:
            read_aloud.use_language(FRENCH)

    def test_english_transcript_flags_only_the_problem_tag(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            review = Path(directory)
            text = "Solve the problem."
            for key in ("clean", "noisy"):
                (review / f"{key}.mp3").write_bytes(MP3_FRAME * 40)
            (review / "review.json").write_text(
                json.dumps({key: {"text": text} for key in ("clean", "noisy")}),
                encoding="utf-8",
            )
            (review / "transcripts.json").write_text(
                json.dumps({"clean": text, "noisy": text + " [PROBLEM: music]"}),
                encoding="utf-8",
            )
            try:
                read_aloud.use_language(INDIAN_ENGLISH)
                self.assertEqual(read_aloud.transcribe(review), ["noisy"])
            finally:
                read_aloud.use_language(FRENCH)

    def test_check_command_uses_the_app_language_and_audio(self) -> None:
        for app in ("petits-pas", "kleine-stapjes", "little-steps"):
            with self.subTest(app=app):
                result = subprocess.run(
                    [sys.executable, REPO / "scripts/read_aloud.py", "check", "--app", app],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        audio = read_aloud.audio_dir("kleine-stapjes")
        self.assertEqual(audio, REPO / "app/src/kleineStapjes/assets/audio")
        manifest = json.loads((audio / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(set(manifest), {"required", "clips"})


if __name__ == "__main__":
    unittest.main()
