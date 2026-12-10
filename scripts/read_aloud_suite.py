#!/usr/bin/env python3
"""Check the installed app's 🔊 beside each text and button (#75) through real taps and real audio.

Starts from cleared app data, so the chooser shows « Demande à un parent… ». The app logs
« Naming <key> » as each clip starts; Android's audio service shows which players run. Needs no
root, so it also runs on the family tablet with the coverage build.
"""

import re
import sys
import time
from collections.abc import Callable

from android_screen import (
    adb,
    airplane_mode_is_on,
    display_size,
    read_hierarchy,
)
from smoke_test import (
    PACKAGE,
    UI,
    enter_text,
    pass_parent_check,
    restart_app,
    tap,
    visible,
)

# Each 🔊 is named « Écouter : » and what it reads.
SPEAKER = UI.text("listen_to", "")
# What the chooser shows with no child yet, in screen order, and each text's clip.
CHOOSER = {
    UI.text("who_plays"): "who-plays",
    UI.text("ask_parent_to_add_child"): "ask-parent-to-add-child",
    UI.text("add_child"): "add-child",
    UI.text("parents_area"): "parents-area",
}
PARENT_CHECK = UI.text("parent_check_title")
GAME = "Les étoiles à compter"
INSTRUCTIONS = "Compte les étoiles. Touche le bon nombre."


def clear_log() -> None:
    adb("logcat", "-c")


def named() -> list[str]:
    log = adb("logcat", "-d", "-s", "ReadAloud:I").stdout
    return re.findall(r"Naming ([a-z0-9-]+)", log)


def speaking() -> int:
    """Players of spoken media running now, in any app on the device."""
    audio = adb("shell", "dumpsys", "audio").stdout
    players = audio.split("players:", 1)[-1].split("ducked players", 1)[0]
    return sum(
        "state:started" in line and "CONTENT_TYPE_SPEECH" in line and "USAGE_MEDIA" in line
        for line in players.splitlines()
    )


def wait_for(condition: Callable[[], bool], what: str, seconds: float = 20) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.1)
    raise AssertionError(f"Timed out waiting for {what}; named so far: {named()}")


def assert_silent_for(seconds: float) -> None:
    """Nothing plays and no further clip starts."""
    before = named()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if speaking():
            raise AssertionError("Audio still playing after it should have stopped")
        time.sleep(0.2)
    if named() != before:
        raise AssertionError(f"Playback went on: {before} became {named()}")


def speakers() -> dict[str, tuple[int, int, int, int]]:
    """Each 🔊 on screen: what it reads and its bounds."""
    hierarchy = read_hierarchy(fresh=True)
    if hierarchy is None:
        raise AssertionError("Could not read the screen")
    found = {}
    for node in hierarchy.iter("node"):
        name = node.get("content-desc") or ""
        if node.get("package") == PACKAGE and name.startswith(SPEAKER):
            if node.get("clickable") != "true":
                raise AssertionError(f"The 🔊 {name!r} is not a touch control")
            left, top, right, bottom = map(int, re.findall(r"\d+", node.attrib["bounds"]))
            found[name.removeprefix(SPEAKER)] = (left, top, right, bottom)
    return found


def tap_speaker(label: str, *, at_inner_edge: bool = False) -> None:
    """Taps the 🔊 for {label}: its centre, or just inside the edge facing what it reads."""
    left, top, right, bottom = speakers()[label]
    x = left + 4 if at_inner_edge else (left + right) // 2
    adb("shell", "input", "tap", str(x), str((top + bottom) // 2))


def no_parent_check() -> None:
    hierarchy = read_hierarchy(fresh=True)
    texts = (
        {node.get("text") for node in hierarchy.iter("node")} if hierarchy is not None else set()
    )
    if PARENT_CHECK in texts:
        raise AssertionError("Tapping 🔊 opened the parent check behind « Ajouter un enfant »")


def heard_alone(key: str, label: str) -> None:
    """Exactly this clip starts and finishes. The app names a clip once it has started."""
    wait_for(lambda: named() == [key], f"« {label} » to start")
    wait_for(lambda: not speaking(), f"« {label} » to finish")
    if named() != [key]:
        raise AssertionError(f"Expected only {key}, got {named()}")


def one_speaker_per_text() -> None:
    found = list(speakers())
    if found != list(CHOOSER):
        raise AssertionError(f"Expected a 🔊 for each of {list(CHOOSER)}, got {found}")


def each_speaker_reads_only_its_text() -> None:
    for label, key in CHOOSER.items():
        clear_log()
        tap_speaker(label)
        heard_alone(key, label)
        assert_silent_for(1)


def speaker_never_presses_its_button() -> None:
    for at_inner_edge in (False, True):
        clear_log()
        tap_speaker(UI.text("add_child"), at_inner_edge=at_inner_edge)
        wait_for(lambda: named() == ["add-child"], "« Ajouter un enfant »")
        no_parent_check()
        visible(UI.text("who_plays"))


def another_speaker_replaces_the_clip() -> None:
    clear_log()
    tap_speaker(UI.text("ask_parent_to_add_child"))
    wait_for(lambda: speaking() == 1, "the first clip")
    tap_speaker(UI.text("parents_area"))
    overlapping = 0
    deadline = time.monotonic() + 20
    while named()[-1:] != ["parents-area"] or speaking():
        if time.monotonic() > deadline:
            raise AssertionError(f"The second clip did not finish: {named()}")
        overlapping = max(overlapping, speaking())
        time.sleep(0.05)
    if overlapping > 1:
        raise AssertionError(f"{overlapping} clips played at once")
    if named() != ["ask-parent-to-add-child", "parents-area"]:
        raise AssertionError(f"Expected the first clip then the second, got {named()}")


def start_long_clip() -> None:
    clear_log()
    tap_speaker(UI.text("ask_parent_to_add_child"))
    wait_for(lambda: speaking() == 1, "the clip to play")


def other_tap_stops() -> None:
    start_long_clip()
    # Blank page below the controls: a tap that reaches no button still stops the reading.
    width, height = display_size()
    adb("shell", "input", "tap", str(width // 10), str(height * 4 // 5))
    assert_silent_for(2)


def rotation_stops() -> None:
    start_long_clip()
    rotation = adb("shell", "settings", "get", "system", "user_rotation").stdout.strip()
    automatic = adb("shell", "settings", "get", "system", "accelerometer_rotation").stdout.strip()
    try:
        adb("shell", "settings", "put", "system", "accelerometer_rotation", "0")
        before = display_size()
        adb("shell", "settings", "put", "system", "user_rotation", "0" if rotation != "0" else "1")
        wait_for(lambda: display_size() != before, "the tablet to turn")
        time.sleep(0.5)  # The activity is recreated after the display turns.
        assert_silent_for(2)
    finally:
        adb("shell", "settings", "put", "system", "user_rotation", rotation)
        adb("shell", "settings", "put", "system", "accelerometer_rotation", automatic)
    visible(UI.text("who_plays"))


def play_loop_speakers_never_press_their_buttons() -> None:
    """The 🔊 beside a game card and beside « Jouer » read without opening anything."""
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text("Zoe")
    tap(UI.text("add"))
    tap("Zoe")
    visible(UI.text("filters"))
    clear_log()
    tap_speaker(GAME, at_inner_edge=True)
    heard_alone("game-compter-les-etoiles-title", GAME)
    visible(UI.text("filters"))
    # Opening a game reads its instructions by itself (#76); let that finish first.
    clear_log()
    tap(GAME)
    heard_alone("game-compter-les-etoiles-instructions", INSTRUCTIONS)
    clear_log()
    tap_speaker(UI.text("play"), at_inner_edge=True)
    heard_alone("play", UI.text("play"))
    visible(INSTRUCTIONS)


def quick_taps_never_overlap() -> None:
    """Two speakers tapped back to back: the first clip stops, the second plays alone."""
    bounds = speakers()
    clear_log()
    for label in (INSTRUCTIONS, UI.text("play")):
        left, top, right, bottom = bounds[label]
        adb("shell", "input", "tap", str((left + right) // 2), str((top + bottom) // 2))
    overlapping = 0
    deadline = time.monotonic() + 20
    while named()[-1:] != ["play"] or speaking():
        if time.monotonic() > deadline:
            raise AssertionError(f"The second clip did not finish: {named()}")
        overlapping = max(overlapping, speaking())
        time.sleep(0.05)
    if overlapping > 1:
        raise AssertionError(f"{overlapping} clips played at once")


def leaving_stops() -> None:
    clear_log()
    tap_speaker(INSTRUCTIONS)
    wait_for(lambda: speaking() == 1, "the clip to play")
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    assert_silent_for(2)


def main() -> int:
    airplane_mode_is_on()
    restart_app()
    visible(UI.text("who_plays"))
    if speaking():
        raise AssertionError("Audio played before anyone tapped 🔊")
    for check in (
        one_speaker_per_text,
        each_speaker_reads_only_its_text,
        speaker_never_presses_its_button,
        another_speaker_replaces_the_clip,
        other_tap_stops,
        rotation_stops,
        play_loop_speakers_never_press_their_buttons,
        quick_taps_never_overlap,
    ):
        check()
    leaving_stops()
    print("Read-aloud suite passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
