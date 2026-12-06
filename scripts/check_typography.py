#!/usr/bin/env python3
"""Report typography errors in a game draft's displayed text, by its language's rules.

Checks the characters a reader cannot verify by eye, as the language's pack in
`language_packs/` defines them: French no-break spaces and « », or the curly quotes and tight
punctuation of Dutch and English. A language without rules reports nothing.
Exit status: 0 when clean, 1 with findings, 2 when the draft cannot be read.
"""

import argparse
import json
import sys
from pathlib import Path

import languages


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--language",
        required=True,
        choices=sorted(language.code for language in languages.LANGUAGES),
        help="two-letter code of the draft's language",
    )
    parser.add_argument("draft", type=Path, help="game definition JSON")
    args = parser.parse_args()
    try:
        game = json.loads(args.draft.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        print(f"{args.draft}: cannot read: {error}", file=sys.stderr)
        return 2
    reported = languages.by_code(args.language).typography_findings(game)
    for line in reported:
        print(f"{args.draft}: {line}")
    return 1 if reported else 0


if __name__ == "__main__":
    sys.exit(main())
