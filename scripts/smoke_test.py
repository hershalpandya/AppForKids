#!/usr/bin/env python3
"""Exercise the installed starter APK through Android's visible controls."""

import json
import os
import re
import subprocess
import sys
import time
import traceback
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import app_coverage
from app_registry import default_app_id, registry
from app_strings import AppStrings

# The app under test; its controls are found by the app's own strings and its starters by its
# flavor's smoke-test.json, or by its own walk in DETAILED_WALKS below.
APP = registry().app(default_app_id())
UI = AppStrings.load(APP)
# The coverage build type installs as be.hershalpandya.appforkids.coverage.
PACKAGE = os.environ.get("APPFORKIDS_PACKAGE", APP.application_id)
ACTIVITY = f"{PACKAGE}/be.hershalpandya.appforkids.MainActivity"
# Startup profile that AGP packages from the AndroidX libraries' baseline profiles (ADR 0002).
# The only release assets allowed besides the approved catalogue.
ART_PROFILE_ASSETS = ("assets/dexopt/baseline.prof", "assets/dexopt/baseline.profm")
# The approved read-aloud clips and their manifest (#70), as the build stages them.
_AUDIO_MANIFEST = APP.assets / "audio/manifest.json"
READ_ALOUD_ASSETS = (
    "assets/audio/manifest.json",
    *(f"assets/audio/{key}.mp3" for key in json.loads(_AUDIO_MANIFEST.read_text())["clips"]),
)
# The approved pictures of the looks and game cards (ADR 0005), as the build stages them: the
# manifest itself stays out of the APK.
_ART_MANIFEST = Path(__file__).resolve().parents[1] / "app/src/main/assets/art/manifest.json"
LOOK_ART_ASSETS = tuple(f"assets/art/{path}" for path in json.loads(_ART_MANIFEST.read_text()))
HIERARCHY = "/sdcard/appforkids-window.xml"
# The header control; search upward first because earlier steps often scroll down.
SWITCH_CHILD = UI.text("change_child")
_hierarchy: ET.Element | None = None
_status_bar_rotation: str | None = None
_status_bar_frames: list[tuple[int, int, int, int]] = []


def adb(
    *arguments: str | Path, check: bool = True, preserve_hierarchy: bool = False
) -> subprocess.CompletedProcess[str]:
    global _hierarchy
    if not preserve_hierarchy:
        _hierarchy = None
    return subprocess.run(
        ["adb", *arguments], capture_output=True, text=True, check=check, timeout=30
    )


def stop_app(package: str = PACKAGE) -> None:
    app_coverage.save(package)
    adb("shell", "am", "force-stop", package)


def restart_app() -> None:
    stop_app()
    launched = adb("shell", "am", "start", "-W", "-n", ACTIVITY)
    if "Status: ok" not in launched.stdout:
        raise AssertionError(launched.stdout + launched.stderr)


def read_hierarchy(*, fresh: bool = False) -> ET.Element | None:
    """Reuse a screen until input changes it or a lookup needs a fresh sample."""
    global _hierarchy
    if fresh or _hierarchy is None:
        # Delete the old file because uiautomator can exit zero without writing one.
        result = adb(
            "shell",
            f"rm -f {HIERARCHY} && uiautomator dump {HIERARCHY} >/dev/null && cat {HIERARCHY}",
            check=False,
            preserve_hierarchy=True,
        )
        _hierarchy = (
            ET.fromstring(result.stdout)
            if result.returncode == 0 and result.stdout.lstrip().startswith("<?xml")
            else None
        )
    return _hierarchy


def status_bar_frames(rotation: str) -> list[tuple[int, int, int, int]]:
    global _status_bar_rotation, _status_bar_frames
    if _status_bar_rotation != rotation:
        window = adb("shell", "dumpsys", "window", preserve_hierarchy=True).stdout
        _status_bar_frames = [
            (int(left), int(top), int(right), int(bottom))
            for left, top, right, bottom in re.findall(
                r"type=statusBars frame=\[(\d+),(\d+)\]\[(\d+),(\d+)\] visible=true", window
            )
        ]
        _status_bar_rotation = rotation
    return _status_bar_frames


def spaced(text: str | None) -> str:
    """French no-break spaces as plain ones: older Android reports them as typed, newer as spaces."""
    return (text or "").replace("\u00a0", " ").replace("\u202f", " ")


def visible_matches(
    text: str,
    package: str = PACKAGE,
    *,
    absent: tuple[str, ...] = (),
    rotation: int | None = None,
    scroll_up_first: bool = False,
    for_tap: bool = False,
) -> list[ET.Element]:
    deadline = time.monotonic() + 20
    last_labels = []
    attempts = 0
    reuse = _hierarchy is not None
    while time.monotonic() < deadline:
        hierarchy = read_hierarchy(fresh=not reuse)
        nodes = (
            [node for node in hierarchy.iter("node") if node.get("package") == package]
            if hierarchy is not None
            else []
        )
        if hierarchy is not None:
            matches = [
                node
                for node in nodes
                if spaced(node.get("text")) == spaced(text) and node.get("enabled") == "true"
            ]
            if not matches:
                matches = [
                    node
                    for node in nodes
                    if spaced(node.get("text")).casefold() == spaced(text).casefold()
                    and node.get("enabled") == "true"
                ]
                if len({node.get("text") for node in matches}) > 1:
                    raise AssertionError(f"Ambiguous capitalization for {text!r}")
            if matches and (rotation is None or hierarchy.get("rotation") == str(rotation)):
                parents = {child: parent for parent in hierarchy.iter() for child in parent}
                targets = []
                for match in matches:
                    target = match
                    while target.get("clickable") != "true" and target in parents:
                        parent = parents[target]
                        if parent.get("class") == "android.widget.ListView":
                            # Dialog list rows are selectable even when Android 35
                            # does not expose the click action in accessibility.
                            match.set("test-selectable", "true")
                            target = match
                            break
                        target = parent
                    targets.append(target if target.get("clickable") == "true" else match)
                if for_tap:
                    left, top, right, bottom = map(
                        int, re.findall(r"\d+", targets[0].attrib["bounds"])
                    )
                    x, y = (left + right) // 2, (top + bottom) // 2
                    navigation = [
                        node
                        for node in hierarchy.iter("node")
                        if node.get("resource-id") == "android:id/navigationBarBackground"
                    ]
                    bottom_obscured = any(
                        nl <= x < nr and nt <= y < nb
                        for nl, nt, nr, nb in (
                            map(int, re.findall(r"\d+", bar.attrib["bounds"])) for bar in navigation
                        )
                    )
                    top_obscured = any(
                        sl <= x < sr and st <= y < sb
                        for sl, st, sr, sb in status_bar_frames(hierarchy.attrib["rotation"])
                    )
                    if top_obscured or bottom_obscured:
                        ancestor = targets[0]
                        while ancestor.get("scrollable") != "true" and ancestor in parents:
                            ancestor = parents[ancestor]
                        if ancestor.get("scrollable") != "true":
                            raise AssertionError(
                                f"Touch control {text!r} is obscured by a system bar"
                            )
                        left, top, right, bottom = map(
                            int, re.findall(r"\d+", ancestor.attrib["bounds"])
                        )
                        height = bottom - top
                        start, end = (
                            (top + height // 4, top + 3 * height // 4)
                            if top_obscured
                            else (top + 3 * height // 4, top + height // 4)
                        )
                        adb(
                            "shell",
                            "input",
                            "swipe",
                            str((left + right) // 2),
                            str(start),
                            str((left + right) // 2),
                            str(end),
                            "300",
                        )
                        reuse = False
                        continue
                labels = {node.get("text", "") for node in nodes}
                if unexpected := labels.intersection(absent):
                    raise AssertionError(f"Unexpected visible labels: {sorted(unexpected)!r}")
                return targets
            last_labels = [node.get("text") for node in nodes if node.get("text")]
        if reuse:
            # A cached miss may be a late UI update. Refresh before attempting to scroll.
            reuse = False
            continue
        # Only scroll an actual scroll container. Swiping outside an open dialog
        # dismisses it, hiding the very control we are waiting for.
        scrollable = next((node for node in nodes if node.get("scrollable") == "true"), None)
        if scrollable is not None:
            left, top, right, bottom = map(int, re.findall(r"\d+", scrollable.attrib["bounds"]))
            height = bottom - top
            scroll_down = (attempts % 8 < 4) != scroll_up_first
            start, end = (
                (top + 3 * height // 4, top + height // 4)
                if scroll_down
                else (top + height // 4, top + 3 * height // 4)
            )
            adb(
                "shell",
                "input",
                "swipe",
                str((left + right) // 2),
                str(start),
                str((left + right) // 2),
                str(end),
                "300",
            )
        attempts += 1
        time.sleep(0.2)
    raise AssertionError(f"Expected visible text {text!r}. Last app labels: {last_labels!r}")


def visible(
    text: str,
    package: str = PACKAGE,
    *,
    absent: tuple[str, ...] = (),
    rotation: int | None = None,
    scroll_up_first: bool = False,
    for_tap: bool = False,
) -> ET.Element:
    return visible_matches(
        text,
        package,
        absent=absent,
        rotation=rotation,
        scroll_up_first=scroll_up_first,
        for_tap=for_tap,
    )[0]


def described(description: str, package: str = PACKAGE) -> None:
    """Wait for a view whose accessible description is `description`, like the points card."""
    deadline = time.monotonic() + 20
    seen: set[str] = set()
    while time.monotonic() < deadline:
        hierarchy = read_hierarchy(fresh=True)
        if hierarchy is not None:
            seen = {
                node.get("content-desc", "")
                for node in hierarchy.iter("node")
                if node.get("package") == package
            }
            if spaced(description) in {spaced(text) for text in seen}:
                return
        time.sleep(0.2)
    raise AssertionError(f"Expected description {description!r}. Last descriptions: {seen!r}")


def tap(text: str, package: str = PACKAGE, *, scroll_up_first: bool = False) -> None:
    node = visible(text, package, scroll_up_first=scroll_up_first, for_tap=True)
    if node.get("clickable") != "true" and node.get("test-selectable") != "true":
        raise AssertionError(f"Expected a touch control for {text!r}")
    left, top, right, bottom = map(int, re.findall(r"\d+", node.attrib["bounds"]))
    adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))


def display_size() -> tuple[int, int]:
    displays = adb("shell", "dumpsys", "window", "displays", preserve_hierarchy=True)
    size = re.search(r"cur=(\d+)x(\d+)", displays.stdout)
    if not size:
        raise AssertionError("Could not determine the current display size")
    return int(size[1]), int(size[2])


@contextmanager
def emulator_viewport(percent: int) -> Iterator[None]:
    """Temporarily shrink the disposable emulator's screen for the inset probes."""
    if adb("shell", "getprop", "ro.kernel.qemu").stdout.strip() != "1":
        raise AssertionError("Run viewport probes on a disposable emulator")
    global _status_bar_rotation
    sizes = re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size").stdout)
    width, height = map(int, sizes[-1])
    original = f"{width}x{height}" if len(sizes) > 1 else "reset"
    adb("shell", "wm", "size", f"{width * percent // 100}x{height * percent // 100}")
    _status_bar_rotation = None
    try:
        yield
    finally:
        adb("shell", "wm", "size", original)
        _status_bar_rotation = None


def choose_filter(label: str, choice: str, package: str = PACKAGE) -> None:
    tap(UI.text("filters"), package, scroll_up_first=True)
    tap(label, package)
    tap(choice, package)


def find_text_field(package: str, *, fresh: bool = False) -> ET.Element | None:
    """Read the open dialog's single enabled text field, if available."""
    hierarchy = read_hierarchy(fresh=fresh)
    if hierarchy is None:
        return None
    editors = [
        node
        for node in hierarchy.iter("node")
        if node.get("package") == package
        and node.get("class") == "android.widget.EditText"
        and node.get("enabled") == "true"
    ]
    if len(editors) > 1:
        raise AssertionError("Expected a single visible text field")
    return editors[0] if editors else None


def text_field() -> ET.Element:
    deadline = time.monotonic() + 20
    editor = find_text_field(PACKAGE)
    while editor is None and time.monotonic() < deadline:
        editor = find_text_field(PACKAGE, fresh=True)
        if editor is None:
            time.sleep(0.2)
    if editor is not None:
        return editor
    raise AssertionError("Expected a visible text field")


def dialog_opens_ready_to_type() -> None:
    """The dialog's field is focused with the keyboard up, without tapping it."""
    deadline = time.monotonic() + 10
    focused = keyboard = False
    fresh = False
    while time.monotonic() < deadline:
        editor = find_text_field(PACKAGE, fresh=fresh)
        focused = editor is not None and editor.get("focused") == "true"
        keyboard = (
            "mInputShown=true"
            in adb("shell", "dumpsys", "input_method", preserve_hierarchy=True).stdout
        )
        if focused and keyboard:
            return
        fresh = True
        time.sleep(0.3)
    raise AssertionError(
        f"Expected a focused field and a visible keyboard (focused={focused}, keyboard={keyboard})"
    )


def dialog_in_top_half() -> None:
    """Keep the field clear of a docked or low floating keyboard."""
    _, height = display_size()
    bottom = int(re.findall(r"\d+", text_field().attrib["bounds"])[3])
    if bottom > height // 2:
        raise AssertionError(f"Text field ends at {bottom}px, below half of {height}px")


def answer_is_cleared() -> None:
    """A wrong parent-check answer must not have to be deleted before retrying."""
    visible(UI.text("try_again"))
    if text_field().get("text"):
        raise AssertionError("A wrong answer must leave the parent-check field empty")


# The parent check's question, with its two numbers and operator captured.
PARENT_QUESTION = UI.pattern("parent_question", r"(\d+)", r"([+×])", r"(\d+)")


def parent_question(package: str = PACKAGE) -> int:
    """Wait for the parent check and return the answer to the question it asks."""
    deadline = time.monotonic() + 20
    fresh = False
    while time.monotonic() < deadline:
        hierarchy = read_hierarchy(fresh=fresh)
        if hierarchy is not None:
            for node in hierarchy.iter("node"):
                asked = PARENT_QUESTION.fullmatch(node.get("text") or "")
                if node.get("package") == package and asked:
                    left, operator, right = int(asked[1]), asked[2], int(asked[3])
                    answer = left * right if operator == "×" else left + right
                    if answer < 10:
                        raise AssertionError(f"Parent check answer {answer} has one digit")
                    return answer
        fresh = True
        time.sleep(0.2)
    raise AssertionError("Expected the parent check question")


def pass_parent_check(package: str = PACKAGE) -> None:
    enter_text(str(parent_question(package)), package)
    tap(UI.text("check"), package)


def enter_text(value: str, package: str = PACKAGE) -> None:
    """Focus the visible editor and verify input before submitting its dialog."""
    deadline = time.monotonic() + 20
    tapped = fresh = False
    while time.monotonic() < deadline:
        editor = find_text_field(package, fresh=fresh)
        if editor is not None:
            if editor.get("focused") == "true" and tapped:
                adb("shell", "input", "text", value)
                visible(value, package)
                return
            left, top, right, bottom = map(int, re.findall(r"\d+", editor.attrib["bounds"]))
            adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))
            tapped = True
        fresh = True
        time.sleep(0.2)
    raise AssertionError("Text field did not become focused")


def airplane_mode_is_on() -> None:
    result = adb("shell", "settings", "get", "global", "airplane_mode_on").stdout.strip()
    if result != "1":
        raise AssertionError(f"Expected airplane mode to be on, got {result!r}")
    wifi = adb("shell", "cmd", "wifi", "status").stdout
    if "Wifi is disabled" not in wifi:
        raise AssertionError(f"Expected Wi-Fi to be disabled, got {wifi!r}")


# The Petits Pas walk plays these two bundled starters: a counting game and a matching game.
PETITS_PAS_STARTERS = ("compter-les-etoiles", "les-mots-de-meme-sens")


def answer_every_question(game: dict[str, Any]) -> None:
    """Answer each question of the forms on screen right first time, then finish."""
    count = len(game["questions"])
    for number in range(1, count + 1):
        visible(UI.text("question_progress", number, count))
        question = shown_question(game)
        tap(question["answer"])
        visible(question["correctFeedback"])
        tap(UI.text("next" if number < count else "finish"))
    visible(UI.text("game_over"))


def show_only(game: dict[str, Any]) -> None:
    """Narrow cleared filters to the game's year, subject and first topic.

    The bundled catalogue lists more games than fit on screen, further down than the walk's
    scrolling reaches, while the starter fixture CI packages lists only the two starters."""
    [classification, *_] = game["classification"]
    subject = classification["subject"]
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), game["year"])
    choose_filter(
        UI.text("subject_filter", UI.text("all_subjects_short")), classification_label(subject)
    )
    choose_filter(
        UI.text("topic_filter", UI.text("all_topics_short")),
        classification_label(subject, classification["topics"][0]),
    )


def play_starter() -> None:
    stars, synonyms = (bundled_game(game_id) for game_id in PETITS_PAS_STARTERS)
    airplane_mode_is_on()
    restart_app()
    visible(APP.name)
    visible(UI.text("who_plays"))
    tap(UI.text("add_child"))
    answer = parent_question()
    dialog_opens_ready_to_type()
    dialog_in_top_half()
    enter_text(str(answer + 1))
    tap(UI.text("check"))
    answer_is_cleared()
    enter_text(str(answer))
    visible(str(answer), absent=(UI.text("try_again"),))
    tap(UI.text("check"))
    visible(UI.text("child_name_hint"))
    dialog_opens_ready_to_type()
    dialog_in_top_half()
    enter_text("Alice")
    tap(UI.text("add"))
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text("Alice")
    tap(UI.text("add"))
    visible(UI.text("child_name_duplicate"))
    adb("shell", "input", "keyevent", "KEYCODE_MOVE_END")
    for _ in range(5):
        adb("shell", "input", "keyevent", "KEYCODE_DEL")
    enter_text("Bob")
    visible("Bob", absent=(UI.text("child_name_duplicate"),))
    tap(UI.text("add"))
    tap("Alice")
    visible(UI.text("games"))
    visible(stars["title"])
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    choose_filter(UI.text("subject_filter", UI.text("all_subjects_short")), "Mathématiques")
    choose_filter(UI.text("topic_filter", UI.text("all_topics_short")), "Compter")
    visible(
        stars["objective"],
        absent=(synonyms["title"], UI.text("game_done")),
    )
    tap(stars["title"])
    visible(stars["workedExample"])
    tap(UI.text("play"))
    play_choices(stars)
    tap(UI.text("replay"))
    visible(UI.text("question_progress", 1, 3))
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"))
    visible(UI.text("best_score", 5, 6))
    visible(stars["objective"])
    tap(UI.text("filters"), scroll_up_first=True)
    visible(UI.text("year_filter", "P1"))
    visible(UI.text("subject_filter", "Mathématiques"))
    visible(UI.text("topic_filter", "Compter"))
    tap(UI.text("year_filter", "P1"))
    tap("P3")
    visible(UI.text("no_games_for_filter"))
    tap(UI.text("clear_filters"))
    show_only(synonyms)
    visible(synonyms["title"], absent=(stars["title"],))
    tap(synonyms["title"])
    visible(synonyms["workedExample"])
    tap(UI.text("play"))
    play_pairs(synonyms)
    tap(UI.text("replay"))
    visible(UI.text("pair_progress", 0, 3))
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"))
    visible(UI.text("best_score", 5, 6))
    tap(UI.text("filters"), scroll_up_first=True)
    tap(UI.text("clear_filters"))
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    tap(stars["title"])
    visible(UI.text("question_progress", 1, 3))
    first = shown_question(stars)
    tap(first["answer"])
    visible(first["correctFeedback"], absent=(SWITCH_CHILD,))
    tap(UI.text("back_to_catalogue"))
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap("Bob")
    visible(stars["title"], absent=(UI.text("game_done"),))
    tap(stars["title"])
    tap(UI.text("play"))
    visible(UI.text("question_progress", 1, 3), absent=(first["correctFeedback"],))
    answer_every_question(stars)
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"))
    visible(UI.text("best_score", 6, 6))
    visible(UI.text("playing_for", "Bob"), scroll_up_first=True)
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap("Alice")
    tap(UI.text("filters"))
    tap(UI.text("clear_filters"))
    show_only(synonyms)
    tap(synonyms["title"])
    visible(UI.text("pair_progress", 0, 3))
    restart_app()
    visible(UI.text("who_plays"))
    visible("Alice")
    visible("Bob")
    tap("Alice")
    choose_filter(UI.text("year_filter", UI.text("all_years_short")), "P1")
    visible(UI.text("game_done"), absent=("Réinitialiser les résultats",))
    visible(UI.text("best_score", 5, 6))
    tap(SWITCH_CHILD, scroll_up_first=True)
    visible("Alice", absent=(UI.text("delete_child", "Alice"), UI.text("delete_child", "Bob")))
    tap(UI.text("parents_area"))
    pass_parent_check()
    tap(UI.text("reset_child", UI.text("of_name_elided", "Alice")))
    tap(UI.text("cancel"))
    tap(UI.text("back"))
    tap("Alice")
    visible(UI.text("game_done"))
    visible(UI.text("best_score", 5, 6))
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap(UI.text("parents_area"))
    pass_parent_check()
    tap(UI.text("reset_child", UI.text("of_name_elided", "Alice")))
    tap(UI.text("reset"))
    tap(UI.text("back"))
    tap("Alice")
    visible(stars["title"], absent=(UI.text("game_done"),))
    tap(stars["title"])
    tap(UI.text("play"))
    answer_every_question(stars)
    tap(UI.text("back_to_catalogue"))
    tap(SWITCH_CHILD, scroll_up_first=True)
    tap(UI.text("parents_area"))
    answer = parent_question()
    enter_text(str(answer + 1))
    tap(UI.text("check"))
    answer_is_cleared()
    enter_text(str(answer))
    tap(UI.text("check"))
    visible(UI.text("parents_area"))
    tap(UI.text("delete_child", "Bob"))
    visible("Supprimer Bob\u202f?")
    tap(UI.text("cancel"))
    visible(UI.text("delete_child", "Bob"))
    tap(UI.text("delete_child", "Bob"))
    tap(UI.text("delete"))
    visible(UI.text("delete_child", "Alice"), absent=(UI.text("delete_child", "Bob"),))
    tap(UI.text("back"))
    visible("Alice", absent=("Bob",))
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text("Bob")
    tap(UI.text("add"))
    tap("Bob")
    visible(stars["title"], absent=(UI.text("game_done"),))
    tap(UI.text("filters"))
    tap(UI.text("clear_filters"))
    show_only(synonyms)
    tap(synonyms["title"])
    tap(UI.text("play"))
    visible(UI.text("pair_progress", 0, 3))
    airplane_mode_is_on()


def add_child(name: str) -> None:
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text(name)
    tap(UI.text("add"))


def bundled_game(game_id: str) -> dict[str, Any]:
    game: dict[str, Any] = json.loads((APP.assets / f"games/{game_id}.json").read_text())
    return game


def classification_label(subject: str, topic: str | None = None) -> str:
    vocabulary = json.loads((APP.assets / "classification-v1.json").read_text())
    entry = vocabulary["subjects"][subject]
    return str(entry["label"] if topic is None else entry["topics"][topic])


def question_forms(game: dict[str, Any]) -> list[dict[str, Any]]:
    """Every question of a tap-to-choose game with its variations, as a round may ask them."""
    return [
        form
        for question in game["questions"]
        for form in (question, *question.get("variations", ()))
    ]


def forms_on_screen(game: dict[str, Any], labels: set[str]) -> list[dict[str, Any]]:
    """The question forms whose prompt, choices and text rows are all among the screen's labels.

    Labels are compared through spaced(), so a starter packaged with plain spaces matches the
    bundled revision's French no-break spaces."""
    return [
        form
        for form in question_forms(game)
        if spaced(form["prompt"]) in labels
        and {spaced(choice) for choice in form["choices"]} <= labels
        and all(spaced(row) in labels for row in form["visualRows"] if "★" not in row)
    ]


def screen_labels() -> set[str]:
    """Every text on screen through spaced(), or none while the screen cannot be read."""
    hierarchy = read_hierarchy(fresh=True)
    if hierarchy is None:
        return set()
    return {spaced(node.get("text")) for node in hierarchy.iter("node")}


def only_one_on_screen(matching: Callable[[set[str]], list[Any]], what: str) -> Any:
    """Wait until exactly one candidate matches the screen's labels, and return it."""
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline:
        shown = matching(screen_labels())
        if len(shown) == 1:
            return shown[0]
        time.sleep(0.2)
    raise AssertionError(f"Expected exactly one {what} on screen")


def shown_question(game: dict[str, Any]) -> dict[str, Any]:
    """The question or variation on screen, told apart by its prompt, choices and text rows."""
    form: dict[str, Any] = only_one_on_screen(
        lambda labels: forms_on_screen(game, labels), f"question of {game['id']}"
    )
    return form


def pair_sets(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    """A matching game's pairs followed by its pair variations; a round plays one set."""
    return [game["pairs"], *game.get("pairVariations", ())]


def pair_sets_on_screen(game: dict[str, Any], labels: set[str]) -> list[list[dict[str, Any]]]:
    return [
        pairs
        for pairs in pair_sets(game)
        if all(spaced(pair[side]) in labels for pair in pairs for side in ("left", "right"))
    ]


def shown_pairs(game: dict[str, Any]) -> list[dict[str, Any]]:
    """The set of pairs on screen at the start of a round, told apart by its words."""
    pairs: list[dict[str, Any]] = only_one_on_screen(
        lambda labels: pair_sets_on_screen(game, labels), f"set of pairs of {game['id']}"
    )
    return pairs


def play_choices(game: dict[str, Any]) -> None:
    """Answer each question from the bundled answers, the first one wrong once."""
    count = len(game["questions"])
    maximum, score = 2 * count, 0
    for number in range(1, count + 1):
        visible(UI.text("question_progress", number, count))
        described(UI.quantity("question_points", 2, 2, score, maximum))
        question = shown_question(game)
        won = 2
        if number == 1:
            tap(next(choice for choice in question["choices"] if choice != question["answer"]))
            visible(question["retryFeedback"])
            described(UI.quantity("question_points", 1, 1, score, maximum))
            won = 1
        tap(question["answer"])
        visible(question["correctFeedback"])
        score += won
        described(UI.quantity("points_won", won, won, score, maximum))
        tap(UI.text("next" if number < count else "finish"))
    visible(UI.text("game_over"))
    visible(game["completionMessage"])


def play_pairs(game: dict[str, Any]) -> None:
    """Match each pair of the set on screen, after one wrong pair and its retry hint."""
    pairs = shown_pairs(game)
    maximum, score = 2 * len(pairs), 0
    visible(UI.text("pair_progress", 0, len(pairs)))
    described(UI.text("score_so_far", 0, maximum))
    tap(pairs[0]["left"])
    visible(UI.text("chosen_word", pairs[0]["left"]))
    described(UI.quantity("pair_points", 2, 2, 0, maximum))
    tap(pairs[1]["right"])
    visible(pairs[0]["retryFeedback"])
    visible(UI.text("pair_progress", 0, len(pairs)))
    described(UI.quantity("pair_points", 1, 1, 0, maximum))
    for matched, pair in enumerate(pairs, start=1):
        # A wrong pair keeps its left tile chosen, so the retry taps only the right one.
        if matched > 1:
            tap(pair["left"])
            described(UI.quantity("pair_points", 2, 2, score, maximum))
        tap(pair["right"])
        visible(pair["correctFeedback"])
        visible(UI.text("pair_progress", matched, len(pairs)))
        won = 1 if matched == 1 else 2
        score += won
        described(UI.quantity("points_won", won, won, score, maximum))
    tap(UI.text("finish"))
    visible(UI.text("game_over"))
    visible(game["completionMessage"])


def open_child_chooser() -> None:
    """Scroll the header fully into view and tap it until the chooser opens.

    A header scrolled up under the status bar can still read as visible, and a tap there lands on
    the status bar.
    """
    width, height = display_size()
    for _ in range(3):
        adb(
            "shell",
            "input",
            "swipe",
            str(width // 2),
            str(height // 3),
            str(width // 2),
            str(height * 5 // 6),
            "300",
        )
        time.sleep(0.5)
        tap(SWITCH_CHILD, scroll_up_first=True)
        time.sleep(1)
        hierarchy = read_hierarchy(fresh=True)
        if hierarchy is not None and any(
            spaced(node.get("text")) == spaced(UI.text("who_plays"))
            for node in hierarchy.iter("node")
        ):
            return
    raise AssertionError("The child chooser did not open")


def play_two_starters(choices_id: str, pairs_id: str, empty_year: str) -> None:
    """A tap-to-choose and a matching starter, offline, for two children whose results stay apart."""
    choices = bundled_game(choices_id)
    pairs = bundled_game(pairs_id)
    [chosen] = choices["classification"]
    [matched] = pairs["classification"]
    choices_best = UI.text(
        "best_score", 2 * len(choices["questions"]) - 1, 2 * len(choices["questions"])
    )
    pairs_best = UI.text("best_score", 2 * len(pairs["pairs"]) - 1, 2 * len(pairs["pairs"]))
    all_years = UI.text("year_filter", UI.text("all_years_short"))
    airplane_mode_is_on()
    restart_app()
    visible(APP.name)
    visible(UI.text("who_plays"))
    add_child("Alice")
    add_child("Bob")
    tap("Alice")
    visible(UI.text("games"))
    visible(choices["title"])
    visible(pairs["title"])

    choose_filter(all_years, choices["year"])
    choose_filter(
        UI.text("subject_filter", UI.text("all_subjects_short")),
        classification_label(chosen["subject"]),
    )
    choose_filter(
        UI.text("topic_filter", UI.text("all_topics_short")),
        classification_label(chosen["subject"], chosen["topics"][0]),
    )
    visible(choices["objective"], absent=(pairs["title"],))
    tap(choices["title"])
    visible(choices["workedExample"])
    tap(UI.text("play"))
    play_choices(choices)
    tap(UI.text("back_to_catalogue"))
    visible(UI.text("game_done"))
    visible(choices_best)

    tap(UI.text("filters"), scroll_up_first=True)
    tap(UI.text("year_filter", choices["year"]))
    tap(empty_year)
    visible(UI.text("no_games_for_filter"))
    tap(UI.text("clear_filters"))
    choose_filter(
        UI.text("topic_filter", UI.text("all_topics_short")),
        classification_label(matched["subject"], matched["topics"][0]),
    )
    visible(pairs["objective"], absent=(choices["title"],))
    tap(pairs["title"])
    visible(pairs["workedExample"])
    tap(UI.text("play"))
    play_pairs(pairs)
    tap(UI.text("back_to_catalogue"))
    visible(pairs_best)

    open_child_chooser()
    tap("Bob")
    tap(UI.text("filters"))
    tap(UI.text("clear_filters"))
    visible(choices["title"], absent=(UI.text("game_done"),))
    visible(UI.text("playing_for", "Bob"), scroll_up_first=True)

    restart_app()
    visible(UI.text("who_plays"))
    visible("Bob")
    tap("Alice")
    visible(UI.text("game_done"))
    visible(pairs_best)
    open_child_chooser()
    tap(UI.text("parents_area"))
    pass_parent_check()
    tap(UI.text("delete_child", "Bob"))
    visible(UI.text("delete_child_title", "Bob"))
    tap(UI.text("delete"))
    visible(UI.text("delete_child", "Alice"), absent=(UI.text("delete_child", "Bob"),))
    tap(UI.text("back"))
    visible("Alice", absent=("Bob",))
    airplane_mode_is_on()


# Petits Pas keeps its own detailed walk, written before apps had their own folders.
DETAILED_WALKS: dict[str, Callable[[], None]] = {"petits-pas": play_starter}


def play_app_starters() -> None:
    """The app's walk through its bundled starters: its detailed walk, or the two-starter walk
    over the tap-to-choose and matching starters its flavor's smoke-test.json names."""
    walk = DETAILED_WALKS.get(APP.id)
    if walk is not None:
        walk()
        return
    plan_path = APP.folder / "smoke-test.json"
    try:
        plan = json.loads(plan_path.read_text(encoding="utf-8"))
        choices, pairs, empty_year = plan["choices"], plan["pairs"], plan["emptyYear"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise AssertionError(
            f"{plan_path}: name the app's choices and pairs starters and an emptyYear"
        ) from error
    play_two_starters(choices, pairs, empty_year=empty_year)


def run(report_directory: Path) -> int:
    report_directory.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    failure = None
    try:
        play_app_starters()
    except Exception:
        failure = traceback.format_exc()
        print(failure, file=sys.stderr)

    suite = ET.Element("testsuite", name="APK smoke", tests="1", failures=str(int(bool(failure))))
    case = ET.SubElement(
        suite,
        "testcase",
        name=f"{APP.name}: pupils play both starters in airplane mode",
        time=f"{time.monotonic() - started:.2f}",
    )
    if failure:
        ET.SubElement(
            case, "failure", message="The installed APK failed the UI smoke test"
        ).text = failure
    ET.ElementTree(suite).write(
        report_directory / "starters-smoke.xml", encoding="utf-8", xml_declaration=True
    )
    if failure:
        return 1
    print(f"{APP.name} offline APK smoke test passed.")
    return 0


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("Usage: smoke_test.py REPORT_DIRECTORY")
    return run(Path(sys.argv[1]))


if __name__ == "__main__":
    sys.exit(main())
