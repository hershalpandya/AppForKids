import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import REGISTRY, generate, load_registry  # noqa: E402


class AppRegistryTest(unittest.TestCase):
    def test_generates_profile_from_registry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "AppProfile.java"
            generate("petits-pas", output)
            source = output.read_text(encoding="utf-8")
            self.assertIn('LOCALE = "fr-BE"', source)
            self.assertIn('APPLICATION_ID = "be.hershalpandya.appforkids"', source)
            self.assertIn('"P1", "P2", "P3", "P4", "P5", "P6"', source)

    def test_invalid_profiles_and_routes_fail_before_generation(self) -> None:
        original = json.loads(REGISTRY.read_text(encoding="utf-8"))
        for invalid in ("duplicate_package", "locale", "duplicate_grade", "route", "unknown_app"):
            with self.subTest(invalid=invalid), tempfile.TemporaryDirectory() as directory:
                data = json.loads(json.dumps(original))
                if invalid == "duplicate_package":
                    data["apps"][1]["applicationId"] = data["apps"][0]["applicationId"]
                elif invalid == "locale":
                    data["apps"][0]["locale"] = "fr-FR"
                elif invalid == "duplicate_grade":
                    data["apps"][0]["grades"].append("P1")
                elif invalid == "route":
                    data["routes"][0]["sourceLanguage"] = "en"
                else:
                    data["routes"][0]["app"] = "missing"
                path = Path(directory) / "registry.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(ValueError):
                    generate("petits-pas", Path(directory) / "AppProfile.java", path)
                self.assertFalse((Path(directory) / "AppProfile.java").exists())

    def test_duplicate_json_fields_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text('{"apps": [], "apps": [], "routes": []}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate registry field"):
                load_registry(path)
