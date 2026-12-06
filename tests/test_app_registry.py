import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ElementTree
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import APP_SOURCES, REGISTRY, REPO, generate, load_registry, registry  # noqa: E402


class AppRegistryTest(unittest.TestCase):
    def test_generates_profile_from_registry(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "AppProfile.java"
            generate("petits-pas", output)
            source = output.read_text(encoding="utf-8")
            self.assertIn('LOCALE = "fr-BE"', source)
            self.assertIn('APPLICATION_ID = "be.hershalpandya.appforkids"', source)
            self.assertIn(
                'GRADES = Collections.unmodifiableList(Arrays.asList("P1", "P2", "P3", "P4", '
                '"P5", "P6"))',
                source,
            )

    def test_registry_answers_app_and_route_questions(self) -> None:
        apps = registry()
        self.assertEqual(apps.app("petits-pas").grades, ("P1", "P2", "P3", "P4", "P5", "P6"))
        for spelling in ("Petits Pas", "petits-pas", "PETITS PAS", "petits_pas"):
            with self.subTest(spelling=spelling):
                self.assertEqual([app.id for app in apps.find_apps(spelling)], ["petits-pas"])
        self.assertEqual(apps.find_apps("Petit"), [])
        self.assertEqual(
            [app.id for app in apps.drafting_apps()],
            ["petits-pas", "kleine-stapjes", "little-steps"],
        )
        route = apps.route("petits-pas", "fr")
        self.assertIsNotNone(route)
        self.assertIsNone(apps.route("petits-pas", "nl"))
        with self.assertRaisesRegex(ValueError, "Unknown app"):
            apps.app("missing")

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

    def test_apps_own_all_their_text_and_shared_code_has_none(self) -> None:
        def names(folder: Path) -> set[str]:
            found: set[str] = set()
            for path in (folder / "res").glob("values*/*.xml"):
                root = ElementTree.parse(path).getroot()
                found |= {e.get("name", "") for e in root if e.tag in ("string", "plurals")}
            return found

        # Shared and build-type folders apply to every app, so they must not hold text.
        for shared in ("main", "debug", "release", "coverage"):
            self.assertEqual(names(APP_SOURCES / shared), set(), shared)
        expected = names(registry().app("petits-pas").folder)
        self.assertIn("app_name", expected)
        built = [app for app in registry().apps if app.folder.is_dir()]
        self.assertIn("petits-pas", [app.id for app in built])
        self.assertIn("kleine-stapjes", [app.id for app in built])
        self.assertIn("little-steps", [app.id for app in built])
        for app in built:
            with self.subTest(app=app.id):
                self.assertEqual(names(app.folder), expected)
                self.assertTrue((app.assets / "games/catalogue.json").is_file())
                preview = APP_SOURCES / f"{app.flavor}Debug"
                self.assertEqual(names(preview), {"app_name"}, "preview needs its own name")

    def test_flavor_and_folder_follow_the_app_id(self) -> None:
        app = registry().app("kleine-stapjes")
        self.assertEqual(app.flavor, "kleineStapjes")
        self.assertEqual(app.folder, APP_SOURCES / "kleineStapjes")
        self.assertEqual(app.preview_application_id, app.application_id + ".preview")

    def test_gradle_names_match_the_build(self) -> None:
        # The shipped release: these must stay exactly what CI and release.py always used.
        app = registry().app("petits-pas")
        self.assertEqual(app.gradle_variant("release"), "PetitsPasRelease")
        self.assertEqual(
            app.apk(Path("build"), "release"),
            Path("build/outputs/apk/petitsPas/release/app-petitsPas-release.apk"),
        )
        self.assertEqual(registry().app("little-steps").gradle_variant("debug"), "LittleStepsDebug")
        # build.gradle derives the same flavor names with its own one-line rule.
        gradle = (REPO / "app/build.gradle").read_text(encoding="utf-8")
        rule = "id.replaceAll(/-([a-z])/) { all, letter -> letter.toUpperCase() }"
        self.assertIn(rule, gradle)
        for each in registry().apps:
            with self.subTest(app=each.id):
                groovy = re.sub(r"-([a-z])", lambda m: m.group(1).upper(), each.id)
                self.assertEqual(each.flavor, groovy)

    def test_release_accepts_exactly_the_symbols_the_app_draws(self) -> None:
        import game_format

        java = APP_SOURCES / "main/java/be/hershalpandya/appforkids/Symbols.java"
        drawn = re.findall(r'case "([a-z]+)" ->', java.read_text(encoding="utf-8"))
        self.assertEqual(sorted(drawn), sorted(game_format.WORKSHEET_SYMBOLS))

    def test_duplicate_json_fields_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.json"
            path.write_text('{"apps": [], "apps": [], "routes": []}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate registry field"):
                load_registry(path)
