import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from preview_review import check, prepare  # noqa: E402
from release import ReleaseError  # noqa: E402
from worksheet_drafts import DraftError  # noqa: E402


class PreviewReviewTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.draft = self.root / "game.json"
        self.review = self.root / "review.json"
        self.draft.write_bytes((REPO / "tests/fixtures/language-review/p1-clean.json").read_bytes())
        prepare(self.draft, self.review)
        self.data = json.loads(self.review.read_text())
        for entry in self.data["reviews"].values():
            entry.update(reviewer="Reviewer", notes="Checked each item.")
        self.save()

    def save(self) -> None:
        self.review.write_text(json.dumps(self.data), encoding="utf-8")

    def test_exact_review_and_stale_draft(self) -> None:
        check(self.draft, self.review, "petits-pas")
        self.draft.write_bytes(self.draft.read_bytes() + b" ")
        with self.assertRaisesRegex(DraftError, "exact draft"):
            check(self.draft, self.review, "petits-pas")

    def test_incomplete_review_and_wrong_app_block(self) -> None:
        self.data["reviews"]["answers"]["notes"] = ""
        self.save()
        with self.assertRaises(ReleaseError):
            check(self.draft, self.review, "petits-pas")
        with self.assertRaisesRegex(DraftError, "not yet available for Little Steps"):
            check(self.draft, self.review, "little-steps")
        # A Petits Pas draft cannot be reviewed or previewed as another app's game.
        with self.assertRaisesRegex(ReleaseError, "different app"):
            check(self.draft, self.review, "kleine-stapjes")

    def test_findings_and_assets(self) -> None:
        self.data["findings"] = [
            {"description": "Wrong answer", "severity": "blocking", "disposition": "unresolved"}
        ]
        self.save()
        with self.assertRaisesRegex(DraftError, "Resolve every"):
            check(self.draft, self.review, "petits-pas")
        self.data["findings"][0].update(severity="preference")
        self.save()
        check(self.draft, self.review, "petits-pas")
        self.data["assets"]["audio/wrong.mp3"] = "bad"
        self.save()
        with self.assertRaisesRegex(DraftError, "referenced assets"):
            check(self.draft, self.review, "petits-pas")

    def test_helper_requires_evidence_before_adb(self) -> None:
        result = subprocess.run(
            ["bash", str(REPO / "scripts/preview-worksheet.sh"), str(self.draft)],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--review", result.stderr)

    def test_installed_apk_must_have_reviewed_vocabulary(self) -> None:
        apk = self.root / "preview.apk"
        with ZipFile(apk, "w") as archive:
            archive.writestr("assets/classification-v1.json", b"old vocabulary")
        with self.assertRaisesRegex(DraftError, "outdated"):
            check(self.draft, self.review, "petits-pas", apk)
        with ZipFile(apk, "w") as archive:
            archive.write(
                REPO / "app/src/petitsPas/assets/classification-v1.json",
                "assets/classification-v1.json",
            )
        check(self.draft, self.review, "petits-pas", apk)

    def test_missing_or_mismatched_audio_is_rejected(self) -> None:
        game = json.loads(self.draft.read_text(encoding="utf-8"))
        game["questions"][0]["presentation"] = {"prompt": {"clip": "game-les-mots-amis-missing"}}
        self.draft.write_text(json.dumps(game, ensure_ascii=False), encoding="utf-8")
        with self.assertRaisesRegex(DraftError, "Audio does not match"):
            prepare(self.draft, self.root / "new-review.json")


class KleineStapjesPreviewReviewTest(unittest.TestCase):
    def test_a_flemish_draft_is_reviewed_for_its_own_app(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            draft = root / "game.json"
            review = root / "review.json"
            draft.write_bytes(
                (REPO / "tests/fixtures/kleine-stapjes/samen-tot-tien.json").read_bytes()
            )
            prepare(draft, review, "kleine-stapjes")
            data = json.loads(review.read_text(encoding="utf-8"))
            self.assertEqual(data["app"], "kleine-stapjes")
            self.assertEqual(data["grade"], "Leerjaar 1")
            self.assertEqual(
                set(data["assets"]), {"classification-v1.json", "art/argile/star.webp"}
            )
            for entry in data["reviews"].values():
                entry.update(reviewer="Reviewer", notes="Checked each item.")
            review.write_text(json.dumps(data), encoding="utf-8")
            check(draft, review, "kleine-stapjes")
            with self.assertRaisesRegex(ReleaseError, "different app"):
                check(draft, review, "petits-pas")
            with ZipFile(root / "preview.apk", "w") as archive:
                # A Petits Pas preview APK: same file name, another app's vocabulary.
                archive.write(
                    REPO / "app/src/petitsPas/assets/classification-v1.json",
                    "assets/classification-v1.json",
                )
                archive.write(
                    REPO / "app/src/main/assets/art/argile/star.webp",
                    "assets/art/argile/star.webp",
                )
            with self.assertRaisesRegex(DraftError, "outdated classification-v1.json"):
                check(draft, review, "kleine-stapjes", root / "preview.apk")


if __name__ == "__main__":
    unittest.main()
