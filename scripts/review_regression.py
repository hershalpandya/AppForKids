#!/usr/bin/env python3
"""Installed release APK regressions; run on an isolated, rootable emulator.

This test replaces the app's private preferences with disposable fixtures. It must
never be run on a device containing family data. The app remains offline.
"""

import html
import json
import tempfile

from smoke_test import (
    ACTIVITY,
    PACKAGE,
    SWITCH_CHILD,
    adb,
    airplane_mode_is_on,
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
        absent=(
            "Impossible de lire les profils. Ferme et rouvre l’application. Les données n’ont pas été remplacées.",
        ),
    )
    tap("I")
    choose_filter("Année\u00a0: Toutes", "P1")
    choose_filter("Matière\u00a0: Toutes", "Mathématiques")
    choose_filter("Sujet\u00a0: Tous", "Compter")
    tap(SWITCH_CHILD, scroll_up_first=True)
    try:
        adb("shell", "wm", "user-rotation", "lock", "1")
        visible("Qui va jouer\u202f?", rotation=1)
        tap("ı")
        tap("Filtres")
        visible("Année\u00a0: P1")
        visible("Matière\u00a0: Mathématiques")
        visible("Sujet\u00a0: Compter")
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
    tap("Réparer les données endommagées")
    parent()
    visible(
        "Les données endommagées seront réparées. Les résultats et progressions lisibles seront conservés."
    )
    tap("Annuler")
    visible("Réparer les données endommagées")
    tap("Réparer les données endommagées")
    parent()
    tap("Réparer")
    visible("★ Jeu terminé", absent=("Réparer les données endommagées",))
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap("Espace parents")
    parent()
    tap("Supprimer Bob")
    tap("Supprimer")
    tap("Retour")
    visible("Alice", absent=("Bob",))
    tap("Alice")
    visible("★ Jeu terminé")

    seed([{"id": "a", "name": "Alice"}], "{broken")
    tap("Réparer les données endommagées")
    parent()
    visible("Les données illisibles seront perdues. Les données lisibles seront conservées.")
    tap("Réparer")
    tap("Espace parents")
    parent()
    tap("Réinitialiser les résultats et la progression d’Alice")
    tap("Réinitialiser")
    tap("Retour")
    tap("Alice")
    tap("Les étoiles à compter")
    tap("Jouer")
    for answer in ("4", "6", "8"):
        tap(answer)
        tap("Terminer" if answer == "8" else "Suivant")
    visible("Partie terminée\u202f!")
    airplane_mode_is_on()
    print("Installed APK recovery and session regressions passed.")


if __name__ == "__main__":
    main()
