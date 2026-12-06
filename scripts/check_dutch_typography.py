#!/usr/bin/env python3
"""Report Dutch typography errors in a game draft's displayed text.

Dutch puts no space before ; : ! or ?, writes the apostrophe as U+2019 (auto’s) and quotes with
“ ” or ‘ ’, never « ». A lone ? standing for a blank (« 3 + 4 = ? ») is not punctuation.
Exit status: 0 when clean, 1 with findings, 2 when the draft cannot be read.
"""

import argparse
import json
import sys
from pathlib import Path

from typography import english_dutch_findings as findings

__all__ = ["findings"]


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
