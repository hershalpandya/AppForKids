"""Everything the tools know about one language, found from an app or a parent's words.

Each language lives in its own pack in `language_packs/`: the names a parent may give it, its
typography check, its read-aloud voices by regional locale and its plural rule. Intake, drafting and read-aloud
ask this module, so adding a language is one new pack plus one entry in `LANGUAGES`.
"""

from typing import Any

from app_registry import AppProfile, registry
from language_packs import Language, SpeechLanguage, en, fr, nl

__all__ = ["LANGUAGES", "Language", "SpeechLanguage"]

LANGUAGES: tuple[Language, ...] = (fr.LANGUAGE, nl.LANGUAGE, en.LANGUAGE)
_BY_CODE = {language.code: language for language in LANGUAGES}


def named(text: str) -> str | None:
    """The language code a parent's name or code for a language stands for, if known."""
    key = text.casefold()
    for language in LANGUAGES:
        if key == language.code or key in language.names:
            return language.code
    return None


def by_code(code: str) -> Language:
    """A language by its two-letter code; one with no pack has no checks or voices yet."""
    return _BY_CODE.get(code, Language(code, frozenset()))


def of_app(app: AppProfile) -> Language:
    """The language an app speaks; one with no pack has no checks or voices yet."""
    return by_code(app.language)


def typography_failure(app: AppProfile, game: Any) -> str | None:
    """The first typography finding for a game in its app's language, as an error message."""
    found = of_app(app).typography_findings(game)
    return f"{app.locale} typography check failed: {found[0]}" if found else None


def speech_for_app(app_id: str) -> SpeechLanguage:
    """The read-aloud voice of a registered app, from its regional locale."""
    app = registry().app(app_id)
    return of_app(app).speech_for(app.locale)
