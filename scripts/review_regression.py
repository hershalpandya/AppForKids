#!/usr/bin/env python3
"""Installed release APK regressions; run on an isolated, rootable emulator.

This test replaces the app's private preferences with disposable fixtures. It must
never be run on a device containing family data. The app remains offline.
"""

import html
import json
import tempfile

from android_screen import (
    adb,
    airplane_mode_is_on,
)
from smoke_test import (
    ACTIVITY,
    PACKAGE,
    SWITCH_CHILD,
    UI,
    choose_filter,
    pass_parent_check,
    stop_app,
    tap,
    visible,
)

# Activity.getPreferences names the file after getLocalClassName(), which keeps the
# Java package when the application ID differs from it (as in the coverage build).
_ACTIVITY_NAME = "be.hershalpandya.appforkids.MainActivity".removeprefix(f"{PACKAGE}.")
PREFS = f"/data/user/0/{PACKAGE}/shared_prefs/{_ACTIVITY_NAME}.xml"


def seed(profiles: list[dict[str, str]], results: str) -> None:
    stop_app()
    xml = '<map><string name="children">' + html.escape(json.dumps(profiles), quote=False)
    xml += (
        '</string><string name="results">' + html.escape(results, quote=False) + "</string></map>"
    )
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8") as fixture:
        fixture.write(xml)
        fixture.flush()
        adb("push", fixture.name, "/data/local/tmp/appforkids-regression.xml")
    owner = adb("shell", "stat", "-c", "%u:%g", f"/data/user/0/{PACKAGE}").stdout.strip()
    directory = f"/data/user/0/{PACKAGE}/shared_prefs"
    adb("shell", "mkdir", "-p", directory)
    adb("shell", "chown", owner, directory)
    adb("shell", "chmod", "771", directory)
    adb("shell", "cp", "/data/local/tmp/appforkids-regression.xml", PREFS)
    adb("shell", "chown", owner, PREFS)
    adb("shell", "chmod", "660", PREFS)
    adb("shell", "restorecon", "-R", directory)
    adb("shell", "am", "start", "-W", "-n", ACTIVITY)


def parent() -> None:
    pass_parent_check()


def main() -> None:
    airplane_mode_is_on()
    if adb("shell", "id", "-u").stdout.strip() != "0":
        raise SystemExit("Run adb root on an isolated emulator before this test")
    original = adb("shell", "wm", "user-rotation").stdout.split()
    adb("shell", "wm", "user-rotation", "lock", "0")
    profiles = [{"id": "a", "name": "I"}, {"id": "b", "name": "ı"}]
    seed(profiles, "{}")
    visible("I")
    visible(
        "ı",
        absent=(UI.text("profiles_unreadable"),),
    )
    tap("I")
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    choose_filter(UI.text("subject_filter", UI.text("all_subjects_short")), "Mathématiques")
    choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Compter")
    tap(SWITCH_CHILD, scroll_up_first=True)
    try:
        adb("shell", "wm", "user-rotation", "lock", "1")
        visible(UI.text("who_plays"), rotation=1)
        tap("ı")
        tap(UI.text("filters"))
        visible(UI.text("year_filter", "P1"))
        visible(UI.text("subject_filter", "Mathématiques"))
        visible(UI.text("topic_filter", "Compter"))
    finally:
        adb("shell", "wm", "user-rotation", *original)

    profiles = [{"id": "a", "name": "Alice"}, {"id": "b", "name": "Bob"}]
    results = json.dumps(
        {
            "a": {
                "compter-les-etoiles": {"revision": 1, "count": 3},
                "les-mots-de-meme-sens": {"revision": 1, "count": 0},
            },
            "b": "damaged",
        }
    )
    seed(profiles, results)
    tap("Alice")
    tap(UI.text("repair_damaged_data"))
    parent()
    visible(UI.text("repair_keeps_readable"))
    tap(UI.text("cancel"))
    visible(UI.text("repair_damaged_data"))
    tap(UI.text("repair_damaged_data"))
    parent()
    tap(UI.text("repair"))
    visible(UI.text("game_done"), absent=(UI.text("repair_damaged_data"),))
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap(UI.text("parents_area"))
    parent()
    tap(UI.text("delete_child", "Bob"))
    tap(UI.text("delete"))
    tap(UI.text("back"))
    visible("Alice", absent=("Bob",))
    tap("Alice")
    visible(UI.text("game_done"))

    seed([{"id": "a", "name": "Alice"}], "{broken")
    tap(UI.text("repair_damaged_data"))
    parent()
    visible(UI.text("repair_loses_unreadable"))
    tap(UI.text("repair"))
    tap(UI.text("parents_area"))
    parent()
    tap(UI.text("reset_child", UI.text("of_name_elided", "Alice")))
    tap(UI.text("reset"))
    tap(UI.text("back"))
    tap("Alice")
    tap("Les étoiles à compter")
    tap(UI.text("play"))
    for answer in ("4", "6", "8"):
        tap(answer)
        tap(UI.text("finish") if answer == "8" else UI.text("next"))
    visible(UI.text("game_over"))
    airplane_mode_is_on()
    print("Installed APK recovery and session regressions passed.")


if __name__ == "__main__":
    main()
