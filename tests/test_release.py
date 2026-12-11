"""Exercise approval and release through the parent-facing command."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[1]
COMMAND = REPO / "scripts/release.py"
FIXTURE = REPO / "tests/fixtures/les-jetons-a-reunir.json"
MATCHING_FIXTURE = FIXTURE.with_name("les-mots-de-meme-sens-corrige.json")


class ReleaseTest(unittest.TestCase):
    def test_petit_pas_vocabulary_digests_are_unchanged(self) -> None:
        digests = json.loads((REPO / "app/src/petitsPas/vocabulary-digests.json").read_text())
        expected = {
            "1": "c4e6e36b10b81ae08d309ef1383aed936f243cbc28a461a484225d275d741e4d",
            "2": "a1af09ae933e33b3eeb2e6ae2a2132f0cecb0b0d3c46f57d7cc949da6b0cbbca",
            "3": "358437882dc125b790d54a2402f479f3ba75895c36e211da19408a4e0f214fed",
            "4": "e9e43d13bf39e183e638876fd90564352621ea76b822551bb76d138fbbc854ee",
        }
        self.assertEqual({key: digests.get(key) for key in expected}, expected)

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.workspace = Path(directory.name)
        self.store = self.workspace / "approved"
        self.draft = self.workspace / "draft.json"
        self.game = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.output = self.workspace / "family.apk"
        self.command = COMMAND

    def release(
        self, action: str, *arguments: str | Path, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, self.command, action, "--store", self.store, *arguments],
            capture_output=True,
            text=True,
            cwd=REPO,
            env=env,
        )

    def approve(self) -> subprocess.CompletedProcess[str]:
        self.draft.write_text(json.dumps(self.game), encoding="utf-8")
        return subprocess.run(
            [
                sys.executable,
                REPO / "tests/seed_legacy_receipt.py",
                "--store",
                self.store,
                self.draft,
            ],
            capture_output=True,
            text=True,
            cwd=REPO,
        )

    def build(
        self, *games: str, env: dict[str, str] | None = None
    ) -> subprocess.CompletedProcess[str]:
        selectors = [argument for game in games for argument in ("--game", game)]
        return self.release(
            "build", "--version-code", "2", "--output", self.output, *selectors, env=env
        )

    def test_v2_multiple_subjects_are_validated_at_authoring_boundary(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[
                {"subject": "mathematics", "topics": ["counting"]},
                {"subject": "french", "topics": ["synonyms"]},
            ],
        )
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        self.assertIn("Mathématiques", accepted.stdout)
        self.assertIn("Mots de même sens", accepted.stdout)

    def test_v2_rejects_invalid_classification_with_actionable_errors(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[
                {"subject": "mathematics", "topics": ["counting"]},
            ],
        )
        cases = [
            ([], "at least one subject"),
            ([{"subject": "mathematics", "topics": []}], "at least 1 entries"),
            ([{"subject": "mathematics", "topics": ["counting", "counting"]}], "duplicate topic"),
            ([{"subject": "french", "topics": ["counting"]}], "unknown or mismatched topic"),
            ([{"subject": "unknown", "topics": ["counting"]}], "unknown subject"),
            ([{"subject": "french", "topics": ["synonyms"]}] * 2, "duplicate subject"),
        ]
        for value, message in cases:
            with self.subTest(value=value):
                self.game["classification"] = value
                result = self.approve()
                self.assertNotEqual(0, result.returncode)
                self.assertIn(message, result.stderr)

    def test_fractions_requires_mathematics_and_vocabulary_v2(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["fractions"]}],
        )
        self.assertIn("unknown or mismatched topic", self.approve().stderr)
        self.game["vocabularyVersion"] = 2
        self.game["classification"][0]["subject"] = "french"
        self.assertIn("unknown or mismatched topic", self.approve().stderr)
        self.game["classification"][0]["subject"] = "mathematics"
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        self.assertIn("Mathématiques → Fractions", accepted.stdout)

    def test_worksheet_presentation_survives_approval(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
            presentation={"completionMessage": {"symbol": "finish"}},
        )
        presentation = {
            "prompt": {"symbol": "mathematics", "clip": f"game-{self.game['id']}-prompt-1"},
            "choice-1": {"clip": f"game-{self.game['id']}-choice-1-1"},
            # The language symbol's name before it became `language`, still accepted.
            "retryFeedback": {"symbol": "french"},
        }
        self.game["questions"][0]["presentation"] = presentation
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        receipt = self.store / f"{self.game['id']}@{self.game['revision']}.json"
        self.assertEqual(self.game, json.loads(receipt.read_text())["game"])

    def test_answers_in_the_same_place_every_time_are_refused(self) -> None:
        question = self.game["questions"][0]
        self.game["questions"] = [
            {**question, "choices": [answer, "x", "y"], "answer": answer}
            for answer in ("1", "2", "3")
        ]
        result = self.approve()
        self.assertNotEqual(0, result.returncode)
        self.assertIn("every answer is choice 1", result.stderr)

    def test_conjugation_topic_is_in_vocabulary_v4(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=4,
            classification=[{"subject": "french", "topics": ["conjugation"]}],
        )
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        self.game["vocabularyVersion"] = 7
        refused = self.approve()
        self.assertNotEqual(0, refused.returncode)
        self.assertIn("expected one of 1, 2, 3, 4, 5, 6", refused.stderr)

    def test_multiplication_topic_is_in_vocabulary_v6(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=6,
            classification=[{"subject": "mathematics", "topics": ["multiplication"]}],
        )
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_figurative_meaning_topic_is_in_vocabulary_v5(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=5,
            classification=[{"subject": "french", "topics": ["figurative-meaning"]}],
        )
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_pictures_and_shuffled_order_need_approved_art(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=3,
            classification=[{"subject": "science", "topics": ["solar-system"]}],
            questionOrder="shuffled",
            picture={"art": "planets/systeme-solaire", "description": "Le système solaire"},
        )
        question = self.game["questions"][0]
        question["picture"] = {"art": "planets/mars", "description": "Une planète rouge"}
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        for change, message in (
            ({"questionOrder": "random"}, "questionOrder"),
            ({"picture": {"art": "planets/pluton", "description": "Pluton"}}, "not an approved"),
            ({"picture": {"art": "mars", "description": "Mars"}}, "picture.art"),
        ):
            with self.subTest(change=change):
                self.game["revision"] += 1
                result = self.approve_with(change)
                self.assertNotEqual(0, result.returncode)
                self.assertIn(message, result.stderr)

    def test_variations_need_schema_2_and_a_new_prompt(self) -> None:
        question = self.game["questions"][0]
        form = {**question, "prompt": "Une autre façon de poser la question"}
        question["variations"] = [form, {**form, "prompt": "Encore une autre"}]
        refused = self.approve()
        self.assertNotEqual(0, refused.returncode)
        self.assertIn("variations", refused.stderr)

        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
        )
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

        for change, message in (
            ([], "one or two"),
            ([form, form, form], "one or two"),
            (
                [{key: value for key, value in question.items() if key != "variations"}],
                "something different",
            ),
            ([{**form, "variations": [form]}], "variations"),
            ([{**form, "answer": "absent"}], "answer"),
        ):
            with self.subTest(change=change):
                self.game["revision"] += 1
                question["variations"] = change
                result = self.approve()
                self.assertNotEqual(0, result.returncode)
                self.assertIn(message, result.stderr)

    def test_variations_may_repeat_a_prompt_when_the_task_changes(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
        )
        question = self.game["questions"][0]
        question["variations"] = [{**question, "visualRows": ["★ ★"], "answer": "2"}]
        question["variations"][0]["choices"] = ["2", "3"]
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_variations_compare_the_visible_task_before_grading(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
        )
        base = self.game["questions"][0]
        base.update(prompt="Combien de café ?", visualRows=["★ ★"], choices=["1", "2"], answer="2")
        cake = {"shape": "round", "parts": 4, "highlighted": 2, "description": "Deux parts"}
        base.update(picture={"art": "planets/mars", "description": "Mars"}, cakeDiagrams=[cake])
        form = dict(base)
        cases: list[dict[str, object]] = [
            {"answer": "1"},
            {"choices": ["2", "1"]},
            {"prompt": "  Combien de cafe\u0301 ?  "},
            {"visualRows": ["★★"]},
            {"picture": {"art": "planets/mars", "description": "Planète rouge"}},
            {"cakeDiagrams": [{**cake, "description": "La moitié"}]},
            {"choices": [" 1 ", "2"]},
        ]
        for change in cases:
            with self.subTest(change=change):
                candidate = {**form, **change}
                base["variations"] = [candidate]
                result = self.approve()
                self.assertNotEqual(0, result.returncode)
                self.assertIn("something different", result.stderr)
        distinct_cases: tuple[dict[str, object], ...] = (
            {"visualRows": ["★★★"]},
            {"picture": {"art": "planets/systeme-solaire", "description": "Système solaire"}},
            {"cakeDiagrams": [{**cake, "highlighted": 1}]},
            {"choices": ["2", "3"]},
        )
        for change in distinct_cases:
            with self.subTest(change=change):
                base["variations"] = [{**form, **change}]
                self.game["revision"] += 1
                result = self.approve()
                self.assertEqual(0, result.returncode, result.stderr)

    def test_matching_variation_identity_normalizes_labels_and_order(self) -> None:
        pairs = [
            {"left": left, "right": right, "correctFeedback": "Oui.", "retryFeedback": "Réessaie."}
            for left, right in (("café", "chaud"), ("petit", "minuscule"))
        ]
        self.game.pop("questions")
        self.game.update(
            type="matching",
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "french", "topics": ["synonyms"]}],
            pairs=pairs,
            pairVariations=[[pairs[1], {**pairs[0], "left": " cafe\u0301 ", "right": " chaud "}]],
        )
        result = self.approve()
        self.assertNotEqual(0, result.returncode)
        self.assertIn("different pairs", result.stderr)

    def test_no_answer_position_may_be_available_in_every_question(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
        )
        base = self.game["questions"][0]

        def form(prompt: str, position: int) -> dict[str, object]:
            choices = ["x", "y"]
            choices.insert(position, "right")
            return {**base, "prompt": prompt, "choices": choices, "answer": "right"}

        def questions(alternates: tuple[int, int, int]) -> list[dict[str, object]]:
            return [
                {**form(f"Q{n}", n - 1), "variations": [form(f"Q{n} bis", alternates[n - 1])]}
                for n in (1, 2, 3)
            ]

        self.game["questions"] = questions((2, 2, 2))
        refused = self.approve()
        self.assertNotEqual(0, refused.returncode)
        self.assertIn("every question in a round", refused.stderr)
        self.game["questions"] = questions((1, 2, 0))
        self.game["revision"] += 1
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_matching_games_take_pair_variations_of_the_same_size(self) -> None:
        matching = {
            **self.game,
            "type": "matching",
            "schemaVersion": 2,
            "vocabularyVersion": 1,
            "classification": [{"subject": "french", "topics": ["synonyms"]}],
        }
        matching.pop("questions")
        pairs = [
            {"left": a, "right": b, "correctFeedback": "Oui.", "retryFeedback": "Réessaie."}
            for a, b in (("grand", "immense"), ("petit", "minuscule"))
        ]
        other = [{**p, "left": p["left"] + "e", "right": p["right"] + "s"} for p in pairs]
        self.game.clear()
        self.game.update(matching, pairs=pairs, pairVariations=[other])
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)
        for change, message in (
            ([], "one or two"),
            ([[*other, {**pairs[0], "left": "x", "right": "y"}]], "as many pairs"),
            ([[other[0], {**other[1], "left": other[0]["left"]}]], "distinct labels"),
            ([list(reversed(pairs))], "different pairs"),
        ):
            with self.subTest(change=change):
                self.game["revision"] += 1
                self.game["pairVariations"] = change
                result = self.approve()
                self.assertNotEqual(0, result.returncode)
                self.assertIn(message, result.stderr)

    def approve_with(self, change: Mapping[str, object]) -> subprocess.CompletedProcess[str]:
        original = {key: self.game.get(key) for key in change}
        self.game.update(change)
        try:
            return self.approve()
        finally:
            self.game.update(original)

    def test_cake_diagrams_validate_equal_part_counts_and_selection(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=2,
            classification=[{"subject": "mathematics", "topics": ["fractions"]}],
        )
        diagram = {
            "shape": "square",
            "parts": 8,
            "highlighted": 3,
            "description": "Gâteau carré en 8 parts, dont 3 roses.",
        }
        question = self.game["questions"][0]
        question.update(visualRows=[], cakeDiagrams=[diagram])
        for field, invalid in (
            ("shape", "oval"),
            ("parts", 6),
            ("highlighted", 9),
            ("highlighted", True),
            ("description", " "),
        ):
            with self.subTest(field=field, invalid=invalid):
                question["cakeDiagrams"] = [{**diagram, field: invalid}]
                result = self.approve()
                self.assertNotEqual(0, result.returncode)
                self.assertIn(f"cakeDiagrams[1].{field}", result.stderr)
        question["cakeDiagrams"] = [diagram]
        accepted = self.approve()
        self.assertEqual(0, accepted.returncode, accepted.stderr)

    def test_worksheet_presentation_checks_roles_symbols_and_game_clip_keys(self) -> None:
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[{"subject": "mathematics", "topics": ["counting"]}],
        )
        for role, decoration in (
            ("choice-99", {"symbol": "game"}),
            ("prompt", {"symbol": "unknown"}),
            ("retryFeedback", {"clip": "game-another-worksheet-retry-1"}),
            ("correctFeedback", {}),
        ):
            with self.subTest(role=role, decoration=decoration):
                self.game["questions"][0]["presentation"] = {role: decoration}
                rejected = self.approve()
                self.assertNotEqual(0, rejected.returncode)
                self.assertIn(role, rejected.stderr)

    def test_legacy_and_new_approvals_package_without_changing_snapshots(self) -> None:
        self.assertEqual(0, self.approve().returncode)
        legacy = self.store / "les-jetons-a-reunir@2.json"
        original = legacy.read_bytes()
        self.game = json.loads(MATCHING_FIXTURE.read_text(encoding="utf-8"))
        bundled = REPO / "app/src/petitsPas/assets/games/les-mots-de-meme-sens.json"
        self.game["revision"] = json.loads(bundled.read_text(encoding="utf-8"))["revision"] + 1
        selector = f"les-mots-de-meme-sens@{self.game['revision']}"
        self.game.update(
            schemaVersion=2,
            vocabularyVersion=1,
            classification=[
                {"subject": "french", "topics": ["synonyms"]},
            ],
        )
        self.assertEqual(0, self.approve().returncode)
        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps(
                {
                    "store": str(self.store),
                    "games": ["les-jetons-a-reunir@2", selector],
                }
            ),
            encoding="utf-8",
        )
        assets = self.workspace / "assets"
        result = subprocess.run(
            [sys.executable, COMMAND, "package-catalogue", assets, "--selection", selection],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertEqual(original, legacy.read_bytes())
        self.assertEqual(
            self.game, json.loads((assets / "games/les-mots-de-meme-sens.json").read_text())
        )
        self.assertTrue((assets / "classification-v1.json").exists())
        self.assertTrue((assets / "classification-v2.json").exists())

    def test_v1_classification_is_limited_to_reviewed_starter_revision(self) -> None:
        self.draft.write_text(json.dumps(self.game), encoding="utf-8")
        unknown = subprocess.run(
            [sys.executable, COMMAND, "validate", self.draft], capture_output=True, text=True
        )
        self.assertEqual(0, unknown.returncode, unknown.stderr)
        self.assertIn("À classer", unknown.stdout)
        starter = REPO / "app/src/petitsPas/assets/games/compter-les-etoiles.json"
        known = subprocess.run(
            [sys.executable, COMMAND, "validate", starter], capture_output=True, text=True
        )
        self.assertEqual(0, known.returncode, known.stderr)
        self.assertIn("Mathématiques → Compter", known.stdout)

    def test_a_changed_draft_needs_a_new_approval(self) -> None:
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        self.assertIn("les-jetons-a-reunir@2", approved.stdout)
        self.game["title"] = "Une autre activité"
        conflict = self.approve()
        self.assertNotEqual(0, conflict.returncode)
        self.assertIn("increase the revision", conflict.stderr)
        self.game["revision"] = 3
        self.draft.write_text(json.dumps(self.game), encoding="utf-8")
        self.output.write_bytes(b"previous signed release")
        unapproved = self.build("les-jetons-a-reunir@3")
        self.assertNotEqual(0, unapproved.returncode)
        self.assertIn("les-jetons-a-reunir@3 is not approved", unapproved.stderr)
        self.assertEqual(b"previous signed release", self.output.read_bytes())

    def test_p3_matching_draft_is_approved_and_packaged_with_p1(self) -> None:
        self.game = json.loads(MATCHING_FIXTURE.read_text(encoding="utf-8"))
        bundled = REPO / "app/src/petitsPas/assets/games/les-mots-de-meme-sens.json"
        self.game["revision"] = json.loads(bundled.read_text(encoding="utf-8"))["revision"] + 1
        selector = f"les-mots-de-meme-sens@{self.game['revision']}"
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        self.assertIn(f"Approved {selector}", approved.stdout)

        selection = self.workspace / "selection.json"
        selection.write_text(
            json.dumps({"store": str(self.store), "games": [selector]}),
            encoding="utf-8",
        )
        assets = self.workspace / "assets"
        packaged = subprocess.run(
            [sys.executable, COMMAND, "package-catalogue", assets, "--selection", selection],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertEqual(0, packaged.returncode, packaged.stderr)
        games = assets / "games"
        catalogue = json.loads((games / "catalogue.json").read_text(encoding="utf-8"))
        self.assertIn("compter-les-etoiles.json", catalogue["games"])
        self.assertIn("les-mots-de-meme-sens.json", catalogue["games"])
        self.assertEqual(
            self.game,
            json.loads((games / "les-mots-de-meme-sens.json").read_text(encoding="utf-8")),
        )

    def test_validation_rejects_indistinguishable_matching_tiles(self) -> None:
        self.game = json.loads(MATCHING_FIXTURE.read_text(encoding="utf-8"))
        self.game["pairs"][2]["right"] = " heureux "
        self.draft.write_text(json.dumps(self.game), encoding="utf-8")
        checked = subprocess.run(
            [sys.executable, COMMAND, "validate", self.draft],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertNotEqual(0, checked.returncode)
        self.assertIn("pair 3.right: use distinct labels", checked.stderr)

    def test_duplicate_selections_fail_before_packaging(self) -> None:
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        invalid = self.build("les-jetons-a-reunir@2", "les-jetons-a-reunir@3")
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn("Duplicate game ID 'les-jetons-a-reunir'", invalid.stderr)
        self.assertFalse(self.output.exists())

    def test_saved_selection_keeps_the_promoted_bundled_revision(self) -> None:
        bundled = REPO / "app/src/petitsPas/assets/games/les-mots-de-meme-sens.json"
        promoted = json.loads(bundled.read_text(encoding="utf-8"))
        for revision in (promoted["revision"] - 1, promoted["revision"]):
            with self.subTest(revision=revision):
                former = {**promoted, "revision": revision, "title": "Ancienne activité"}
                selector = f"{former['id']}@{revision}"
                self.store.mkdir(exist_ok=True)
                encoded = json.dumps(former, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
                receipt = {"game": former, "sha256": hashlib.sha256(encoded.encode()).hexdigest()}
                (self.store / f"{selector}.json").write_text(json.dumps(receipt), encoding="utf-8")
                selection = self.workspace / "selection.json"
                selection.write_text(
                    json.dumps({"store": str(self.store), "games": [selector]}), encoding="utf-8"
                )
                assets = self.workspace / "assets"
                packaged = subprocess.run(
                    [
                        sys.executable,
                        COMMAND,
                        "package-catalogue",
                        assets,
                        "--selection",
                        selection,
                    ],
                    capture_output=True,
                    text=True,
                    cwd=REPO,
                )
                self.assertEqual(0, packaged.returncode, packaged.stderr)
                packaged_game = assets / "games" / bundled.name
                self.assertEqual(promoted, json.loads(packaged_game.read_text(encoding="utf-8")))

    def test_every_fwb_grade_validates_and_other_grades_are_rejected(self) -> None:
        for grade in ("P1", "P2", "P3", "P4", "P5", "P6"):
            with self.subTest(grade=grade):
                self.game["year"] = grade
                self.draft.write_text(json.dumps(self.game), encoding="utf-8")
                checked = subprocess.run(
                    [sys.executable, COMMAND, "validate", self.draft],
                    capture_output=True,
                    text=True,
                    cwd=REPO,
                )
                self.assertEqual(0, checked.returncode, checked.stderr)
        for grade in ("P0", "P7", "Class 1", "Leerjaar 1", "p1", ""):
            with self.subTest(grade=grade):
                self.game["year"] = grade
                self.assertIn("unsupported year", self.approve().stderr)

    def test_invalid_drafts_report_what_to_fix(self) -> None:
        for field, value, diagnostic in (
            ("year", "P7", "unsupported year"),
            ("type", "drag", "unsupported game type"),
            ("title", None, "missing field 'title'"),
        ):
            with self.subTest(field=field):
                original = self.game.pop(field)
                if value is not None:
                    self.game[field] = value
                invalid = self.approve()
                self.game[field] = original
                self.assertNotEqual(0, invalid.returncode)
                self.assertIn(diagnostic, invalid.stderr)
        self.game["questions"][0]["answer"] = "9"
        invalid = self.approve()
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn("question 1.answer: must match one of the choices", invalid.stderr)
        self.assertFalse(self.store.exists())

    def test_canonically_equivalent_choices_cannot_be_approved(self) -> None:
        self.game["questions"][0].update(choices=["é", "e\u0301", "a"], answer="é")
        invalid = self.approve()
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn("question 1.choices: use distinct choices", invalid.stderr)
        self.assertFalse(self.store.exists())

    def isolated_starter(self) -> Path:
        self.command = self.workspace / "scripts/release.py"
        self.command.parent.mkdir()
        shutil.copyfile(COMMAND, self.command)
        modules = (
            "app_registry",
            "app_strings",
            "game_format",
            "jsonio",
            "languages",
            "release_snapshot",
            "typography",
        )
        for module in modules:
            shutil.copyfile(REPO / f"scripts/{module}.py", self.command.parent / f"{module}.py")
        # app_strings asks the app's language pack how it counts plurals.
        shutil.copytree(
            REPO / "scripts/language_packs",
            self.command.parent / "language_packs",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        (self.workspace / "config").mkdir()
        shutil.copyfile(REPO / "config/apps.json", self.workspace / "config/apps.json")
        games = self.workspace / "app/src/petitsPas/assets/games"
        shutil.copytree(REPO / "app/src/petitsPas/assets/games", games)
        for vocabulary in (REPO / "app/src/petitsPas/assets").glob("classification-v*.json"):
            shutil.copyfile(vocabulary, games.parent / vocabulary.name)
        shutil.copyfile(
            REPO / "app/src/petitsPas/vocabulary-digests.json",
            self.workspace / "app/src/petitsPas/vocabulary-digests.json",
        )
        shutil.copyfile(
            REPO / "app/src/petitsPas/starter-approvals.json",
            self.workspace / "app/src/petitsPas/starter-approvals.json",
        )
        strings = REPO / "app/src/petitsPas/res/values/strings.xml"
        target = self.workspace / strings.relative_to(REPO)
        target.parent.mkdir(parents=True)
        shutil.copyfile(strings, target)
        return games / "compter-les-etoiles.json"

    def test_receipt_errors_identify_unsupported_fields(self) -> None:
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        snapshot = self.store / "les-jetons-a-reunir@2.json"
        receipt = json.loads(snapshot.read_text(encoding="utf-8"))
        receipt["extra"] = "invalid"
        snapshot.write_text(json.dumps(receipt), encoding="utf-8")

        invalid = self.build("les-jetons-a-reunir@2")
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn(f"{snapshot}: unsupported field 'extra'", invalid.stderr)
        self.assertNotIn("visualRows", invalid.stderr)

    def test_packaging_rejects_an_invalid_store_even_without_selected_games(self) -> None:
        selection = self.workspace / "selection.json"
        selection.write_text(json.dumps({"store": [], "games": []}), encoding="utf-8")
        invalid = subprocess.run(
            [
                sys.executable,
                COMMAND,
                "package-catalogue",
                self.workspace / "assets",
                "--selection",
                selection,
            ],
            capture_output=True,
            text=True,
            cwd=REPO,
        )
        self.assertNotEqual(0, invalid.returncode)
        self.assertIn(f"{selection}: store: expected nonempty text", invalid.stderr)

    def test_editing_vocabulary_v1_stops_packaging(self) -> None:
        self.isolated_starter()
        vocabulary = self.workspace / "app/src/petitsPas/assets/classification-v1.json"
        data = json.loads(vocabulary.read_text(encoding="utf-8"))
        data["subjects"]["french"]["label"] = "Modifié"
        vocabulary.write_text(json.dumps(data), encoding="utf-8")
        result = self.build()
        self.assertNotEqual(0, result.returncode)
        self.assertIn("retain version 1", result.stderr)

    def test_editing_the_bundled_starter_requires_approval(self) -> None:
        starter = self.isolated_starter()
        changed = json.loads(starter.read_text(encoding="utf-8"))
        changed["title"] = "Une modification non approuvée"
        starter.write_text(json.dumps(changed), encoding="utf-8")
        failed = self.build()
        self.assertNotEqual(0, failed.returncode)
        self.assertIn("restore the approved starter", failed.stderr)

    def test_packaging_catches_a_missing_starter_asset(self) -> None:
        starter = self.isolated_starter()
        starter.unlink()
        failed = self.build()
        self.assertNotEqual(0, failed.returncode)
        self.assertIn("missing game asset", failed.stderr)
        self.assertIn(starter.name, failed.stderr)

    def test_missing_approved_snapshot_is_reported_as_a_missing_asset(self) -> None:
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        unavailable = self.build("les-jetons-a-reunir@1")
        self.assertNotEqual(0, unavailable.returncode)
        self.assertIn("missing approval asset", unavailable.stderr)
        self.assertIn("les-jetons-a-reunir@1.json", unavailable.stderr)

    def test_signing_failure_leaves_previous_apk_in_place(self) -> None:
        approved = self.approve()
        self.assertEqual(0, approved.returncode, approved.stderr)
        self.output.write_bytes(b"previous signed release")
        environment = {
            key: value for key, value in os.environ.items() if key != "APPFORKIDS_KEYSTORE"
        }
        failed = self.build("les-jetons-a-reunir@2", env=environment)
        self.assertNotEqual(0, failed.returncode)
        self.assertIn("APPFORKIDS_KEYSTORE", failed.stderr)
        self.assertEqual(b"previous signed release", self.output.read_bytes())


class ReleaseCatalogueTest(unittest.TestCase):
    def test_apk_verification_rejects_an_edited_prompt_at_the_same_revision(self) -> None:
        fixtures = FIXTURE.parent
        games = {
            "compter-les-etoiles.json": json.loads(
                (fixtures / "compter-les-etoiles-corrige.json").read_text(encoding="utf-8")
            ),
            FIXTURE.name: json.loads(FIXTURE.read_text(encoding="utf-8")),
            "les-mots-de-meme-sens.json": json.loads(
                (REPO / "app/src/petitsPas/assets/games/les-mots-de-meme-sens.json").read_text(
                    encoding="utf-8"
                )
            ),
        }
        games[FIXTURE.name]["questions"][1]["prompt"] = "Combien de jetons maintenant ?"
        with tempfile.TemporaryDirectory() as directory:
            apk = Path(directory) / "candidate.apk"
            with ZipFile(apk, "w") as archive:
                for vocabulary in (REPO / "app/src/petitsPas/assets").glob(
                    "classification-v*.json"
                ):
                    archive.writestr(f"assets/{vocabulary.name}", vocabulary.read_bytes())
                archive.writestr("assets/games/catalogue.json", json.dumps({"games": list(games)}))
                for name, game in games.items():
                    archive.writestr(f"assets/games/{name}", json.dumps(game))
                # AGP packages the AndroidX startup profile in every release APK.
                archive.writestr("assets/dexopt/baseline.prof", b"")
                archive.writestr("assets/dexopt/baseline.profm", b"")
                # The build stages the approved read-aloud clips into every release APK.
                audio = REPO / "app/src/petitsPas/assets/audio"
                for clip in audio.iterdir():
                    archive.writestr(f"assets/audio/{clip.name}", clip.read_bytes())
                # ...and the approved pictures, without their manifest.
                art = REPO / "app/src/main/assets/art"
                for picture in json.loads((art / "manifest.json").read_text(encoding="utf-8")):
                    archive.writestr(f"assets/art/{picture}", (art / picture).read_bytes())
            checked = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import sys\n"
                    "from release_smoke_test import verify_catalogue\n"
                    "verify_catalogue(sys.argv[1])",
                    apk,
                ],
                cwd=REPO / "scripts",
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(0, checked.returncode)
        self.assertIn(f"{FIXTURE.name} differs from its approved fixture", checked.stderr)


if __name__ == "__main__":
    unittest.main()
