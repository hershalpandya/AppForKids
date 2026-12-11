#!/usr/bin/env python3
"""Verify the signed update in place on a tablet with the starter installed."""

import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile

from android_screen import (
    adb,
    airplane_mode_is_on,
    display_size,
    emulator_viewport,
    read_hierarchy,
    status_bar_frames,
)
from jsonio import encoded, read_json, unique_fields
from smoke_test import (
    ART_PROFILE_ASSETS,
    LOOK_ART_ASSETS,
    PACKAGE,
    READ_ALOUD_ASSETS,
    UI,
    choose_filter,
    enter_text,
    pass_parent_check,
    restart_app,
    tap,
    visible,
    visible_matches,
)

REPO = Path(__file__).resolve().parents[1]
FIXTURES = REPO / "tests/fixtures"


def verify_catalogue(apk: Path) -> None:
    approved = {
        "compter-les-etoiles.json": FIXTURES / "compter-les-etoiles-corrige.json",
        "les-jetons-a-reunir.json": FIXTURES / "les-jetons-a-reunir.json",
        "les-mots-de-meme-sens.json": FIXTURES / "les-mots-de-meme-sens-corrige.json",
    }
    catalogue = "assets/games/catalogue.json"
    with ZipFile(apk) as archive:
        entries = json.loads(archive.read(catalogue), object_pairs_hook=unique_fields)["games"]
        if not isinstance(entries, list) or sorted(entries) != sorted(approved):
            raise AssertionError(
                f"Expected one entry per approved game {sorted(approved)}, got {entries}"
            )

        assets = sorted(entry for entry in archive.namelist() if entry.startswith("assets/"))
        expected_assets = sorted(
            [
                "assets/classification-v1.json",
                "assets/classification-v2.json",
                "assets/classification-v3.json",
                "assets/classification-v4.json",
                "assets/classification-v5.json",
                "assets/classification-v6.json",
                catalogue,
                *(f"assets/games/{entry}" for entry in approved),
                *ART_PROFILE_ASSETS,
                *READ_ALOUD_ASSETS,
                *LOOK_ART_ASSETS,
            ]
        )
        if assets != expected_assets:
            raise AssertionError(f"Expected APK assets {expected_assets}, got {assets}")

        for name, fixture in approved.items():
            game = json.loads(archive.read(f"assets/games/{name}"), object_pairs_hook=unique_fields)
            if encoded(game) != encoded(read_json(fixture)):
                raise AssertionError(f"{name} differs from its approved fixture {fixture.name}")


def installed_version() -> tuple[int, str]:
    package = adb("shell", "dumpsys", "package", PACKAGE).stdout
    version = re.search(r"versionCode=(\d+)", package)
    installed = re.search(r"firstInstallTime=(.+)", package)
    if not version or not installed:
        raise AssertionError("The family app is missing from the tablet")
    return int(version[1]), installed[1].strip()


def complete_starter_game() -> None:
    """Create progress through the signed starter's UI before updating it."""
    restart_app()
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text("Alice")
    tap(UI.text("add"))
    tap("Alice")
    tap("Les étoiles à compter")
    tap(UI.text("play"))
    for answer in ("4", "6", "8"):
        tap(answer)
        tap(UI.text("finish") if answer == "8" else UI.text("next"))
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"))
    visible(UI.text("best_score", 6, 6))


def verify_installed_update(apk: Path) -> None:
    airplane_mode_is_on()
    baseline_version, first_install = installed_version()
    if baseline_version != 1:
        raise AssertionError(f"Expected the installed starter v1, got v{baseline_version}")
    complete_starter_game()
    installed = adb("install", "-r", apk)
    if "Success" not in installed.stdout:
        raise AssertionError(installed.stdout + installed.stderr)
    if installed_version() != (2, first_install):
        raise AssertionError("Expected an in-place update to version 2")
    restart_app()

    tap("Alice")
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    if len(visible_matches("Les étoiles à compter (corrigé)")) != 1:
        raise AssertionError("The corrected stars game must appear once in the P1 catalogue")
    visible(UI.text("previous_version_done"))
    tap("Les étoiles à compter (corrigé)")
    visible("Exemple corrigé : ★ ★ = 2")
    tap(UI.text("play"))
    tap("4")
    visible("Bravo, il y a 4 étoiles !")
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("previous_version_done"))
    tap("Les étoiles à compter (corrigé)")
    visible(UI.text("question_progress", 1, 3))
    visible("Bravo, il y a 4 étoiles !")
    tap(UI.text("next"))
    visible(UI.text("question_progress", 2, 3))
    tap("6")
    tap(UI.text("next"))
    tap("8")
    tap(UI.text("finish"))
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"), absent=(UI.text("previous_version_done"),))
    visible(UI.text("best_score", 6, 6))

    tap("Les jetons à réunir")
    tap(UI.text("play"))
    visible("Combien de jetons en tout ?")
    tap("5")
    visible("Bravo, 3 et 2 font 5 jetons !")
    tap(UI.text("back_to_catalogue"))
    visible("Les étoiles à compter (corrigé)")
    # Use a shorter viewport so the compact catalogue can scroll the filter under the bar.
    with emulator_viewport(50):
        for _ in range(5):
            target = visible(UI.text("filters"))
            left, top, right, bottom = map(int, re.findall(r"\d+", target.attrib["bounds"]))
            x, y = (left + right) // 2, (top + bottom) // 2
            hierarchy = read_hierarchy()
            if hierarchy is None or not (bars := status_bar_frames(hierarchy.attrib["rotation"])):
                raise AssertionError("Could not determine the Android status-bar bounds")
            sl, st, sr, sb = bars[0]
            if sl <= x < sr and st <= y < sb:
                break
            _, height = display_size()
            start = 3 * height // 4
            # A swipe near the inset still has to travel past Android's touch slop.
            distance = max(48, y - sb + 32)
            end = max(height // 4, start - distance)
            adb("shell", "input", "swipe", str(x), str(start), str(x), str(end), "500")
        else:
            raise AssertionError(
                f"Could not position the filter button under the status bar: {target.attrib['bounds']}"
            )
        tap(UI.text("filters"))
    tap(UI.text("year_filter", "P1"))
    tap("P3")
    if len(visible_matches("Les mots de même sens")) != 1:
        raise AssertionError("The corrected synonyms game must appear once in the P3 catalogue")
    tap("Les mots de même sens")
    tap(UI.text("play"))
    tap("commencer")
    tap("beau")
    visible("Les acteurs entrent en scène. Quel mot peut remplacer « commencer » ?")
    tap("débuter")
    visible("Oui ! Le spectacle va commencer, il va débuter.")
    tap("content")
    tap("heureux")
    visible("Oui ! Sami est content : il est heureux.")
    airplane_mode_is_on()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: release_smoke_test.py SIGNED_UPDATE_APK")
    verify_catalogue(Path(sys.argv[1]))
    verify_installed_update(Path(sys.argv[1]))
    print("Signed P1 and P3 updates passed the offline in-place install check.")
