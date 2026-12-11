#!/usr/bin/env python3
"""Play the reviewed worksheet fixtures through the installed preview APK."""

import json
import re
import subprocess
import sys
import tempfile
from functools import partial
from pathlib import Path
from zipfile import ZipFile

from android_screen import (
    adb,
    airplane_mode_is_on,
    emulator_viewport,
    read_hierarchy,
)
from app_registry import default_app_id, registry
from app_strings import AppStrings
from preview_review import prepare
from smoke_test import (
    ART_PROFILE_ASSETS,
    LOOK_ART_ASSETS,
    READ_ALOUD_ASSETS,
    UI,
    choose_filter,
    tap,
    visible,
    visible_matches,
)
from smoke_test import PACKAGE as RELEASE_PACKAGE

PACKAGE = registry().app(default_app_id()).preview_application_id
# The preview is a debug build: its name comes from the debug strings.
PREVIEW = AppStrings.load(registry().app(default_app_id()), "debug")
FIXTURES = Path(__file__).resolve().parents[1] / "tests/fixtures"
P1_FIXTURE = FIXTURES / "les-jetons-a-reunir-preview.json"
P3_FIXTURE = FIXTURES / "les-mots-classifies-preview.json"


def open_fixture(fixture: Path) -> None:
    # The synthetic fixture reviews are recorded here; real worksheet reviews stay private.
    notes = {
        "answers": "Synthetic counting totals 5 and 7, or the three documented synonym pairs.",
        "gradeFit": "P1 counting to 10 or P3 synonym matching, as described in the preview guides.",
        "regionalWording": "French wording uses the Belgian terms in the fixture.",
        "language": "Synthetic fixture text checked for French typography and reading level.",
    }
    with tempfile.TemporaryDirectory() as directory:
        evidence = Path(directory) / "review.json"
        prepare(fixture, evidence)
        review = json.loads(evidence.read_text(encoding="utf-8"))
        for lens, entry in review["reviews"].items():
            entry.update(reviewer="Synthetic fixture review", notes=notes[lens])
        evidence.write_text(json.dumps(review, ensure_ascii=False), encoding="utf-8")
        subprocess.run(
            ["bash", "scripts/preview-worksheet.sh", "--review", str(evidence), str(fixture)],
            check=True,
        )


def play_p1_worksheet() -> None:
    airplane_mode_is_on()
    open_fixture(P1_FIXTURE)
    see = partial(visible, package=PACKAGE)
    touch = partial(tap, package=PACKAGE)
    see(PREVIEW.text("app_name"))
    see(UI.text("preview_draft"))
    see("Les étoiles à compter")
    see("Mathématiques → Compter")
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1", PACKAGE)
    see("Les jetons à réunir")
    see(UI.text("unclassified"))
    choose_filter(
        UI.text("subject_filter", UI.text("all_subjects_short")), "Mathématiques", PACKAGE
    )
    see("Les étoiles à compter", absent=("Les jetons à réunir",))
    touch(UI.text("filters"), scroll_up_first=True)
    touch(UI.text("clear_filters"))
    choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Compter", PACKAGE)
    see("Les étoiles à compter", absent=("Les jetons à réunir", UI.text("unclassified")))
    choose_filter(UI.text("topic_filter", "Compter"), UI.text("all_topics"), PACKAGE)
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1", PACKAGE)
    see(UI.text("unclassified"))
    # The compact catalogue needs a shorter viewport to move the title under the taskbar.
    with emulator_viewport(80):
        for _ in range(5):
            see("Les jetons à réunir")
            hierarchy = read_hierarchy()
            if hierarchy is None:
                raise AssertionError("Could not read the worksheet controls and taskbar")
            nodes = list(hierarchy.iter("node"))
            game = next(node for node in nodes if node.get("text") == "Les jetons à réunir")
            bar = next(
                node
                for node in nodes
                if node.get("resource-id") == "android:id/navigationBarBackground"
            )
            left, top, right, bottom = map(int, re.findall(r"\d+", game.attrib["bounds"]))
            nav_left, nav_top, nav_right, nav_bottom = map(
                int, re.findall(r"\d+", bar.attrib["bounds"])
            )
            x, y = (left + right) // 2, (top + bottom) // 2
            if nav_left <= x < nav_right and nav_top <= y < nav_bottom:
                break
            start = nav_top // 3
            end = min(start + nav_top - y + 20, nav_top * 3 // 4)
            adb("shell", "input", "swipe", str(x), str(start), str(x), str(end), "500")
        # A small catalogue may not scroll far enough to place this button under the taskbar.
        # In that case tap() still checks that the visible control is reachable.
        touch("Les jetons à réunir")
    see("Exemple\u00a0: ● ● et ● font 3 jetons.")
    touch(UI.text("play"))
    see("Combien de jetons en tout\u202f?")
    see("● ● ●")
    see("● ●")
    touch("4")
    see("Compte chaque jeton des deux lignes.")
    touch("5")
    see("Bravo, 3 et 2 font 5 jetons\u202f!")
    touch(UI.text("next"))
    see("● ● ● ●")
    see("● ● ●")
    touch("8")
    see("Commence à 4 et compte encore 3 jetons.")
    touch("7")
    see("Bravo, 4 et 3 font 7 jetons\u202f!")
    touch(UI.text("finish"))
    see(UI.text("game_over"))
    see(UI.text("completion_questions"))
    touch(UI.text("back_to_catalogue"))
    see("Les jetons à réunir")
    airplane_mode_is_on()


def play_p3_worksheet() -> None:
    airplane_mode_is_on()
    open_fixture(P3_FIXTURE)
    see = partial(visible, package=PACKAGE)
    touch = partial(tap, package=PACKAGE)
    see(PREVIEW.text("app_name"))
    see(UI.text("preview_draft"))
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P3", PACKAGE)
    choose_filter(
        UI.text("topic_filter", UI.text("all_topics_short")), "Mots de même sens", PACKAGE
    )
    if len(visible_matches("Les mots de même sens", PACKAGE)) != 1:
        raise AssertionError("The matching draft must replace the bundled game in the preview")
    see("Mathématiques → Compter\u202f; Français → Mots de même sens")
    choose_filter(UI.text("topic_filter", "Mots de même sens"), "Compter", PACKAGE)
    if len(visible_matches("Les mots de même sens", PACKAGE)) != 1:
        raise AssertionError("The draft must appear once under its counting topic")
    choose_filter(UI.text("topic_filter", "Compter"), "Mots de même sens", PACKAGE)
    see("Les mots de même sens", absent=("Les étoiles à compter",))
    touch("Les mots de même sens")
    touch(UI.text("play"))
    touch("content")
    # A chosen word shows « ● » before it as well as its colour.
    source_x = int(see("● content").attrib["bounds"].split(",", 1)[0][1:])
    answer_x = int(see("heureux").attrib["bounds"].split(",", 1)[0][1:])
    if source_x >= answer_x:
        raise AssertionError("The source words must be in the physical left column")
    touch("heureux")
    touch("commencer")
    touch("beau")
    hint = "Les acteurs entrent en scène. Quel mot peut remplacer «\u00a0commencer\u00a0»\u202f?"
    see(hint)

    original_rotation = adb("shell", "wm", "user-rotation").stdout.split()
    try:
        adb("shell", "wm", "user-rotation", "lock", "0")
        see(hint, rotation=0)
        adb("shell", "wm", "user-rotation", "lock", "1")
        see(hint, rotation=1)
        see(UI.text("pair_progress", 1, 3))
        if see("● commencer").get("selected") != "true":
            raise AssertionError("Recreating the matching round must restore the selected tile")
        see(UI.text("chosen_word", "commencer"))
    finally:
        adb("shell", "wm", "user-rotation", *original_rotation)

    touch("débuter")
    touch("joli")
    touch("beau")
    touch(UI.text("finish"))
    see("Bravo, tu as retrouvé toutes les paires de synonymes\u202f!")
    airplane_mode_is_on()


def verify_release_isolation(apk: str) -> None:
    # Inspect the exact signed artifact installed by the release smoke test.
    with ZipFile(apk) as archive:
        entries = archive.namelist()
        catalogue = "assets/games/catalogue.json"
        bundled_games = json.loads(archive.read(catalogue))["games"]
        expected_assets = {
            "assets/classification-v1.json",
            "assets/classification-v2.json",
            "assets/classification-v3.json",
            "assets/classification-v4.json",
            "assets/classification-v5.json",
            "assets/classification-v6.json",
            catalogue,
            *(f"assets/games/{game}" for game in bundled_games),
            *ART_PROFILE_ASSETS,
            *READ_ALOUD_ASSETS,
            *LOOK_ART_ASSETS,
        }
        actual_assets = {entry for entry in entries if entry.startswith("assets/")}
        if actual_assets != expected_assets or {P1_FIXTURE.name, P3_FIXTURE.name}.intersection(
            bundled_games
        ):
            raise AssertionError(f"Unexpected release assets: {sorted(actual_assets)}")
        for entry in entries:
            if (
                entry.startswith("classes")
                and entry.endswith(".dex")
                and b"worksheet-draft.json" in archive.read(entry)
            ):
                raise AssertionError("Release APK can still load the preview draft")

    result = adb("shell", "run-as", RELEASE_PACKAGE, "id", check=False)
    if result.returncode == 0 or "package not debuggable" not in result.stdout + result.stderr:
        raise AssertionError(
            "Expected the installed release APK to refuse draft injection: "
            + result.stdout
            + result.stderr
        )


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: worksheet_smoke_test.py SIGNED_RELEASE_APK")
    play_p1_worksheet()
    play_p3_worksheet()
    print("P1 and P3 worksheet previews passed the offline APK smoke test.")
    verify_release_isolation(sys.argv[1])
    print("Signed release APK excludes the worksheet preview.")
