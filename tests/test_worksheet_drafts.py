import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from game_format import GameError  # noqa: E402
from worksheet_drafts import DraftError, answer_key, checked_draft, digest, json_bytes  # noqa: E402

SCRIPT = REPO / "scripts/worksheet_drafts.py"
GAME = REPO / "app/src/petitsPas/assets/games/compter-les-etoiles.json"
REVIEW = (
    "Worksheet page 1.\n\n"
    "## Grade guidance\n\nFWB mathematics référentiel, P1 counting to 10.\n\n"
    "## Language review\n\nNo findings.\n"
)


class WorksheetDraftTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "private"
        self.intake = self.base / "intake.json"
        self.intake.write_text(
            json.dumps(
                {
                    "sourceLanguage": "fr",
                    "targetApp": "Petits Pas",
                    "grade": "P1",
                    "learningGoal": "Count stars",
                }
            ),
            encoding="utf-8",
        )
        self.game: dict[str, Any] = json.loads(GAME.read_text(encoding="utf-8"))
        self.game["id"] = "test-stars"
        self.game["revision"] = 1
        # Presentation keys in the bundled starter refer to its original ID.
        self.game.pop("presentation", None)
        for question in self.game["questions"]:
            question.pop("presentation", None)
            question.pop("variations", None)
        self.game_file = self.base / "game.json"
        self.review = self.base / "review.md"
        self.review.write_text(REVIEW, encoding="utf-8")
        self.write_game()

    def write_game(self) -> None:
        self.game_file.write_text(json.dumps(self.game, ensure_ascii=False), encoding="utf-8")

    def run_cli(self, *args: object, ok: bool = True) -> subprocess.CompletedProcess[str]:
        process = subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode == 0, ok, process.stderr)
        return process

    def create(self) -> Path:
        result = self.run_cli(
            "create",
            "--root",
            self.root,
            "--intake",
            self.intake,
            "--game",
            self.game_file,
            "--review",
            self.review,
        )
        return Path(result.stdout.strip())

    def test_create_reopen_correct_and_check_preview(self) -> None:
        first = self.create()
        folder = first.parent.parent.parent
        old_game = first.read_bytes()
        located = self.run_cli(
            "locate", "--root", self.root, "--app", "petits-pas", "--game", "test-stars"
        )
        self.assertEqual(Path(located.stdout.strip()), folder)
        self.game["revision"] = 2
        self.game["questions"][0]["prompt"] = "Compte les étoiles."
        self.write_game()
        previous_review = (first.parent / "source-review.md").read_text()
        self.review.write_text(
            previous_review.replace("Worksheet page 1.", "Page 1 corrected."), encoding="utf-8"
        )
        result = self.run_cli(
            "revise",
            "--folder",
            folder,
            "--game",
            self.game_file,
            "--review",
            self.review,
            "--target-app",
            "petits pas",
        )
        second = Path(result.stdout.strip())
        self.assertEqual(first.read_bytes(), old_game)
        self.assertEqual(json.loads(second.read_text())["revision"], 2)
        revised_review = (second.parent / "source-review.md").read_text()
        self.assertIn("Page 1 corrected", revised_review)
        self.assertNotIn("Revision: 1", revised_review)
        key = (second.parent / "answer-key.md").read_text()
        self.assertIn("- Prompt: Compte les étoiles.", key)
        self.assertIn("- Choices: 3 · **4** ✓ · 5", key)
        self.assertIn("- Retry hint: Compte chaque étoile une fois, puis réessaie.", key)
        self.assertIn("## Language review", key)
        self.assertIn("## Full definition", key)
        self.run_cli("check-preview", second)
        self.run_cli("check-preview", first)

    def test_revisions_saved_with_the_json_only_answer_key_still_check_and_revise(self) -> None:
        first = self.create()
        revision = first.parent
        manifest = json.loads((revision / "manifest.json").read_text(encoding="utf-8"))
        game = json.loads(first.read_text(encoding="utf-8"))
        language = "## Language review\n\nNo findings."
        legacy = answer_key(game, language, "petits-pas", 1).encode("utf-8")
        (revision / "answer-key.md").write_bytes(legacy)
        del manifest["answerKeyFormat"]
        manifest["sha256"]["answer-key.md"] = digest(legacy)
        (revision / "manifest.json").write_bytes(json_bytes(manifest))
        self.run_cli("check-preview", first)
        self.game["revision"] = 2
        self.write_game()
        second = Path(
            self.run_cli(
                "revise",
                "--folder",
                revision.parent.parent,
                "--game",
                self.game_file,
                "--review",
                self.review,
            ).stdout.strip()
        )
        self.assertIn("## Question 1", (second.parent / "answer-key.md").read_text())

    def test_a_review_without_grade_guidance_is_not_saved(self) -> None:
        self.review.write_text(
            "Worksheet page 1.\n\n## Language review\n\nNo findings.\n", encoding="utf-8"
        )
        rejected = self.run_cli(
            "create",
            "--root",
            self.root,
            "--intake",
            self.intake,
            "--game",
            self.game_file,
            "--review",
            self.review,
            ok=False,
        )
        self.assertIn("Grade guidance", rejected.stderr)
        self.assertFalse((self.root / "petits-pas/test-stars").exists())

    def test_lookup_missing_and_ambiguous_requests_folder(self) -> None:
        first = self.create()
        missing = self.run_cli(
            "locate", "--root", self.root, "--app", "petits-pas", "--game", "missing", ok=False
        )
        self.assertIn("Ask the parent for the draft folder", missing.stderr)
        import shutil

        shutil.copytree(first.parent.parent.parent, self.root / "duplicate")
        duplicate = self.run_cli(
            "locate", "--root", self.root, "--app", "petits-pas", "--game", "test-stars", ok=False
        )
        self.assertIn("Found 2", duplicate.stderr)

    def test_revision_requires_same_id_next_revision_and_same_target(self) -> None:
        first = self.create()
        folder = first.parent.parent.parent
        self.game["revision"] = 2
        self.write_game()
        wrong_app = self.run_cli(
            "revise",
            "--folder",
            folder,
            "--game",
            self.game_file,
            "--review",
            self.review,
            "--target-app",
            "Little Steps",
            ok=False,
        )
        self.assertIn("independent draft and new intake", wrong_app.stderr)
        self.game["id"] = "another-game"
        self.write_game()
        self.assertIn(
            "game ID",
            self.run_cli(
                "revise",
                "--folder",
                folder,
                "--game",
                self.game_file,
                "--review",
                self.review,
                ok=False,
            ).stderr,
        )
        self.game["id"] = "test-stars"
        self.game["revision"] = 3
        self.write_game()
        self.assertIn(
            "increment",
            self.run_cli(
                "revise",
                "--folder",
                folder,
                "--game",
                self.game_file,
                "--review",
                self.review,
                ok=False,
            ).stderr,
        )
        self.assertEqual(len(list((folder / "revisions").iterdir())), 1)

    def test_invalid_or_tampered_material_blocks_preview_and_revision(self) -> None:
        first = self.create()
        folder = first.parent.parent.parent
        (first.parent / "answer-key.md").write_text("old key", encoding="utf-8")
        self.assertIn("changed", self.run_cli("check-preview", first, ok=False).stderr)
        self.game["revision"] = 2
        self.write_game()
        self.assertIn(
            "changed",
            self.run_cli(
                "revise",
                "--folder",
                folder,
                "--game",
                self.game_file,
                "--review",
                self.review,
                ok=False,
            ).stderr,
        )

    def test_invalid_intake_review_and_typography_do_not_create_drafts(self) -> None:
        self.intake.write_text("{}", encoding="utf-8")
        self.run_cli(
            "create",
            "--root",
            self.root,
            "--intake",
            self.intake,
            "--game",
            self.game_file,
            "--review",
            self.review,
            ok=False,
        )
        self.assertFalse(self.root.exists())
        self.intake.write_text(
            json.dumps(
                {
                    "sourceLanguage": "fr",
                    "targetApp": "Petits Pas",
                    "grade": "P1",
                    "learningGoal": "Count",
                }
            )
        )
        self.review.write_text("Source review without language review", encoding="utf-8")
        self.run_cli(
            "create",
            "--root",
            self.root,
            "--intake",
            self.intake,
            "--game",
            self.game_file,
            "--review",
            self.review,
            ok=False,
        )
        self.assertFalse((self.root / "petits-pas/test-stars").exists())
        self.review.write_text(REVIEW, encoding="utf-8")
        self.game["title"] = "Question ?"
        self.write_game()
        self.run_cli(
            "create",
            "--root",
            self.root,
            "--intake",
            self.intake,
            "--game",
            self.game_file,
            "--review",
            self.review,
            ok=False,
        )
        self.assertFalse((self.root / "petits-pas/test-stars").exists())


DUTCH_GAME = REPO / "tests/fixtures/kleine-stapjes/samen-tot-tien.json"
DUTCH_REVIEW = (
    "Splitsen en samen tot 10, researched without a worksheet.\n\n"
    "## Grade guidance\n\nFlemish minimumdoelen, kleuter 2.2.2 and 4th year 2.1.1.\n\n"
    "## Language review\n\nNo findings.\n"
)


class KleineStapjesDraftTest(unittest.TestCase):
    """A Flemish Dutch draft follows its own app's grades, vocabulary and typography."""

    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "private"
        self.intake = self.base / "intake.json"
        self.intake.write_text(
            json.dumps(
                {
                    "sourceLanguage": "nl",
                    "targetApp": "Kleine Stapjes",
                    "grade": "Leerjaar 1",
                    "learningGoal": "Samen tellen tot 10",
                }
            ),
            encoding="utf-8",
        )
        self.game: dict[str, Any] = json.loads(DUTCH_GAME.read_text(encoding="utf-8"))
        self.game_file = self.base / "game.json"
        self.review = self.base / "review.md"
        self.review.write_text(DUTCH_REVIEW, encoding="utf-8")

    def test_the_draft_gate_checks_app_grade_and_typography(self) -> None:
        game = checked_draft(self.game, "draft", "kleine-stapjes", "Leerjaar 1")
        self.assertEqual(game["year"], "Leerjaar 1")
        with self.assertRaisesRegex(DraftError, "does not match the saved intake"):
            checked_draft(self.game, "draft", "kleine-stapjes", "Leerjaar 2")
        with self.assertRaisesRegex(GameError, "unsupported year 'P1'"):
            checked_draft({**self.game, "year": "P1"}, "draft", "kleine-stapjes")
        with self.assertRaisesRegex(DraftError, "not yet available for Little Steps"):
            checked_draft(self.game, "draft", "little-steps")
        with self.assertRaisesRegex(DraftError, "nl-BE typography check failed"):
            checked_draft({**self.game, "title": "Samen tot tien !"}, "draft", "kleine-stapjes")

    def create(self, ok: bool = True) -> subprocess.CompletedProcess[str]:
        self.game_file.write_text(json.dumps(self.game, ensure_ascii=False), encoding="utf-8")
        process = subprocess.run(
            [
                sys.executable,
                str(SCRIPT),
                "create",
                "--root",
                str(self.root),
                "--intake",
                str(self.intake),
                "--game",
                str(self.game_file),
                "--review",
                str(self.review),
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(process.returncode == 0, ok, process.stderr)
        return process

    def test_a_flemish_draft_is_saved_under_its_app_and_checks_for_preview(self) -> None:
        saved = Path(self.create().stdout.strip())
        self.assertEqual(
            saved.parent.parent.parent, (self.root / "kleine-stapjes/samen-tot-tien").resolve()
        )
        self.assertEqual(json.loads(saved.read_text(encoding="utf-8"))["app"], "kleine-stapjes")
        key = (saved.parent / "answer-key.md").read_text(encoding="utf-8")
        self.assertIn("**Samen tot 10** · Leerjaar 1", key)
        self.assertIn("- Choices: 7 · **8** ✓ · 9", key)
        subprocess.run([sys.executable, str(SCRIPT), "check-preview", str(saved)], check=True)

    def test_french_typography_other_grades_and_untagged_french_games_are_refused(self) -> None:
        cases: list[tuple[str, Any]] = [
            ("title", "Samen tot 10\u202f!"),
            ("year", "P1"),
            ("year", "Leerjaar 2"),
            ("app", "petits-pas"),
        ]
        for field, value in cases:
            with self.subTest(field=field, value=value):
                original = self.game[field]
                self.game[field] = value
                self.create(ok=False)
                self.game[field] = original
                self.assertFalse((self.root / "kleine-stapjes/samen-tot-tien").exists())
        self.game["classification"] = [{"subject": "french", "topics": ["synonyms"]}]
        self.create(ok=False)


if __name__ == "__main__":
    unittest.main()
