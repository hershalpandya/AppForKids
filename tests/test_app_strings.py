import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from app_registry import registry  # noqa: E402
from app_strings import AppStrings, formatted, unescaped  # noqa: E402
from jsonio import DataError  # noqa: E402


class AppStringsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.petits_pas = AppStrings.load(registry().app("petits-pas"))

    def test_strings_read_as_the_app_shows_them(self) -> None:
        self.assertEqual("Qui va jouer ?", self.petits_pas.text("who_plays"))
        self.assertEqual("Changer d’enfant", self.petits_pas.text("change_child"))
        self.assertEqual("Année : P1", self.petits_pas.text("year_filter", "P1"))
        self.assertEqual("Question 2 sur 3", self.petits_pas.text("question_progress", 2, 3))

    def test_android_escapes_and_quotes_resolve(self) -> None:
        self.assertEqual("l'école", unescaped("l\\'école"))
        self.assertEqual(' a "b"\n', unescaped('" a \\"b\\"\\n"'))
        self.assertEqual(" :", unescaped("\\u00A0:"))
        self.assertEqual("2 sur 3", formatted("%2$d sur %1$s", (3, 2)))

    def test_a_pattern_captures_each_placeholder(self) -> None:
        question = self.petits_pas.pattern("parent_question", r"(\d+)", r"([+×])", r"(\d+)")
        match = question.fullmatch("Combien font 3 × 4 ?")
        assert match is not None
        self.assertEqual(("3", "×", "4"), match.groups())

    def test_a_plural_follows_the_language_rule_for_its_count(self) -> None:
        self.assertEqual(
            "Cette question\u00a0: 2 points · Score\u00a0: 4/20",
            self.petits_pas.quantity("question_points", 2, 2, 4, 20),
        )
        # French counts 0 as one: « 0 point ».
        self.assertEqual(
            "+0 point · Score\u00a0: 4/20", self.petits_pas.quantity("points_won", 0, 0, 4, 20)
        )
        english = AppStrings.load(registry().app("little-steps"))
        self.assertEqual("+0 points · Score: 4/20", english.quantity("points_won", 0, 0, 4, 20))
        self.assertEqual("+1 point · Score: 5/20", english.quantity("points_won", 1, 1, 5, 20))
        with self.assertRaises(DataError):
            self.petits_pas.quantity("question_progress", 1)

    def test_a_build_type_overrides_the_app_name(self) -> None:
        app = registry().app("kleine-stapjes")
        self.assertEqual("Kleine Stapjes", AppStrings.load(app).text("app_name"))
        self.assertEqual(
            "Kleine Stapjes · Proefversie", AppStrings.load(app, "debug").text("app_name")
        )

    def test_a_missing_string_or_argument_is_an_error(self) -> None:
        with self.assertRaises(DataError):
            self.petits_pas.text("no_such_string")
        with self.assertRaises(DataError):
            self.petits_pas.text("year_filter")


if __name__ == "__main__":
    unittest.main()
