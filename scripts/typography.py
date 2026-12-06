"""Draft text traversal and matching for the language packs' typography checks, and the curly
quote rules that English and Dutch share."""

import re
from collections.abc import Iterator
from typing import Any

NNBSP, NBSP = "\u202f", "\u00a0"


def strings(value: Any, path: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(item, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from strings(item, f"{path}[{index}]")


# No space before ; : ! or ?, “ ” quotes and ’ apostrophes, as English and Dutch write them.
CURLY_QUOTE_RULES = [
    # A space of any width between a word and its ; : ! or ? is French typography.
    (re.compile(f"(?<=\\w)[ {NBSP}{NNBSP}]+[;:!?]"), "remove the space before {char}"),
    (re.compile("[«»]"), "use “ ” instead of {char}"),
    (re.compile("'"), "use the typographic apostrophe U+2019 for {char}"),
    (re.compile('"'), "use “ ” instead of {char}"),
]


def match_findings(
    game: Any, rules: list[tuple[re.Pattern[str], str]], trim: str = ""
) -> Iterator[str]:
    for path, text in strings(game, ""):
        for pattern, message in rules:
            for match in pattern.finditer(text):
                shown = text.replace(NNBSP, "⍽").replace(NBSP, "␣")
                char = match.group()
                if trim:
                    char = char.strip(trim)
                yield f"{path}: col {match.start() + 1}: {message.format(char=char)}: {shown}"


def curly_quote_findings(game: Any) -> Iterator[str]:
    return match_findings(game, CURLY_QUOTE_RULES, trim=f" {NBSP}{NNBSP}")
