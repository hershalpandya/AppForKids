#!/usr/bin/env python3
"""Check automatic read-aloud with real taps and bundled audio in airplane mode."""

import sys

from android_screen import (
    airplane_mode_is_on,
)
from read_aloud_suite import (
    assert_silent_for,
    clear_log,
    named,
    speaking,
    tap_speaker,
    wait_for,
)
from smoke_test import (
    UI,
    enter_text,
    pass_parent_check,
    restart_app,
    tap,
    visible,
)

CHILD = "Camille"
COUNTING = "Les étoiles à compter"
SYNONYMS = "Les mots de même sens"
AUTOMATIC_AUDIO = "Lecture audio automatique"
COUNTING_INSTRUCTIONS = "game-compter-les-etoiles-instructions"


def expect_clip(key: str) -> None:
    def plays_alone() -> bool:
        players = speaking()
        if players > 1:
            raise AssertionError(f"{players} clips played at once")
        return players == 1 and named() == [key]

    wait_for(plays_alone, f"only {key} playing", seconds=4)


def expect_silence() -> None:
    assert_silent_for(1)
    if named():
        raise AssertionError(f"Unexpected clips: {named()}")


def add_child(name: str = CHILD) -> None:
    tap(UI.text("add_child"))
    pass_parent_check()
    enter_text(name)
    tap(UI.text("add"))


def counting_game() -> None:
    tap(CHILD)
    clear_log()
    tap(COUNTING)
    expect_clip(COUNTING_INSTRUCTIONS)
    wait_for(lambda: speaking() == 0, "instructions to finish")
    assert_silent_for(1)
    if named() != [COUNTING_INSTRUCTIONS]:
        raise AssertionError(f"Instructions played more than once: {named()}")

    clear_log()
    tap(UI.text("play"))
    expect_silence()
    tap("3")
    expect_clip("game-compter-les-etoiles-retry-1")
    clear_log()
    tap("4")
    # A right answer stays quiet; its words are on screen (parent, 29 November 2026).
    visible("Bravo, il y a 4 étoiles !")
    expect_silence()
    clear_log()
    tap(UI.text("next"))
    expect_silence()
    tap(UI.text("back_to_catalogue"))


def matching_game() -> None:
    """A P3 game straight after a P1 game reads nothing by itself (#191)."""
    clear_log()
    tap(SYNONYMS)
    expect_silence()
    tap(UI.text("play"))
    expect_silence()
    tap("content")
    expect_silence()
    tap("beau")
    expect_silence()
    tap("heureux")
    expect_silence()
    visible("Oui ! Sami est content : il est heureux.")


def set_automatic_audio(enabled: bool) -> None:
    tap(UI.text("parents_area"))
    pass_parent_check()
    current = visible(AUTOMATIC_AUDIO).get("checked")
    if current != str(not enabled).lower():
        raise AssertionError(f"Expected switch to be {not enabled}, found {current!r}")
    tap(AUTOMATIC_AUDIO)
    if visible(AUTOMATIC_AUDIO).get("checked") != str(enabled).lower():
        raise AssertionError(f"Expected switch to become {enabled}")
    tap(UI.text("back"))


def parent_switch() -> None:
    restart_app()
    set_automatic_audio(False)
    add_child("Noah")
    restart_app()
    tap("Noah")
    clear_log()
    tap_speaker(COUNTING)
    expect_clip("game-compter-les-etoiles-title")
    clear_log()
    tap(COUNTING)
    expect_silence()
    tap_speaker(COUNTING)
    expect_clip("game-compter-les-etoiles-title")
    tap(UI.text("play"))
    clear_log()
    expect_silence()
    tap("3")
    expect_silence()
    tap("4")
    expect_silence()

    restart_app()
    set_automatic_audio(True)
    add_child("Lina")
    tap("Lina")
    clear_log()
    tap(COUNTING)
    expect_clip(COUNTING_INSTRUCTIONS)


def main() -> int:
    airplane_mode_is_on()
    restart_app()
    add_child()
    counting_game()
    matching_game()
    parent_switch()
    print("Automatic audio suite passed.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
