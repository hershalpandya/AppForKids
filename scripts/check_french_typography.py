#!/usr/bin/env python3
"""Report French typography errors in a game draft's displayed text.

Checks the invisible characters a reader cannot verify by eye: U+202F before ; ! ?,
U+00A0 before : and inside « », U+2019 apostrophes and « » instead of straight or curly quotes.
Exit status: 0 when clean, 1 with findings, 2 when the draft cannot be read.
"""

import argparse
import json
import re
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

NNBSP, NBSP = "\u202f", "\u00a0"
RULES = [
    # A ; ! or ? needs U+202F before it, except after another ! or ?.
    (re.compile(f"(?<![{NNBSP}!?])[;!?]"), "use U+202F before {char}"),
    # A colon needs U+00A0 before it, except between digits (10:30).
    (re.compile(f"(?<![{NBSP}\\d]):|(?<=\\d):(?!\\d)"), "use U+00A0 before {char}"),
    (re.compile("«(?!\u00a0)"), "use U+00A0 after {char}"),
    (re.compile("(?<!\u00a0)»"), "use U+00A0 before {char}"),
    (re.compile("'"), "use the typographic apostrophe U+2019 for {char}"),
    (re.compile('["\u201c\u201d\u2018]'), "use « » with U+00A0 inside instead of {char}"),
]


def strings(value: Any, path: str) -> Iterator[tuple[str, str]]:
    if isinstance(value, str):
        yield path, value
    elif isinstance(value, dict):
        for key, item in value.items():
            yield from strings(item, f"{path}.{key}" if path else str(key))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            yield from strings(item, f"{path}[{index}]")


def findings(game: Any) -> Iterator[str]:
    for path, text in strings(game, ""):
        for pattern, message in RULES:
            for match in pattern.finditer(text):
                shown = text.replace(NNBSP, "⍽").replace(NBSP, "␣")
                yield f"{path}: col {match.start() + 1}: {message.format(char=match.group())}: {shown}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("draft", type=Path, help="game definition JSON")
    args = parser.parse_args()
    try:
        game = json.loads(args.draft.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        print(f"{args.draft}: cannot read: {error}", file=sys.stderr)
        return 2
    reported = list(findings(game))
    for line in reported:
        print(f"{args.draft}: {line}")
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
