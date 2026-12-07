"""The APK smoke walk tells apart every form of a starter from what its screen shows."""

import json
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from app_registry import registry  # noqa: E402
from smoke_test import (  # noqa: E402
    PETITS_PAS_STARTERS,
    forms_on_screen,
    pair_sets,
    pair_sets_on_screen,
    question_forms,
    spaced,
)

# What every game screen shows besides the question or the words.
CHROME = {"Question 1 sur 3", "Suivant", "Terminer", "Retour aux jeux"}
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

    def test_the_ci_starter_fixture_matches_the_bundled_first_forms(self) -> None:
        """CI packages the revision 1 fixture, whose spaces are plain, but the walk reads the
        bundled revision: each fixture screen must still match the bundled game's first form."""
        app = registry().app("petits-pas")
        for game_id in PETITS_PAS_STARTERS:
            bundled = json.loads((app.assets / f"games/{game_id}.json").read_text("utf-8"))
            fixture = json.loads((FIXTURE / f"{game_id}.json").read_text(encoding="utf-8"))
            with self.subTest(game=game_id):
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
