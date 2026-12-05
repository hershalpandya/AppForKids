#!/usr/bin/env python3
"""Save, locate, revise and check private worksheet drafts.

A draft folder holds one app's game: `intake.json` and `revisions/<n>/`. `revision_files` is the
single place that turns a game and its source review into the saved files, so saving a revision
and checking it later cannot disagree about what those files contain.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

import languages
from app_registry import AppProfile, registry
from game_format import AppVocabulary, validate_game
from jsonio import DataError, read_json
from worksheet_intake import resolve_intake

REPO = Path(__file__).resolve().parents[1]
FILES = ("game.json", "source-review.md", "answer-key.md")
# 1: the answer key was the game JSON alone. 2: a readable key, with the JSON as an appendix.
# Revisions saved in format 1 still check against format 1, so earlier drafts stay previewable.
ANSWER_KEY_FORMAT = 2
REVIEW_HEADER = re.compile(
    r"\A# Source review\n\nApp: [^\n]+ · Game: [^\n]+ · Revision: [0-9]+\n\n"
)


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


def section(review: str, heading: str, missing: str) -> str:
    """The `## heading` section of a review, which must say something."""
    match = re.search(rf"(?m)^## {re.escape(heading)}\s*$", review)
    if not match:
        raise DraftError(missing)
    end = re.search(r"(?m)^## ", review[match.end() :])
    text = review[match.start() : match.end() + end.start() if end else len(review)].strip()
    if not text.removeprefix(f"## {heading}").strip():
        raise DraftError(f"{heading} must not be empty.")
    return text


def language_section(review: str) -> str:
    return section(
        review,
        "Language review",
        "Source review must include a Language review for this revision.",
    )


def header(kind: str, app: str, game: dict[str, Any]) -> str:
    return f"# {kind}\n\nApp: {app} · Game: {game['id']} · Revision: {game['revision']}\n\n"


def bullets(label: str, values: Iterable[str]) -> list[str]:
    values = list(values)
    return [f"- {label}: " + " / ".join(values)] if values else []


def task_lines(form: dict[str, Any]) -> list[str]:
    """What the child reads, sees and taps for one tap-to-choose form, with the answer marked."""
    lines = [f"- Prompt: {form['prompt']}"]
    lines += bullets("Shows", form.get("visualRows", []))
    lines += bullets("Picture", [form["picture"]["description"]] if "picture" in form else [])
    lines += bullets("Diagram", (cake["description"] for cake in form.get("cakeDiagrams", [])))
    choices = (f"**{c}** ✓" if c == form["answer"] else c for c in form["choices"])
    lines.append("- Choices: " + " · ".join(choices))
    lines.append(f"- Correct feedback: {form['correctFeedback']}")
    lines.append(f"- Retry hint: {form['retryFeedback']}")
    return lines


def pair_table(pairs: list[dict[str, Any]]) -> list[str]:
    def cell(text: str) -> str:
        return text.replace("|", "\\|")

    rows = ["| Left | Right | Correct feedback | Retry hint |", "| --- | --- | --- | --- |"]
    rows += [
        "| "
        + " | ".join(cell(p[key]) for key in ("left", "right", "correctFeedback", "retryFeedback"))
        + " |"
        for p in pairs
    ]
    return rows


def readable_key(game: dict[str, Any]) -> str:
    lines = [
        f"**{game['title']}** · {game['year']}",
        "",
        f"- Instructions: {game['instructions']}",
        f"- Worked example: {game['workedExample']}",
        f"- Completion: {game['completionMessage']}",
    ]
    for number, question in enumerate(game.get("questions", []), 1):
        lines += ["", f"## Question {number}", "", *task_lines(question)]
        for form, variation in enumerate(question.get("variations", []), 2):
            lines += ["", f"### Question {number}, form {form}", "", *task_lines(variation)]
    if "pairs" in game:
        lines += ["", "## Pairs", "", *pair_table(game["pairs"])]
        for number, pairs in enumerate(game.get("pairVariations", []), 2):
            lines += ["", f"### Pair set {number}", "", *pair_table(pairs)]
    return "\n".join(lines)


def answer_key(game: dict[str, Any], language: str, app: str, key_format: int) -> str:
    # The complete definition includes every prompt, alternative, solution and feedback,
    # including variations. It is generated from the exact game rather than copied by hand.
    content = json.dumps(game, ensure_ascii=False, indent=2)
    if key_format == 1:
        return f"{header('Answer key', app, game)}```json\n{content}\n```\n\n{language}\n"
    return (
        f"{header('Answer key', app, game)}{readable_key(game)}\n\n{language}\n\n"
        f"## Full definition\n\n```json\n{content}\n```\n"
    )


def revision_files(
    app: str, game: dict[str, Any], review: str, key_format: int = ANSWER_KEY_FORMAT
) -> dict[str, bytes]:
    """The saved files for one revision; `review` may carry an earlier revision's header."""
    body = REVIEW_HEADER.sub("", review.strip(), count=1)
    return {
        "game.json": json_bytes(game),
        "source-review.md": (header("Source review", app, game) + body + "\n").encode("utf-8"),
        "answer-key.md": answer_key(game, language_section(body), app, key_format).encode("utf-8"),
    }


def load_intake(folder: Path) -> dict[str, Any]:
    """The saved intake, resolved again so the profile and reviews reflect today's registry."""
    saved = read_json(folder / "intake.json")
    if not isinstance(saved, dict) or saved.get("ok") is not True:
        raise DraftError("Saved intake is missing or invalid.")
    current = resolve_intake(saved.get("intake"))
    if not current["ok"] or current["intake"] != saved["intake"]:
        raise DraftError("Saved intake is no longer valid for this app and route.")
    return current


def revision_paths(folder: Path) -> list[Path]:
    revisions = folder / "revisions"
    if not revisions.is_dir():
        return []
    return sorted(
        (p for p in revisions.iterdir() if p.is_dir() and p.name.isdecimal()),
        key=lambda p: int(p.name),
    )


def drafting_app(app_id: str) -> AppProfile:
    """An app whose worksheet drafts can be reviewed and previewed."""
    app = registry().app(app_id)
    if not app.draft_grades:
        raise DraftError(f"Worksheet drafts are not yet available for {app.name}.")
    return app


def checked_draft(
    game: Any, source: object, app_id: str, grade: str | None = None
) -> dict[str, Any]:
    """The one check a worksheet draft passes before it is saved, reviewed or previewed.

    The app takes drafts; the game fits the format and the app's vocabulary; its year is one of
    the app's draft grades, and the intake's grade when one is given; its text passes the app's
    typography check. Raises DraftError, or DataError for the format, with the first problem.
    """
    app = drafting_app(app_id)
    checked = validate_game(game, source, AppVocabulary.for_app(app_id))
    if grade is not None and checked["year"] != grade:
        raise DraftError("Draft year does not match the saved intake.")
    if checked["year"] not in app.draft_grades:
        raise DraftError("Draft grade is not enabled for this app.")
    problem = languages.typography_failure(app, checked)
    if problem:
        raise DraftError(problem)
    return checked


def intake_draft(raw: Any, source: object, intake: dict[str, Any]) -> dict[str, Any]:
    """A draft checked for the app and grade of its intake; a draft without app identity takes
    the intake's app."""
    app = intake["intake"]["targetApp"]
    if isinstance(raw, dict):
        raw = {"app": app, **raw}
    return checked_draft(raw, source, app, intake["grade"])


def checked_revision(revision: Path, intake: dict[str, Any]) -> dict[str, Any]:
    manifest = read_json(revision / "manifest.json")
    if not isinstance(manifest, dict):
        raise DraftError("Invalid revision manifest.")
    payload = {name: (revision / name).read_bytes() for name in FILES}
    if manifest.get("sha256") != {name: digest(payload[name]) for name in FILES}:
        raise DraftError("Revision files changed after saving; save and review a new revision.")
    app = intake["intake"]["targetApp"]
    game = intake_draft(read_json(revision / "game.json"), revision / "game.json", intake)
    identity = {"app": app, "game": game["id"], "revision": game["revision"]}
    if manifest.get("identity") != identity or revision.name != str(game["revision"]):
        raise DraftError("Revision identity does not match the saved game.")
    key_format = manifest.get("answerKeyFormat", 1)
    expected = revision_files(app, game, payload["source-review.md"].decode("utf-8"), key_format)
    if payload["source-review.md"] != expected["source-review.md"]:
        raise DraftError("Source review does not match this revision.")
    if payload["answer-key.md"] != expected["answer-key.md"]:
        raise DraftError("Answer key does not match this revision.")
    return game


def save_revision(
    folder: Path, game_path: Path, review_path: Path, *, first: bool, target_app: str | None = None
) -> Path:
    folder = private(folder)
    intake = load_intake(folder)
    requested = None if target_app is None else [app.id for app in registry().find_apps(target_app)]
    if requested is not None and requested != [intake["intake"]["targetApp"]]:
        raise DraftError("A different target app needs an independent draft and new intake.")
    game = intake_draft(read_json(game_path), game_path, intake)
    revisions = revision_paths(folder)
    if first and revisions:
        raise DraftError("This game folder already has revisions; use revise.")
    if not first:
        if not revisions:
            raise DraftError("No saved revision found in this folder.")
        previous = checked_revision(revisions[-1], intake)
        if game["id"] != previous["id"]:
            raise DraftError("A correction must keep the existing game ID.")
        if game["revision"] != previous["revision"] + 1:
            raise DraftError("A correction must increment the latest revision by one.")
    app = intake["intake"]["targetApp"]
    payload = revision_files(app, game, review_path.read_text(encoding="utf-8"))
    section(
        payload["source-review.md"].decode("utf-8"),
        "Grade guidance",
        "Source review must include a Grade guidance section: the curriculum source and "
        f"grade guidance used for {game['year']}.",
    )
    manifest = {
        "identity": {"app": app, "game": game["id"], "revision": game["revision"]},
        "answerKeyFormat": ANSWER_KEY_FORMAT,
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
    game = intake_draft(read_json(game_path), game_path, resolved)
    folder = root / resolved["intake"]["targetApp"] / game["id"]
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    try:
        (folder / "intake.json").write_bytes(json_bytes(resolved))
        return save_revision(folder, game_path, review_path, first=True)
    except DraftError, DataError, OSError, ValueError:
        # Do not leave an incomplete folder that could be mistaken for a draft.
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
                game = checked_revision(revisions[-1], intake)
                if game["id"] == game_id:
                    matches.append(folder)
        except DraftError, DataError, OSError, ValueError, KeyError:
            continue
    if len(matches) != 1:
        raise DraftError(
            f"Found {len(matches)} matching folders. Ask the parent for the draft folder."
        )
    return matches[0]


def check_preview(draft: Path) -> None:
    draft = draft.resolve()
    if draft.name != "game.json" or draft.parent.parent.name != "revisions":
        return  # Existing standalone preview definitions remain supported.
    folder = private(draft.parent.parent.parent)
    checked_revision(draft.parent, load_intake(folder))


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
            print(
                save_revision(
                    args.folder, args.game, args.review, first=False, target_app=args.target_app
                )
            )
        elif args.command == "locate":
            print(locate(args.root, args.app, args.game))
        else:
            check_preview(args.draft)
    except (DraftError, DataError, OSError, ValueError, KeyError) as error:
        print(f"Worksheet draft: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
