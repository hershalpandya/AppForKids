import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import REGISTRY, load_registry  # noqa: E402
from worksheet_intake import resolve_intake  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
VALID = {
    "sourceLanguage": "French",
    "targetApp": "Petits Pas",
    "grade": "P1",
    "learningGoal": "Count stars",
}


class WorksheetIntakeTest(unittest.TestCase):
    def test_complete_requests_resolve_profile_route_grade_and_reviews(self) -> None:
        for grade in ("P1", "P2", "P3", "P4", "P5", "P6"):
            with self.subTest(grade=grade):
                result = resolve_intake({**VALID, "sourceLanguage": "fr-BE", "grade": grade})
                self.assertTrue(result["ok"])
                self.assertEqual(result["intake"]["sourceLanguage"], "fr")
                self.assertEqual(result["profile"]["locale"], "fr-BE")
                self.assertEqual(result["profile"]["schoolSystem"], "fwb")
                self.assertEqual(result["grade"], grade)
                self.assertEqual(result["route"]["app"], "petits-pas")
                self.assertIn("french-language-review", result["reviewRequirements"])

    def test_missing_and_invalid_values_produce_field_issues_and_options(self) -> None:
        result = resolve_intake({})
        self.assertFalse(result["ok"])
        issues = {item["field"]: item for item in result["issues"]}
        self.assertEqual(set(issues), {"sourceLanguage", "targetApp", "grade", "learningGoal"})
        self.assertIn("Petits Pas", issues["targetApp"]["options"])
        self.assertIn("Little Steps", issues["targetApp"]["options"])
        self.assertEqual(
            issues["grade"]["options"],
            sorted(
                [f"P{n}" for n in range(1, 7)]
                + [f"Leerjaar {n}" for n in range(1, 7)]
                + [f"Class {n}" for n in range(1, 6)]
            ),
        )
        for field, value in (
            ("targetApp", "unknown"),
            ("grade", "P7"),
            ("grade", "Class 1"),
            ("grade", "Leerjaar 1"),
            ("sourceLanguage", "French or Dutch"),
            ("learningGoal", " "),
        ):
            with self.subTest(field=field):
                result = resolve_intake({**VALID, field: value})
                self.assertFalse(result["ok"])
                self.assertIn(field, [item["field"] for item in result["issues"]])

    def test_cross_language_is_rejected_even_when_adaptation_is_requested(self) -> None:
        result = resolve_intake({**VALID, "sourceLanguage": "nl", "adaptationRequested": True})
        self.assertFalse(result["ok"])
        issue = next(item for item in result["issues"] if item["code"] == "unsupported_route")
        self.assertIn("target app's language", issue["message"])
        self.assertIn("independent game", issue["message"])
        self.assertEqual(issue["options"], ["fr"])

    def test_future_cross_language_routes_require_opt_in_and_explicit_adaptation(self) -> None:
        data: dict[str, Any] = json.loads(REGISTRY.read_text(encoding="utf-8"))
        route = {
            "sourceLanguage": "nl",
            "app": "petits-pas",
            "enabled": False,
            "requiresAdaptation": True,
            "reviewRequirements": ["adaptation-review"],
        }
        data["routes"].append(route)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "apps.json"

            def save() -> None:
                path.write_text(json.dumps(data), encoding="utf-8")

            save()
            request = {**VALID, "sourceLanguage": "nl", "adaptationRequested": True}
            self.assertFalse(resolve_intake(request, path)["ok"])
            route["enabled"] = True
            save()
            self.assertEqual(
                resolve_intake({**request, "adaptationRequested": False}, path)["issues"][0][
                    "code"
                ],
                "required",
            )
            self.assertTrue(resolve_intake(request, path)["ok"])
            route["requiresAdaptation"] = False
            save()
            with self.assertRaisesRegex(ValueError, "require explicit adaptation"):
                load_registry(path)

    def test_cli_rejects_incomplete_unknown_and_cross_language_requests(self) -> None:
        for request in ({}, {**VALID, "targetApp": "unknown"}, {**VALID, "sourceLanguage": "en"}):
            with self.subTest(request=request):
                process = subprocess.run(
                    [sys.executable, REPO / "scripts/worksheet_intake.py"],
                    input=json.dumps(request),
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(process.returncode, 0)
                self.assertFalse(json.loads(process.stdout)["ok"])
        process = subprocess.run(
            [sys.executable, REPO / "scripts/worksheet_intake.py"],
            input=json.dumps(VALID),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(process.returncode, 0)
        self.assertEqual(json.loads(process.stdout)["intake"]["targetApp"], "petits-pas")

    def test_kleine_stapjes_resolves_every_leerjaar_with_its_flemish_route(self) -> None:
        dutch = {**VALID, "targetApp": "Kleine Stapjes", "sourceLanguage": "Nederlands"}
        for number in range(1, 7):
            with self.subTest(grade=number):
                result = resolve_intake({**dutch, "grade": f"leerjaar {number}"})
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["grade"], f"Leerjaar {number}")
                self.assertEqual(result["intake"]["targetApp"], "kleine-stapjes")
                self.assertEqual(result["intake"]["sourceLanguage"], "nl")
                self.assertEqual(result["profile"]["locale"], "nl-BE")
                self.assertEqual(result["profile"]["schoolSystem"], "flanders")
                self.assertIn("flemish-dutch-language-review", result["reviewRequirements"])
                self.assertIn("flanders-grade-fit", result["reviewRequirements"])

    def test_grades_from_another_school_system_are_rejected_with_local_labels(self) -> None:
        dutch = {**VALID, "targetApp": "Kleine Stapjes", "sourceLanguage": "nl"}
        for grade in ("P1", "Class 1", "Leerjaar 7", "1"):
            with self.subTest(grade=grade):
                result = resolve_intake({**dutch, "grade": grade})
                self.assertFalse(result["ok"])
                issue = next(item for item in result["issues"] if item["field"] == "grade")
                self.assertEqual(issue["options"], [f"Leerjaar {n}" for n in range(1, 7)])
        french = resolve_intake({**dutch, "sourceLanguage": "fr", "grade": "Leerjaar 1"})
        self.assertFalse(french["ok"])
        self.assertIn("unsupported_route", [item["code"] for item in french["issues"]])

    def test_little_steps_accepts_all_classes_and_rejects_foreign_grades_and_routes(self) -> None:
        english = {**VALID, "targetApp": "Little Steps", "sourceLanguage": "English"}
        classes = [f"Class {number}" for number in range(1, 6)]
        for grade in classes:
            with self.subTest(grade=grade):
                result = resolve_intake({**english, "grade": grade.lower()})
                self.assertTrue(result["ok"], result)
                self.assertEqual(result["grade"], grade)
                self.assertEqual(result["profile"]["locale"], "en-IN")
                self.assertEqual(result["profile"]["schoolSystem"], "cbse")
                self.assertEqual(result["intake"]["targetApp"], "little-steps")
                self.assertEqual(result["intake"]["sourceLanguage"], "en")
                self.assertIn("indian-english-language-review", result["reviewRequirements"])
                self.assertIn("cbse-grade-fit", result["reviewRequirements"])
        for grade in ("P1", "Leerjaar 1", "Class 6", "1"):
            with self.subTest(grade=grade):
                result = resolve_intake({**english, "grade": grade})
                self.assertFalse(result["ok"])
                issue = next(item for item in result["issues"] if item["field"] == "grade")
                self.assertEqual(issue["options"], classes)
        french = resolve_intake({**english, "sourceLanguage": "fr", "grade": "Class 2"})
        self.assertFalse(french["ok"])
        self.assertIn("unsupported_route", [item["code"] for item in french["issues"]])

    def test_conflicting_input_fields_and_invalid_data_are_rejected(self) -> None:
        for raw in ('{"targetApp": "Petits Pas", "targetApp": "Little Steps"}', "[]", "{"):
            with self.subTest(raw=raw):
                process = subprocess.run(
                    [sys.executable, REPO / "scripts/worksheet_intake.py"],
                    input=raw,
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertNotEqual(process.returncode, 0)
                self.assertFalse(json.loads(process.stdout)["ok"])

    def test_registry_decides_which_grades_accept_drafts(self) -> None:
        data: dict[str, Any] = json.loads(REGISTRY.read_text(encoding="utf-8"))
        data["apps"][0]["draftGrades"].remove("P6")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "apps.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            self.assertTrue(resolve_intake({**VALID, "grade": "P5"}, path)["ok"])
            self.assertFalse(resolve_intake({**VALID, "grade": "P6"}, path)["ok"])

    def test_missing_source_options_describe_the_worksheet_not_the_target(self) -> None:
        result = resolve_intake({**VALID, "sourceLanguage": None})
        issue = next(item for item in result["issues"] if item["field"] == "sourceLanguage")
        self.assertEqual(issue["options"], ["en", "fr", "nl"])

    def test_invalid_route_and_grade_configuration_fails_registry_validation(self) -> None:
        original: dict[str, Any] = json.loads(REGISTRY.read_text(encoding="utf-8"))
        for mutation in ("duplicate", "not_boolean", "no_review", "unknown_draft_grade"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                data = json.loads(json.dumps(original))
                if mutation == "duplicate":
                    data["routes"].append(data["routes"][0])
                elif mutation == "not_boolean":
                    data["routes"][0]["enabled"] = "true"
                elif mutation == "no_review":
                    data["routes"][0]["reviewRequirements"] = []
                else:
                    data["apps"][0]["draftGrades"].append("Class 1")
                path = Path(directory) / "apps.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    resolve_intake(VALID, path)
