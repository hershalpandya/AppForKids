"""Check French typography in game drafts through the authoring command."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
COMMAND = REPO / "scripts/check_typography.py"
NNBSP, NBSP = "\u202f", "\u00a0"


class FrenchTypographyTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.draft = Path(directory.name) / "draft.json"

    def check(self, game: Any) -> subprocess.CompletedProcess[str]:
        self.draft.write_text(json.dumps(game, ensure_ascii=False), encoding="utf-8")
        return subprocess.run(
            [sys.executable, COMMAND, "--language", "fr", self.draft],
            capture_output=True,
            text=True,
            cwd=REPO,
        )

    def test_clean_draft_has_no_findings(self) -> None:
        result = self.check(
            {
                "title": "Les jetons à réunir",
                "workedExample": f"Exemple{NBSP}: ● ● et ● font 3 jetons.",
                "questions": [
                    {
                        "prompt": f"Combien de jetons en tout{NNBSP}?",
                        "correctFeedback": f"Bravo{NNBSP}! Il est 10:30, l’heure de jouer.",
                        "retryFeedback": f"Relis le mot «{NBSP}joie{NBSP}»{NNBSP}; compte encore.",
                    }
                ],
            }
        )
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, "", ""))

    def test_space_before_question_mark_is_reported_with_its_field(self) -> None:
        result = self.check({"questions": [{"prompt": "Combien d’étoiles ?"}]})
        self.assertEqual(result.returncode, 1)
        self.assertIn("questions[0].prompt", result.stdout)
        self.assertIn("U+202F before ?", result.stdout)

    def test_missing_space_before_exclamation_and_semicolon_is_reported(self) -> None:
        result = self.check({"retryFeedback": "Bravo! Encore; vas-y."})
        self.assertEqual(result.returncode, 1)
        self.assertIn("U+202F before !", result.stdout)
        self.assertIn("U+202F before ;", result.stdout)

    def test_colon_needs_a_no_break_space(self) -> None:
        for text in ("Exemple : vite ↔ rapidement", f"Exemple{NNBSP}: vite"):
            with self.subTest(text=text):
                result = self.check({"workedExample": text})
                self.assertEqual(result.returncode, 1)
                self.assertIn("U+00A0 before :", result.stdout)

    def test_straight_apostrophe_and_quotes_are_reported(self) -> None:
        result = self.check({"instructions": 'Touche l\'image du mot "chat".'})
        self.assertEqual(result.returncode, 1)
        self.assertIn("U+2019", result.stdout)
        self.assertIn("« »", result.stdout)

    def test_curly_quotes_are_reported(self) -> None:
        result = self.check(
            {"prompt": "Quel mot remplace \u201ccommencer\u201d ou \u2018finir\u2019\u202f?"}
        )
        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stdout.count("use « » with U+00A0 inside"), 3)

    def test_guillemets_need_inner_no_break_spaces(self) -> None:
        result = self.check({"prompt": f"Quel mot remplace « commencer »{NNBSP}?"})
        self.assertEqual(result.returncode, 1)
        self.assertIn("U+00A0 after «", result.stdout)
        self.assertIn("U+00A0 before »", result.stdout)

    def test_synthetic_review_drafts(self) -> None:
        fixtures = REPO / "tests/fixtures/language-review"
        expected = {
            "p1-clean.json": [],
            "p3-clean.json": [],
            "p1-seeded.json": ["questions[0].correctFeedback", "questions[2].retryFeedback"],
            "p3-seeded.json": ["workedExample", "pairs[1].retryFeedback"],
        }
        for name, fields in expected.items():
            with self.subTest(draft=name):
                result = subprocess.run(
                    [sys.executable, COMMAND, "--language", "fr", fixtures / name],
                    capture_output=True,
                    text=True,
                    cwd=REPO,
                )
                self.assertEqual(result.returncode, 1 if fields else 0, result.stdout)
                reported = {line.split(": ")[1] for line in result.stdout.splitlines()}
                self.assertEqual(reported, set(fields))

    def test_unreadable_draft_is_an_error(self) -> None:
        self.draft.write_text("{broken", encoding="utf-8")
        result = subprocess.run(
            [sys.executable, COMMAND, "--language", "fr", self.draft],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("cannot read", result.stderr)


if __name__ == "__main__":
    unittest.main()


class OtherLanguagesTest(unittest.TestCase):
    """The same command checks Dutch and English drafts by their own pack's rules."""

    def test_each_language_uses_its_own_rules(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            draft = Path(directory) / "draft.json"
            draft.write_text(json.dumps({"prompt": f"Combien{NNBSP}?"}), encoding="utf-8")
            for language, status in (("en", 1), ("nl", 1), ("fr", 0)):
                with self.subTest(language=language):
                    result = subprocess.run(
                        [sys.executable, COMMAND, "--language", language, draft],
                        capture_output=True,
                        text=True,
                        cwd=REPO,
                    )
                    self.assertEqual(result.returncode, status, result.stdout + result.stderr)
