"""The APK smoke walk tells apart every form of a starter from what its screen shows."""

import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from android_screen import (  # noqa: E402
    spaced,
)
from app_registry import registry  # noqa: E402
from smoke_test import (  # noqa: E402
    PETITS_PAS_STARTERS,
    UI,
    forms_on_screen,
    pair_sets,
    pair_sets_on_screen,
    question_forms,
)

# What every game screen shows besides the question or the words.
CHROME = {
    spaced(UI.text("question_progress", 1, 3)),
    spaced(UI.text("next")),
    spaced(UI.text("finish")),
    spaced(UI.text("back_to_catalogue")),
}
FIXTURE = ROOT / "tests/fixtures/starter-catalogue"


def starters() -> list[tuple[str, dict[str, Any]]]:
    games = []
    for app in registry().apps:
        if app.id == "petits-pas":
            ids = list(PETITS_PAS_STARTERS)
        else:
            plan_path = app.folder / "smoke-test.json"
            if not plan_path.is_file():
                continue
            plan = json.loads(plan_path.read_text(encoding="utf-8"))
            ids = [plan["choices"], plan["pairs"]]
        for game_id in ids:
            game = json.loads((app.assets / f"games/{game_id}.json").read_text(encoding="utf-8"))
            games.append((app.id, game))
    return games


def question_labels(form: dict[str, Any]) -> set[str]:
    rows = [row for row in form["visualRows"] if "★" not in row]
    return {spaced(text) for text in (form["prompt"], *form["choices"], *rows)} | CHROME


def pair_labels(pairs: list[dict[str, Any]]) -> set[str]:
    return {spaced(pair[side]) for pair in pairs for side in ("left", "right")} | CHROME


class SmokeFormsTest(unittest.TestCase):
    def test_each_question_form_is_the_only_one_its_screen_matches(self) -> None:
        for app_id, game in starters():
            if "questions" not in game:
                continue
            for index, form in enumerate(question_forms(game)):
                with self.subTest(app=app_id, game=game["id"], form=index):
                    self.assertEqual(forms_on_screen(game, question_labels(form)), [form])

    def test_each_set_of_pairs_is_the_only_one_its_screen_matches(self) -> None:
        for app_id, game in starters():
            if "pairs" not in game:
                continue
            for index, pairs in enumerate(pair_sets(game)):
                with self.subTest(app=app_id, game=game["id"], set=index):
                    self.assertEqual(pair_sets_on_screen(game, pair_labels(pairs)), [pairs])

    def test_petits_pas_starters_cover_both_kinds_of_variations(self) -> None:
        games = {game["id"]: game for app_id, game in starters() if app_id == "petits-pas"}
        stars = games["compter-les-etoiles"]
        self.assertGreater(len(question_forms(stars)), len(stars["questions"]))
        self.assertGreater(len(pair_sets(games["les-mots-de-meme-sens"])), 1)

    def test_the_matching_starters_filters_list_only_that_game(self) -> None:
        """show_only narrows the long bundled catalogue to a list that fits on screen."""
        app = registry().app("petits-pas")
        games_dir = app.assets / "games"
        catalogue = json.loads((games_dir / "catalogue.json").read_text(encoding="utf-8"))
        games = [
            json.loads((games_dir / name).read_text(encoding="utf-8"))
            for name in catalogue["games"]
        ]
        target = next(game for game in games if game["id"] == PETITS_PAS_STARTERS[1])
        [wanted, *_] = target["classification"]
        listed = [
            game["id"]
            for game in games
            if game["year"] == target["year"]
            and any(
                entry["subject"] == wanted["subject"] and wanted["topics"][0] in entry["topics"]
                for entry in game["classification"]
            )
        ]
        self.assertEqual(listed, [target["id"]])

    def test_the_ci_starter_fixture_matches_the_bundled_first_forms(self) -> None:
        """CI packages the revision 1 fixture, whose spaces are plain, but the walk reads the
        bundled revision: each fixture screen must still match the bundled game's first form."""
        app = registry().app("petits-pas")
        for game_id in PETITS_PAS_STARTERS:
            bundled = json.loads((app.assets / f"games/{game_id}.json").read_text("utf-8"))
            fixture = json.loads((FIXTURE / f"{game_id}.json").read_text(encoding="utf-8"))
            with self.subTest(game=game_id):
                # A revision 1 game takes its classification from the vocabulary's legacy map,
                # which the walk's filters must find under the bundled game's labels.
                vocabulary = json.loads((app.assets / "classification-v1.json").read_text("utf-8"))
                legacy = vocabulary["legacy"][f"{game_id}@{fixture['revision']}"]
                self.assertEqual(legacy, bundled["classification"])
                self.assertEqual(fixture["year"], bundled["year"])
                for index, form in enumerate(fixture.get("questions", ())):
                    self.assertEqual(
                        forms_on_screen(bundled, question_labels(form)),
                        [bundled["questions"][index]],
                    )
                if "pairs" in fixture:
                    self.assertEqual(
                        pair_sets_on_screen(bundled, pair_labels(fixture["pairs"])),
                        [bundled["pairs"]],
                    )


if __name__ == "__main__":
    unittest.main()
