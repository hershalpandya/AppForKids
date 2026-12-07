"""The contract every language pack fills: what the tools know about one language.

Each module in this package (`fr`, `nl`, `en`) holds everything about its language in one place
and exports it as `LANGUAGE`: the names a parent may give it, its typography rules, its
read-aloud voices by regional locale and its plural rule. `languages.py` lists the packs and is the only module other
tools ask; adding a language is one new pack plus one line there.
"""

import re
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class SpeechLanguage:
    """Everything `read_aloud.py` needs to voice and check clips in one regional language."""

    locale: str
    # Sent as a speech_metadata annotation, never as text: TTS reads every word it is sent.
    style: str
    # Text that tells the voice how to speak instead of being what the child hears (#137).
    voice_instruction: re.Pattern[str]
    transcribe_prompt: str
    # The line before each clip in a transcription request, numbered from 1.
    clip_heading: str
    # How a worked example starts; its inner pause would mislead the batch cut.
    worked_example: str
    # The marker the transcription prompt asks for when a clip has noise or extra speech.
    problem_marker: str
    # Lowercase words, numbers as digits and spelling differences that sound alike removed.
    comparable: Callable[[str], str]


def one_only_for_one(count: int) -> str:
    """Android's plural quantity for languages where only 1 is singular (« 0 points »)."""
    return "one" if count == 1 else "other"


@dataclass(frozen=True)
class Language:
    code: str
    # Lowercase names and codes a parent may write for this language, besides `code` itself.
    names: frozenset[str]
    # Findings about a game's text; None where the language has no rules a reader cannot see.
    typography: Callable[[Any], Iterator[str]] | None = None
    speech: Mapping[str, SpeechLanguage] = field(default_factory=dict)
    # The `<plurals>` quantity Android picks for a count, for the small counts the apps show.
    plural: Callable[[int], str] = one_only_for_one

    def typography_findings(self, game: Any) -> list[str]:
        return [] if self.typography is None else list(self.typography(game))

    def speech_for(self, locale: str) -> SpeechLanguage:
        try:
            return self.speech[locale]
        except KeyError:
            raise ValueError(f"Read-aloud has no speech language for {locale} yet") from None
