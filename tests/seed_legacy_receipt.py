"""Seed historical Petits Pas approval receipts for regression tests."""

import argparse
import os
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/release.py"
sys.path.insert(0, str(SCRIPT.parent))
from app_registry import PETITS_PAS  # noqa: E402
from game_format import classification_labels, validate_game  # noqa: E402
from release import (  # noqa: E402
    ReleaseContext,
    ReleaseError,
    context_for,
    publish_receipt,
    read_json,
    receipt,
    starter_games,
)


def seed(store: Path, draft: Path, context: ReleaseContext) -> None:
    game = validate_game(read_json(draft), draft, context.vocabulary)
    if context.app.id != PETITS_PAS or "app" in game:
        raise ReleaseError("Legacy approval only accepts untagged Petits Pas fixtures")
    starter = starter_games(context).get(game["id"])
    if starter and game["revision"] <= starter["revision"]:
        raise ReleaseError(f"{draft}: increase the revision beyond the bundled starter revision")
    identifier = f"{game['id']}@{game['revision']}"
    publish_receipt(store, identifier, receipt(game))
    print(f"Approved {identifier} — {classification_labels(game, draft, context.vocabulary)}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", required=True, type=Path)
    parser.add_argument("draft", type=Path)
    args = parser.parse_args()
    starter = (
        SCRIPT.parents[1] / "tests/fixtures/starter-catalogue"
        if os.environ.get("APPFORKIDS_TEST_STARTERS") == "1"
        else None
    )
    try:
        seed(args.store, args.draft, context_for("petits-pas", starter))
    except ReleaseError as error:
        print(f"Release stopped: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
