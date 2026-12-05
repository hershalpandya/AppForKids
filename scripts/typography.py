"""The typography check for an app's language, where one exists.

Drafting and preview ask this module, not a language's checker, so a draft is always checked
against its own app's language: French rules for Petits Pas, Dutch rules for Kleine Stapjes.
"""

from collections.abc import Callable, Iterator
from typing import Any

import check_dutch_typography
import check_french_typography
from app_registry import AppProfile

CHECKS: dict[str, Callable[[Any], Iterator[str]]] = {
    "fr": check_french_typography.findings,
    "nl": check_dutch_typography.findings,
}


def covered(app: AppProfile) -> bool:
    return app.language in CHECKS


def findings(app: AppProfile, game: Any) -> list[str]:
    """Typography findings for a game in this app's language; none where no check exists yet."""
    check = CHECKS.get(app.language)
    return [] if check is None else list(check(game))


def failure(app: AppProfile, game: Any) -> str | None:
    """The first finding as an error message, or None when the game passes."""
    found = findings(app, game)
    return f"{app.locale} typography check failed: {found[0]}" if found else None
