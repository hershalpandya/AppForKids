#!/usr/bin/env python3
"""Check the installed app's one 🔊 per screen (#70) through real taps and real audio.

Starts from cleared app data, so the chooser shows « Demande à un parent… ». The app logs
« Naming <key> » as each step starts; Android's audio service shows which players run. Needs no
root, so it also runs on the family tablet with the coverage build.
"""

import re
import sys
import time
from collections.abc import Callable

from smoke_test import adb, airplane_mode_is_on, display_size, restart_app, tap, visible

LISTEN = "Écouter"
CHOOSER = ["who-plays", "ask-parent-to-add-child", "add-child", "parents-area"]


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
    """Nothing plays and no further step starts."""
    before = named()
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if speaking():
            raise AssertionError("Audio still playing after it should have stopped")
        time.sleep(0.2)
    if named() != before:
        raise AssertionError(f"Playback went on: {before} became {named()}")


def start_listening() -> None:
    clear_log()
    tap(LISTEN)
    wait_for(lambda: named()[:1] == CHOOSER[:1], "the first step")


def sequence_in_order() -> None:
    start_listening()
    wait_for(lambda: len(named()) == len(CHOOSER) and not speaking(), "the whole sequence")
    if named() != CHOOSER:
        raise AssertionError(f"Expected {CHOOSER}, got {named()}")
    assert_silent_for(1)


def listen_again_restarts() -> None:
    start_listening()
    tap(LISTEN)
    wait_for(lambda: named().count(CHOOSER[0]) == 2, "the restart")
    overlapping = 0
    deadline = time.monotonic() + 30
    while len(named()) < len(CHOOSER) + 1 or speaking():
        if time.monotonic() > deadline:
            raise AssertionError(f"The restarted sequence did not finish: {named()}")
        overlapping = max(overlapping, speaking())
        time.sleep(0.1)
    if overlapping > 1:
        raise AssertionError(f"{overlapping} clips played at once")
    restarted = named()[named().index(CHOOSER[0], 1) :]
    if restarted != CHOOSER:
        raise AssertionError(f"Expected the restart to read {CHOOSER}, got {restarted}")


def other_tap_stops() -> None:
    start_listening()
    # Blank page below the controls: a tap that reaches no button still stops the reading.
    width, height = display_size()
    adb("shell", "input", "tap", str(width // 10), str(height * 4 // 5))
    assert_silent_for(2)


def rotation_stops() -> None:
    start_listening()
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
    visible(LISTEN)


def leaving_stops() -> None:
    start_listening()
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    assert_silent_for(2)


def main() -> int:
    airplane_mode_is_on()
    restart_app()
    visible("Qui va jouer\u202f?")
    visible(LISTEN)
    if speaking():
        raise AssertionError("Audio played before anyone tapped « Écouter »")
    for check in (sequence_in_order, listen_again_restarts, other_tap_stops, rotation_stops):
        check()
    leaving_stops()
    print("Read-aloud suite passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
