#!/usr/bin/env python3
"""Check private, revision-bound review evidence before an app's worksheet preview."""

import argparse
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import typography
from app_registry import PETITS_PAS, AppProfile, registry
from game_format import AppVocabulary, validate_game
from jsonio import DataError, encoded, fields, nonempty, read_json
from release_snapshot import capture, opened, verify_preview_apk
from worksheet_drafts import DraftError, check_preview, private

REPO = Path(__file__).resolve().parents[1]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def drafting_app(app_id: str) -> AppProfile:
    """An app whose worksheet drafts can be reviewed and previewed."""
    app = registry().app(app_id)
    if not app.draft_grades:
        raise DraftError(f"Worksheet drafts are not yet available for {app.name}.")
    return app


def app_of(game: Any) -> str:
    """The app a draft belongs to; a draft without app identity is a Petits Pas game."""
    return game.get("app", PETITS_PAS) if isinstance(game, dict) else PETITS_PAS


def asset_inputs(game: Any) -> dict[str, str]:
    """Resolve referenced art and audio against assets packaged for this app."""
    app = registry().app(app_of(game))
    assets: dict[str, str] = {}
    audio_manifest = read_json(app.assets / "audio/manifest.json")
    art_manifest = read_json(REPO / "app/src/main/assets/art/manifest.json")
    version = 1 if game["schemaVersion"] == 1 else game["vocabularyVersion"]
    vocabulary = app.assets / f"classification-v{version}.json"
    assets[vocabulary.name] = sha(vocabulary)

    def visit(value: Any) -> None:
        if isinstance(value, list):
            for item in value:
                visit(item)
        elif isinstance(value, dict):
            for role, entry in value.get("presentation", {}).items():
                if "clip" not in entry:
                    continue
                clip = audio_manifest.get("clips", {}).get(entry["clip"], {})
                text = (
                    value["choices"][int(role[7:]) - 1]
                    if role.startswith("choice-")
                    else value.get(role)
                )
                approval = clip.get("approval", {})
                path = app.assets / "audio" / f"{entry['clip']}.mp3"
                if (
                    clip.get("text") != text
                    or approval.get("text") != text
                    or approval.get("settings") != clip.get("settings")
                    or not path.is_file()
                    or approval.get("sha256") != sha(path)
                ):
                    raise DraftError(
                        f"Audio does not match approved text and recording: {entry['clip']}"
                    )
            if "art" in value:
                key = value["art"] + ".webp"
                path = REPO / "app/src/main/assets/art" / key
                if (
                    key not in art_manifest
                    or not path.is_file()
                    or art_manifest[key].get("sha256") != sha(path)
                ):
                    raise DraftError(f"Missing approved shared art: {key}")
                assets[f"art/{key}"] = sha(path)
            if "clip" in value:
                key = value["clip"]
                path = app.assets / "audio" / f"{key}.mp3"
                clips = audio_manifest.get("clips", {})
                if key not in clips or not path.is_file():
                    raise DraftError(f"Missing app audio: {key}")
                assets[f"audio/{key}.mp3"] = sha(path)
            for item in value.values():
                visit(item)

    visit(game)
    if "app" in game:
        payload = capture(game, AppVocabulary.for_app(game["app"]))["snapshot"]
        for name, value in payload["assets"].items():
            if value is not None:
                assets[name] = hashlib.sha256(base64.b64decode(value)).hexdigest()
    return dict(sorted(assets.items()))


def prepare(draft: Path, evidence: Path, app: str = PETITS_PAS) -> None:
    drafting_app(app)
    private(evidence)
    game = validate_game(read_json(draft), draft, AppVocabulary.for_app(app))
    assets = asset_inputs(game)
    lenses = ["answers", "gradeFit", "regionalWording", "language"]
    if any(key.startswith("audio/") for key in assets):
        lenses.append("pronunciation")
    template = {
        "app": app,
        "game": game["id"],
        "revision": game["revision"],
        "grade": game["year"],
        "draftSha256": sha(draft),
        "assets": assets,
        "reviews": {lens: {"reviewer": "", "notes": ""} for lens in lenses},
        "findings": [],
    }
    with evidence.open("x", encoding="utf-8") as output:
        json.dump(template, output, ensure_ascii=False, indent=2)
        output.write("\n")


def check(draft: Path, evidence: Path, app: str, apk: Path | None = None) -> None:
    profile = drafting_app(app)
    check_preview(draft)
    game = validate_game(read_json(draft), draft, AppVocabulary.for_app(app))
    if game["year"] not in profile.draft_grades:
        raise DraftError("Draft grade is not enabled for this app.")
    problem = typography.failure(profile, game)
    if problem:
        raise DraftError(problem)
    private(evidence)
    review = read_json(evidence)
    fields(
        review,
        {"app", "game", "revision", "grade", "draftSha256", "assets", "reviews", "findings"},
        set(),
        evidence,
    )
    if (
        review["app"],
        review["game"],
        review["revision"],
        review["grade"],
        review["draftSha256"],
    ) != (app, game["id"], game["revision"], game["year"], sha(draft)):
        raise DraftError("Review evidence does not match this app and exact draft revision.")
    assets = asset_inputs(game)
    if review["assets"] != assets:
        raise DraftError("Review evidence does not match the current referenced assets.")
    if apk is not None:
        with ZipFile(apk) as archive:
            for name, expected in assets.items():
                try:
                    actual = hashlib.sha256(archive.read(f"assets/{name}")).hexdigest()
                except KeyError as error:
                    raise DraftError(f"Installed preview is missing {name}; rebuild it.") from error
                if actual != expected:
                    raise DraftError(f"Installed preview has outdated {name}; rebuild it.")
    required = {"answers", "gradeFit", "regionalWording", "language"}
    if any(key.startswith("audio/") for key in assets):
        required.add("pronunciation")
    reviews = review["reviews"]
    if not isinstance(reviews, dict) or set(reviews) != required:
        raise DraftError("Review evidence must cover: " + ", ".join(sorted(required)))
    for lens, entry in reviews.items():
        fields(entry, {"reviewer", "notes"}, set(), lens)
        nonempty(entry["reviewer"], f"{lens}.reviewer")
        nonempty(entry["notes"], f"{lens}.notes")
    if not isinstance(review["findings"], list):
        raise DraftError("Review findings must be an array.")
    for finding in review["findings"]:
        fields(finding, {"description", "severity", "disposition"}, set(), "finding")
        nonempty(finding["description"], "finding.description")
        if finding["severity"] not in ("blocking", "preference") or finding["disposition"] not in (
            "fixed",
            "declined",
            "unresolved",
        ):
            raise DraftError("Invalid finding severity or disposition.")
        if finding["severity"] == "blocking" and finding["disposition"] != "fixed":
            raise DraftError(
                "Resolve every finding that could misteach or break play before preview."
            )
    print(f"Reviewed {game['id']}@{game['revision']} for {profile.name}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app", default=PETITS_PAS)
    parser.add_argument(
        "--prepare", action="store_true", help="write an uncompleted private review template"
    )
    parser.add_argument("--review", type=Path, required=True)
    parser.add_argument("--apk", type=Path, help="also verify assets in the installed APK")
    parser.add_argument("--aapt2", type=Path, help="check the installed APK classification strings")
    parser.add_argument("--freeze", type=Path, help="write the verified preview snapshot")
    parser.add_argument("--game-output", type=Path, help="write the game to load on the device")
    parser.add_argument("draft", type=Path)
    args = parser.parse_args()
    try:
        if args.prepare:
            prepare(args.draft, args.review, args.app)
        else:
            check(args.draft, args.review, args.app, args.apk)
            if args.freeze:
                if args.apk is None or args.game_output is None or args.aapt2 is None:
                    raise DraftError(
                        "Freezing requires the installed APK, aapt2 and a game output path"
                    )
                vocabulary = AppVocabulary.for_app(args.app)
                evidence = read_json(args.review)
                draft_bytes = args.draft.read_bytes()
                if hashlib.sha256(draft_bytes).hexdigest() != evidence["draftSha256"]:
                    raise DraftError("Draft changed during preview preparation")
                snapshot = capture(json.loads(draft_bytes), vocabulary)
                payload = opened(snapshot, vocabulary)
                hashes = {
                    name: hashlib.sha256(base64.b64decode(value)).hexdigest()
                    for name, value in payload["assets"].items()
                    if value is not None
                }
                if hashes != evidence["assets"]:
                    raise DraftError("Referenced assets changed during preview preparation")
                verify_preview_apk(snapshot, vocabulary, args.apk, aapt2=args.aapt2)
                args.game_output.write_bytes(encoded(payload["game"]))
                args.freeze.write_bytes(encoded(snapshot))
    except (
        DraftError,
        DataError,
        OSError,
        ValueError,
        KeyError,
        TypeError,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Preview review: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
