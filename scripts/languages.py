"""Everything the tools know about one language, found from an app or a parent's words.

A `Language` holds the names a parent may give a worksheet's language, the typography check for
text in it, and its read-aloud voices by regional locale. Intake, drafting and read-aloud ask
this module, so adding a language is one entry here plus its checker and speech adapter.
"""

from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any

import check_french_typography
from app_registry import AppProfile, registry
from speech_language import DUTCH, FRENCH, INDIAN_ENGLISH, SpeechLanguage
from typography import english_dutch_findings


@dataclass(frozen=True)
class Language:
    code: str
    # Lowercase names and codes a parent may write for this language, besides `code` itself.
    names: frozenset[str]
    # Findings about a game's text; None where the language has no rules a reader cannot see.
    typography: Callable[[Any], Iterator[str]] | None = None
    speech: Mapping[str, SpeechLanguage] = field(default_factory=dict)

    def typography_findings(self, game: Any) -> list[str]:
        return [] if self.typography is None else list(self.typography(game))

    def speech_for(self, locale: str) -> SpeechLanguage:
        try:
            return self.speech[locale]
        except KeyError:
            raise ValueError(f"Read-aloud has no speech language for {locale} yet") from None


LANGUAGES = (
    Language(
        "fr",
        frozenset({"french", "français", "francais"}),
        check_french_typography.findings,
        {FRENCH.locale: FRENCH},
    ),
    Language(
        "nl",
        frozenset({"dutch", "nederlands", "néerlandais", "neerlandais", "vlaams", "flemish"}),
        english_dutch_findings,
        {DUTCH.locale: DUTCH},
    ),
    Language(
        "en",
        frozenset({"english", "anglais", "indian english"}),
        english_dutch_findings,
        {INDIAN_ENGLISH.locale: INDIAN_ENGLISH},
    ),
)
_BY_CODE = {language.code: language for language in LANGUAGES}


def named(text: str) -> str | None:
    """The language code a parent's name or code for a language stands for, if known."""
    key = text.casefold()
    for language in LANGUAGES:
        if key == language.code or key in language.names:
            return language.code
    return None


def of_app(app: AppProfile) -> Language:
    """The language an app speaks; one with no entry here has no checks or voices yet."""
    return _BY_CODE.get(app.language, Language(app.language, frozenset()))


def typography_failure(app: AppProfile, game: Any) -> str | None:
    """The first typography finding for a game in its app's language, as an error message."""
    found = of_app(app).typography_findings(game)
    return f"{app.locale} typography check failed: {found[0]}" if found else None


def speech_for_app(app_id: str) -> SpeechLanguage:
    """The read-aloud voice of a registered app, from its regional locale."""
    app = registry().app(app_id)
    return of_app(app).speech_for(app.locale)
