"""Kleine Stapjes packages its own approved starters and refuses other apps' games and approvals."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
COMMAND = REPO / "scripts/release.py"
GAMES = REPO / "app/src/kleineStapjes/assets/games"
STARTERS = {"splitsen-en-optellen-tot-10.json", "tel-en-koppel.json"}


class KleineStapjesReleaseTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)

    def release(self, *arguments: str | Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, COMMAND, *arguments], capture_output=True, text=True, cwd=REPO
        )

    def package(self, *arguments: str | Path) -> subprocess.CompletedProcess[str]:
        return self.release(
            "package-catalogue", self.workspace / "out", "--app", "kleine-stapjes", *arguments
        )

    def test_the_starters_package_with_their_dutch_clips_and_card_picture(self) -> None:
        result = self.package("--with-media")
        self.assertEqual(result.returncode, 0, result.stderr)
        out = self.workspace / "out"
        catalogue = json.loads((out / "games/catalogue.json").read_text(encoding="utf-8"))
        self.assertEqual(set(catalogue["games"]), STARTERS)
        for name in STARTERS:
            game = json.loads((out / "games" / name).read_text(encoding="utf-8"))
            self.assertEqual(game["app"], "kleine-stapjes")
        manifest = json.loads((out / "audio/manifest.json").read_text(encoding="utf-8"))
        self.assertIn("game-tel-en-koppel-retry", manifest["clips"])
        self.assertTrue((out / "audio/game-tel-en-koppel-retry.mp3").is_file())
        self.assertTrue((out / "art/games/tel-en-koppel.webp").is_file())
        self.assertFalse((out / "art/manifest.json").exists())

    def test_a_petits_pas_game_is_not_a_kleine_stapjes_draft(self) -> None:
        draft = REPO / "app/src/petitsPas/assets/games/compter-les-etoiles.json"
        result = self.release("validate", "--app", "kleine-stapjes", draft)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_a_petits_pas_game_asset_cannot_join_the_starters(self) -> None:
        sys.path.insert(0, str(REPO / "scripts"))
        from release import ReleaseError, context_for, receipt, starter_games

        starter = self.workspace / "games"
        shutil.copytree(GAMES, starter)
        planets = REPO / "app/src/petitsPas/assets/games/les-planetes.json"
        shutil.copyfile(planets, starter / planets.name)
        catalogue = json.loads((starter / "catalogue.json").read_text(encoding="utf-8"))
        (starter / "catalogue.json").write_text(
            json.dumps({"games": [*catalogue["games"], planets.name]}), encoding="utf-8"
        )
        approvals = json.loads((REPO / "app/src/kleineStapjes/starter-approvals.json").read_text())
        approvals["les-planetes"] = receipt(json.loads(planets.read_text()))["sha256"]
        (starter / "approvals.json").write_text(json.dumps(approvals), encoding="utf-8")
        with self.assertRaisesRegex(ReleaseError, "different app"):
            starter_games(context_for("kleine-stapjes", starter))

    def test_a_kleine_stapjes_starter_is_not_a_petits_pas_draft(self) -> None:
        result = self.release("validate", "--app", "petits-pas", GAMES / "tel-en-koppel.json")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_another_apps_release_selection_is_refused(self) -> None:
        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps({"app": "petits-pas", "store": None, "games": []}), encoding="utf-8"
        )
        result = self.package("--selection", selection)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different app", result.stderr)

    def test_a_petits_pas_approval_is_not_found_for_kleine_stapjes(self) -> None:
        store = self.workspace / "approved"
        (store / "petits-pas").mkdir(parents=True)
        (store / "petits-pas/les-planetes@1.json").write_text("{}", encoding="utf-8")
        (store / "les-planetes@1.json").write_text("{}", encoding="utf-8")
        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps(
                {"app": "kleine-stapjes", "store": str(store), "games": ["les-planetes@1"]}
            ),
            encoding="utf-8",
        )
        result = self.package("--selection", selection)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("is not approved", result.stderr)


if __name__ == "__main__":
    unittest.main()
