#!/usr/bin/env python3
"""Save, locate, revise and check private worksheet drafts."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from check_french_typography import findings
from release import ReleaseError, read_json, validate_game
from worksheet_intake import resolve_intake

REPO = Path(__file__).resolve().parents[1]


class DraftError(Exception):
    pass


def json_bytes(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def private(path: Path) -> Path:
    path = path.resolve()
    if path == REPO or REPO in path.parents:
        raise DraftError("Keep worksheet drafts in a private folder outside the checkout.")
    return path


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def language_section(review: str) -> str:
    match = re.search(r"(?m)^## Language review\s*$", review)
    if not match:
        raise DraftError("Source review must include a Language review for this revision.")
    end = re.search(r"(?m)^## ", review[match.end() :])
    section = review[match.start() : match.end() + end.start() if end else len(review)].strip()
    if not section.removeprefix("## Language review").strip():
        raise DraftError("Language review must contain the review findings or No findings.")
    return section


def answer_key(game: dict[str, Any], language: str, app: str) -> str:
    # The complete definition includes every prompt, alternative, solution and feedback,
    # including variations. It is generated from the exact game rather than copied by hand.
    content = json.dumps(game, ensure_ascii=False, indent=2)
    return (
        f"# Answer key\n\nApp: {app} · Game: {game['id']} · Revision: {game['revision']}\n\n"
        f"```json\n{content}\n```\n\n{language}\n"
    )


def load_intake(folder: Path) -> dict[str, Any]:
    saved = read_json(folder / "intake.json")
    if not isinstance(saved, dict) or saved.get("ok") is not True:
        raise DraftError("Saved intake is missing or invalid.")
    current = resolve_intake(saved.get("intake"))
    if not current["ok"] or current["intake"] != saved["intake"]:
        raise DraftError("Saved intake is no longer valid for this app and route.")
    return saved


def revision_paths(folder: Path) -> list[Path]:
    revisions = folder / "revisions"
    if not revisions.is_dir():
        return []
    return sorted(
        (p for p in revisions.iterdir() if p.is_dir() and p.name.isdecimal()),
        key=lambda p: int(p.name),
    )


def checked_revision(folder: Path, revision: Path, intake: dict[str, Any]) -> dict[str, Any]:
    manifest = read_json(revision / "manifest.json")
    if not isinstance(manifest, dict):
        raise DraftError("Invalid revision manifest.")
    files = ("game.json", "source-review.md", "answer-key.md")
    payload = {name: (revision / name).read_bytes() for name in files}
    if manifest.get("sha256") != {name: digest(payload[name]) for name in files}:
        raise DraftError("Revision files changed after saving; save and review a new revision.")
    game = validate_game(read_json(revision / "game.json"), revision / "game.json")
    identity = {
        "app": intake["intake"]["targetApp"],
        "game": game["id"],
        "revision": game["revision"],
    }
    if manifest.get("identity") != identity or revision.name != str(game["revision"]):
        raise DraftError("Revision identity does not match the saved game.")
    if game["year"] != intake["grade"]:
        raise DraftError("Draft year does not match the saved intake.")
    review = payload["source-review.md"].decode("utf-8")
    prefix = f"# Source review\n\nApp: {identity['app']} · Game: {game['id']} · Revision: {game['revision']}\n\n"
    if not review.startswith(prefix):
        raise DraftError("Source review does not match this revision.")
    if payload["answer-key.md"].decode("utf-8") != answer_key(
        game, language_section(review), identity["app"]
    ):
        raise DraftError("Answer key does not match this revision.")
    typography = list(findings(game))
    if typography:
        raise DraftError("French typography check failed: " + typography[0])
    return game


def save_revision(folder: Path, game_path: Path, review_path: Path, *, first: bool) -> Path:
    folder = private(folder)
    intake = load_intake(folder)
    game = validate_game(read_json(game_path), game_path)
    if game["year"] != intake["grade"]:
        raise DraftError("Draft year does not match the saved intake.")
    typography = list(findings(game))
    if typography:
        raise DraftError("French typography check failed: " + typography[0])
    revisions = revision_paths(folder)
    if first and revisions:
        raise DraftError("This game folder already has revisions; use revise.")
    if not first:
        if not revisions:
            raise DraftError("No saved revision found in this folder.")
        previous = checked_revision(folder, revisions[-1], intake)
        if game["id"] != previous["id"]:
            raise DraftError("A correction must keep the existing game ID.")
        if game["revision"] != previous["revision"] + 1:
            raise DraftError("A correction must increment the latest revision by one.")
    review = review_path.read_text(encoding="utf-8").strip()
    review = re.sub(
        r"\A# Source review\n\nApp: [^\n]+ · Game: [^\n]+ · Revision: [0-9]+\n\n",
        "",
        review,
        count=1,
    )
    language = language_section(review)
    app = intake["intake"]["targetApp"]
    review_text = (
        f"# Source review\n\nApp: {app} · Game: {game['id']} · "
        f"Revision: {game['revision']}\n\n{review}\n"
    )
    payload = {
        "game.json": json_bytes(game),
        "source-review.md": review_text.encode("utf-8"),
        "answer-key.md": answer_key(game, language, app).encode("utf-8"),
    }
    identity = {"app": app, "game": game["id"], "revision": game["revision"]}
    manifest = {
        "identity": identity,
        "sha256": {name: digest(data) for name, data in payload.items()},
    }
    revisions_dir = folder / "revisions"
    revisions_dir.mkdir(parents=True, exist_ok=True)
    target = revisions_dir / str(game["revision"])
    if target.exists():
        raise DraftError("That revision already exists.")
    with tempfile.TemporaryDirectory(prefix=".draft-", dir=revisions_dir) as temporary:
        stage = Path(temporary) / "revision"
        stage.mkdir()
        for name, data in payload.items():
            (stage / name).write_bytes(data)
        (stage / "manifest.json").write_bytes(json_bytes(manifest))
        os.rename(stage, target)
    return target / "game.json"


def initialize(root: Path, intake_path: Path, game_path: Path, review_path: Path) -> Path:
    root = private(root)
    resolved = resolve_intake(read_json(intake_path))
    if not resolved["ok"]:
        raise DraftError(
            "Intake is incomplete or invalid: " + json.dumps(resolved["issues"], ensure_ascii=False)
        )
    game = validate_game(read_json(game_path), game_path)
    folder = root / resolved["intake"]["targetApp"] / game["id"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        (folder / "intake.json").write_bytes(json_bytes(resolved))
        return save_revision(folder, game_path, review_path, first=True)
    except DraftError, ReleaseError, OSError, ValueError:
        # Do not leave an incomplete folder that could be mistaken for a draft.
        import shutil

        shutil.rmtree(folder)
        raise


def locate(root: Path, app: str, game_id: str) -> Path:
    root = private(root)
    matches = []
    for intake_file in root.rglob("intake.json"):
        try:
            folder = intake_file.parent
            intake = load_intake(folder)
            revisions = revision_paths(folder)
            if intake["intake"]["targetApp"] == app and revisions:
                game = checked_revision(folder, revisions[-1], intake)
                if game["id"] == game_id:
                    matches.append(folder)
        except DraftError, ReleaseError, OSError, ValueError, KeyError:
            continue
    if len(matches) != 1:
        raise DraftError(
            f"Found {len(matches)} matching folders. Ask the parent for the draft folder."
        )
    return matches[0]


def check_preview(draft: Path) -> None:
    draft = draft.resolve()
    folder = draft.parent.parent.parent
    if draft.name != "game.json" or draft.parent.parent.name != "revisions":
        return  # Existing standalone preview definitions remain supported.
    folder = private(folder)
    intake = load_intake(folder)
    checked_revision(folder, draft.parent, intake)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create", help="save the first reviewed revision")
    create.add_argument("--root", type=Path, required=True)
    create.add_argument("--intake", type=Path, required=True)
    create.add_argument("--game", type=Path, required=True)
    create.add_argument("--review", type=Path, required=True)
    revise = commands.add_parser("revise", help="save a corrected revision")
    revise.add_argument("--folder", type=Path, required=True)
    revise.add_argument("--game", type=Path, required=True)
    revise.add_argument("--review", type=Path, required=True)
    revise.add_argument("--target-app", help="requested target app, if supplied")
    lookup = commands.add_parser("locate", help="find one saved app/game folder")
    lookup.add_argument("--root", type=Path, required=True)
    lookup.add_argument("--app", required=True)
    lookup.add_argument("--game", required=True)
    check = commands.add_parser("check-preview", help="check a managed revision before preview")
    check.add_argument("draft", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "create":
            print(initialize(args.root, args.intake, args.game, args.review))
        elif args.command == "revise":
            if args.target_app:
                intake = load_intake(private(args.folder))
                name = args.target_app.casefold().strip()
                if name not in (
                    intake["intake"]["targetApp"].casefold(),
                    intake["profile"]["name"].casefold(),
                ):
                    raise DraftError(
                        "A different target app needs an independent draft and new intake."
                    )
            print(save_revision(args.folder, args.game, args.review, first=False))
        elif args.command == "locate":
            print(locate(args.root, args.app, args.game))
        else:
            check_preview(args.draft)
    except (DraftError, ReleaseError, OSError, ValueError, KeyError) as error:
        print(f"Worksheet draft: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
