import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import typography  # noqa: E402
from app_registry import registry  # noqa: E402
from check_dutch_typography import findings as dutch  # noqa: E402

FRENCH_QUESTION = {"prompt": "Combien d’étoiles ?"}
DUTCH_QUESTION = {"prompt": "Hoeveel sterren?"}


class DutchTypographyTest(unittest.TestCase):
    def test_dutch_text_passes_and_a_blank_is_not_punctuation(self) -> None:
        game = {
            "prompt": "Welk getal ontbreekt?",
            "visualRows": ["4 + ? = 9", "? + 3 = 10"],
            "workedExample": "Voorbeeld: 3 en 2 is samen 5.",
            "retryFeedback": "Tel de auto’s nog eens! Zeg “samen”.",
        }
        self.assertEqual(list(dutch(game)), [])

    def test_french_habits_are_reported(self) -> None:
        for text, message in (
            ("Hoeveel sterren ?", "space before ?"),
            ("Voorbeeld : 3 en 2", "space before :"),
            ("Goed zo !", "space before !"),
            ("Zeg « samen ».", "instead of «"),
            ("auto's", "apostrophe"),
            ('Zeg "samen".', 'instead of "'),
        ):
            with self.subTest(text=text):
                found = list(dutch({"prompt": text}))
                self.assertTrue(found)
                self.assertIn(message, found[0])


class AppTypographyTest(unittest.TestCase):
    def test_each_app_is_checked_in_its_own_language(self) -> None:
        petits_pas = registry().app("petits-pas")
        kleine_stapjes = registry().app("kleine-stapjes")
        self.assertIsNone(typography.failure(petits_pas, FRENCH_QUESTION))
        self.assertIsNone(typography.failure(kleine_stapjes, DUTCH_QUESTION))
        french_problem = typography.failure(petits_pas, DUTCH_QUESTION)
        self.assertIsNotNone(french_problem)
        self.assertIn("fr-BE typography", str(french_problem))
        self.assertIn("nl-BE typography", str(typography.failure(kleine_stapjes, FRENCH_QUESTION)))

    def test_a_language_without_a_check_reports_nothing(self) -> None:
        little_steps = registry().app("little-steps")
        self.assertFalse(typography.covered(little_steps))
        self.assertEqual(typography.findings(little_steps, {"prompt": "Anything !"}), [])


if __name__ == "__main__":
    unittest.main()
