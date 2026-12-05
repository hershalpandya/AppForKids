#!/usr/bin/env python3
"""Validate and approve a reviewed game revision and build a signed family APK."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree

from app_registry import PETITS_PAS, AppProfile, registry

REPO = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class ReleaseContext:
    app: AppProfile
    starter: Path
    approvals: Path
    digests: dict[int, str]


def context_for(app_id: str, starter: Path | None = None) -> ReleaseContext:
    app = registry().app(app_id)
    approvals = app.folder / "starter-approvals.json"
    if starter is not None:
        approvals = starter / "approvals.json"
    raw = read_json(app.folder / "vocabulary-digests.json")
    if not isinstance(raw, dict):
        raise ReleaseError("Expected vocabulary versions and approved digests")
    try:
        digests = {int(version): digest for version, digest in raw.items()}
    except (ValueError, TypeError) as error:
        raise ReleaseError("Invalid vocabulary version") from error
    if not digests or any(
        not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
        for value in digests.values()
    ):
        raise ReleaseError("Invalid vocabulary digests")
    return ReleaseContext(app, starter or app.assets / "games", approvals, digests)


ART_MANIFEST = REPO / "app/src/main/assets/art/manifest.json"
GAME_ID = r"[a-z0-9]+(?:-[a-z0-9]+)*"
SELECTOR = re.compile(rf"({GAME_ID})@([1-9][0-9]*)")
WORKSHEET_SYMBOLS = ("game", "mathematics", "language", "finish", "replay")
FEEDBACK_ROLES = {"correctFeedback", "retryFeedback"}


class ReleaseError(Exception):
    pass


def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ReleaseError(f"Duplicate JSON field {key!r}")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except (OSError, ValueError, ReleaseError) as error:
        raise ReleaseError(f"{path}: {error}") from error


def encoded(data: object) -> bytes:
    return (json.dumps(data, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")


def fields(
    value: Any,
    required: set[str],
    optional: set[str],
    location: object,
    *,
    unsupported_hint: str | None = None,
) -> None:
    if not isinstance(value, dict):
        raise ReleaseError(f"{location}: expected a JSON object")
    for key in sorted(required - value.keys()):
        raise ReleaseError(f"{location}: missing field {key!r}")
    for key in sorted(value.keys() - required - optional):
        message = f"{location}: unsupported field {key!r}"
        if unsupported_hint:
            message += f"; {unsupported_hint}"
        raise ReleaseError(message)


def nonempty(value: Any, location: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ReleaseError(f"{location}: expected nonempty text")
    try:
        value.encode("utf-8")
    except UnicodeError as error:
        raise ReleaseError(f"{location}: expected valid UTF-8 text") from error


def text_array(value: Any, location: object, minimum: int) -> None:
    if not isinstance(value, list) or len(value) < minimum:
        raise ReleaseError(f"{location}: expected an array with at least {minimum} entries")
    for index, item in enumerate(value, 1):
        nonempty(item, f"{location}[{index}]")


def verified_vocabulary(version: int, context: ReleaseContext) -> Path:
    path = context.app.assets / f"classification-v{version}.json"
    if hashlib.sha256(path.read_bytes()).hexdigest() != context.digests[version]:
        raise ReleaseError(
            f"{path.name} changed; retain version {version} and add a reviewed vocabulary version"
        )
    return path


CLASSIFICATION_STRINGS = {"subject_topics", "topic_separator", "subject_separator", "unclassified"}


def game_strings(context: ReleaseContext, names: set[str]) -> dict[str, str]:
    path = context.app.folder / "res/values/strings.xml"
    try:
        root = ElementTree.parse(path).getroot()
    except ElementTree.ParseError as error:
        raise ReleaseError(f"{path}: invalid Android strings") from error
    result = {}
    for item in root.findall("string"):
        name = item.get("name")
        if name is not None and name in names and item.text is not None:
            result[name] = re.sub(
                r"\\u([0-9a-fA-F]{4})", lambda match: chr(int(match[1], 16)), item.text.strip('"')
            )
    if set(result) != names:
        raise ReleaseError(f"{path}: missing classification strings")
    return result


def classification_labels(
    game: dict[str, Any], source: object, context: ReleaseContext | None = None
) -> str:
    context = context or context_for(PETITS_PAS)
    version = 1 if game["schemaVersion"] == 1 else game.get("vocabularyVersion")
    if type(version) is not int or version not in context.digests:
        known = ", ".join(str(number) for number in sorted(context.digests))
        raise ReleaseError(f"{source}: unsupported vocabularyVersion; expected one of {known}")
    vocabulary = read_json(verified_vocabulary(version, context))
    if game["schemaVersion"] == 1:
        classification = vocabulary["legacy"].get(f"{game['id']}@{game['revision']}", [])
    else:
        classification = game.get("classification")
        if not isinstance(classification, list) or not classification:
            raise ReleaseError(f"{source}: classification must contain at least one subject")
    labels, seen = [], set()
    strings = game_strings(context, CLASSIFICATION_STRINGS)
    for entry in classification:
        fields(entry, {"subject", "topics"}, set(), f"{source}: classification")
        subject = entry["subject"]
        if not isinstance(subject, str) or subject not in vocabulary["subjects"]:
            raise ReleaseError(f"{source}: unknown subject {subject!r}")
        if subject in seen:
            raise ReleaseError(f"{source}: duplicate subject {subject!r}")
        seen.add(subject)
        item = vocabulary["subjects"][subject]
        topics = entry["topics"]
        text_array(topics, f"{source}: topics for {subject}", 1)
        if len(set(topics)) != len(topics):
            raise ReleaseError(f"{source}: duplicate topic for {subject}")
        for topic in topics:
            if topic not in item["topics"]:
                raise ReleaseError(f"{source}: unknown or mismatched topic {topic!r} for {subject}")
        topic_labels = strings["topic_separator"].join(item["topics"][topic] for topic in topics)
        labels.append(
            strings["subject_topics"].replace("%1$s", item["label"]).replace("%2$s", topic_labels)
        )
    return strings["subject_separator"].join(labels) if labels else strings["unclassified"]


def validate_game(
    game: Any,
    source: object,
    context: ReleaseContext | None = None,
    *,
    approved_art: set[str] | None = None,
) -> dict[str, Any]:
    context = context or context_for(PETITS_PAS)
    visual_hint = "use visualRows for text or symbols"
    text_fields = {"title", "objective", "instructions", "workedExample"}
    version = game.get("schemaVersion") if isinstance(game, dict) else None
    if type(version) is not int or version not in (1, 2):
        raise ReleaseError(f"{source}: unsupported schemaVersion; expected 1 or 2")
    classification_fields = {"vocabularyVersion", "classification"} if version == 2 else set()
    fields(
        game,
        text_fields | classification_fields | {"schemaVersion", "id", "revision", "year", "type"},
        {"app", "completionMessage", "questions", "pairs"}
        | (
            {"presentation", "picture", "questionOrder", "pairVariations"}
            if version == 2
            else set()
        ),
        source,
        unsupported_hint=visual_hint,
    )
    if game.get("app", PETITS_PAS) != context.app.id:
        raise ReleaseError(f"{source}: game belongs to a different app or lacks app identity")
    classification_labels(game, source, context)
    if not isinstance(game["id"], str) or not re.fullmatch(GAME_ID, game["id"]):
        raise ReleaseError(
            f"{source}: id must use lowercase letters or digits separated by hyphens"
        )
    if game["id"] == "catalogue":
        raise ReleaseError(f"{source}: game id 'catalogue' is reserved")
    if type(game["revision"]) is not int or not 1 <= game["revision"] <= 2147483647:
        raise ReleaseError(f"{source}: revision must be a positive 32-bit integer")
    # Games and receipts without an app identity are French, so the year is a Petits Pas grade.
    grades = context.app.grades
    if game["year"] not in grades:
        raise ReleaseError(
            f"{source}: unsupported year {game['year']!r}; expected one of {', '.join(grades)}"
        )
    validate_content: Callable[[Any, object, str | None], None]
    if game["type"] == "tap-to-choose":
        required, unexpected = "questions", "pairs"
        validate_content = partial(validate_questions, approved_art=approved_art)
    elif game["type"] == "matching":
        required, unexpected, validate_content = "pairs", "questions", validate_pairs
    else:
        raise ReleaseError(
            f"{source}: unsupported game type {game['type']!r}; expected tap-to-choose or matching"
        )
    if required not in game:
        raise ReleaseError(f"{source}: missing field {required!r} for {game['type']}")
    if unexpected in game:
        raise ReleaseError(f"{source}: unsupported field {unexpected!r} for {game['type']}")
    for key in sorted(text_fields | ({"completionMessage"} & game.keys())):
        nonempty(game[key], f"{source}: {key}")
    game_id = game["id"] if version == 2 else None
    if "presentation" in game:
        validate_presentation(
            game["presentation"], {"completionMessage", "workedExample"}, game["id"], source
        )
    if "picture" in game:
        validate_picture(game["picture"], f"{source}.picture", approved_art)
    if "questionOrder" in game and (
        game["type"] != "tap-to-choose" or game["questionOrder"] not in ("fixed", "shuffled")
    ):
        raise ReleaseError(
            f"{source}.questionOrder: expected fixed or shuffled, for tap-to-choose only"
        )
    validate_content(game[required], source, game_id)
    if "pairVariations" in game:
        if game["type"] != "matching":
            raise ReleaseError(f"{source}.pairVariations: for matching games only")
        validate_pair_variations(game)
    return cast(dict[str, Any], game)


def validate_presentation(presentation: Any, roles: set[str], game_id: str, source: object) -> None:
    fields(presentation, set(), roles, f"{source}.presentation")
    for role, entry in presentation.items():
        location = f"{source}.presentation.{role}"
        fields(entry, set(), {"clip", "symbol"}, location)
        if not entry:
            raise ReleaseError(f"{location}: provide a clip or symbol")
        if "symbol" in entry and entry["symbol"] not in WORKSHEET_SYMBOLS:
            raise ReleaseError(f"{location}: unknown worksheet symbol {entry['symbol']!r}")
        if "clip" in entry:
            clip = entry["clip"]
            if not isinstance(clip, str) or not re.fullmatch(rf"game-{game_id}-{GAME_ID}", clip):
                raise ReleaseError(f"{location}: clip must start with game-{game_id}-")


def validate_questions(
    questions: Any, source: object, game_id: str | None, *, approved_art: set[str] | None = None
) -> None:
    if not isinstance(questions, list) or not questions:
        raise ReleaseError(f"{source}: questions must contain at least one question")

    question_fields = {
        "prompt",
        "visualRows",
        "choices",
        "answer",
        "correctFeedback",
        "retryFeedback",
    }
    for index, question in enumerate(questions, 1):
        location = f"{source}: question {index}"
        validate_question(question, location, game_id, question_fields, approved_art=approved_art)
        if "variations" in question:
            variations = question["variations"]
            if not isinstance(variations, list) or not 1 <= len(variations) <= 2:
                raise ReleaseError(f"{location}.variations: provide one or two variations")
            for number, variation in enumerate(variations, 1):
                validate_question(
                    variation,
                    f"{location}.variations[{number}]",
                    game_id,
                    question_fields,
                    False,
                    approved_art=approved_art,
                )
            forms = [question, *variations]
            shown = {json.dumps(question_content(form), sort_keys=True) for form in forms}
            if len(shown) != len(forms):
                raise ReleaseError(
                    f"{location}.variations: each form must show something different"
                    " (prompt, visuals or choices)"
                )
    validate_answer_positions(questions, source)
    validate_form_positions(questions, source)


def normalized_text(value: str) -> str:
    return unicodedata.normalize("NFC", value.strip())


def question_content(form: dict[str, Any]) -> dict[str, Any]:
    """The visible task before answering, independent of grading and choice order."""
    rows = []
    for row in form["visualRows"]:
        row = normalized_text(row)
        stars = row.replace(" ", "")
        rows.append(stars if stars and set(stars) == {"★"} else row)
    return {
        "prompt": normalized_text(form["prompt"]),
        "visualRows": rows,
        "cakeDiagrams": [
            (cake["shape"], cake["parts"], cake["highlighted"])
            for cake in form.get("cakeDiagrams", [])
        ],
        "picture": form.get("picture", {}).get("art"),
        "choices": sorted(normalized_text(choice) for choice in form["choices"]),
    }


def validate_form_positions(questions: list[Any], source: object) -> None:
    """A round asks one form per question, so no position may be right in every question."""
    if len(questions) < 3 or not any("variations" in question for question in questions):
        return
    common: set[int] | None = None
    for question in questions:
        forms = [question, *question.get("variations", [])]
        positions = {form["choices"].index(form["answer"]) for form in forms}
        common = positions if common is None else common & positions
    if common:
        raise ReleaseError(
            f"{source}: choice {min(common) + 1} can be the answer of every question in a round;"
            " move the answer in some forms so no position is available in every question"
        )


def validate_question(
    question: Any,
    location: str,
    game_id: str | None,
    question_fields: set[str],
    allow_variations: bool = True,
    *,
    approved_art: set[str] | None = None,
) -> None:
    optional = {"presentation", "cakeDiagrams", "picture"}
    if allow_variations:
        optional.add("variations")
    fields(
        question,
        question_fields,
        optional if game_id is not None else set(),
        location,
        unsupported_hint="use visualRows for text or symbols",
    )
    for key in ("prompt", "answer", "correctFeedback", "retryFeedback"):
        nonempty(question[key], f"{location}.{key}")
    text_array(question["visualRows"], f"{location}.visualRows", 0)
    if "cakeDiagrams" in question:
        validate_cake_diagrams(question["cakeDiagrams"], f"{location}.cakeDiagrams")
    if "picture" in question:
        validate_picture(question["picture"], f"{location}.picture", approved_art)
    text_array(question["choices"], f"{location}.choices", 2)
    choice_keys = {unicodedata.normalize("NFC", choice.strip()) for choice in question["choices"]}
    if len(choice_keys) != len(question["choices"]):
        raise ReleaseError(
            f"{location}.choices: use distinct choices after trimming whitespace and normalizing Unicode"
        )
    if question["answer"] not in question["choices"]:
        raise ReleaseError(f"{location}.answer: must match one of the choices exactly")
    if game_id is not None and "presentation" in question:
        choices = {f"choice-{i}" for i in range(1, len(question["choices"]) + 1)}
        validate_presentation(
            question["presentation"], {"prompt"} | FEEDBACK_ROLES | choices, game_id, location
        )


def validate_answer_positions(questions: list[Any], source: object) -> None:
    """A child learns to tap a fixed spot, so the answer must move between questions."""
    positions = {question["choices"].index(question["answer"]) for question in questions}
    if len(questions) >= 3 and len(positions) == 1:
        raise ReleaseError(
            f"{source}: every answer is choice {positions.pop() + 1}; vary where the answer sits"
        )


def validate_picture(picture: Any, location: str, approved_art: set[str] | None) -> None:
    """A picture names approved clay art bundled in the APK, with words for TalkBack."""
    fields(picture, {"art", "description"}, set(), location)
    art = picture["art"]
    if not isinstance(art, str) or not re.fullmatch(rf"{GAME_ID}/{GAME_ID}", art):
        raise ReleaseError(f"{location}.art: expected folder/name, such as planets/mars")
    approved = read_json(ART_MANIFEST) if approved_art is None else approved_art
    if f"{art}.webp" not in approved:
        raise ReleaseError(f"{location}.art: {art}.webp is not an approved picture")
    nonempty(picture["description"], f"{location}.description")


def validate_cake_diagrams(diagrams: Any, location: str) -> None:
    if not isinstance(diagrams, list) or not 1 <= len(diagrams) <= 3:
        raise ReleaseError(f"{location}: expected one to three cake diagrams")
    for index, diagram in enumerate(diagrams, 1):
        item = f"{location}[{index}]"
        fields(diagram, {"shape", "parts", "highlighted", "description"}, set(), item)
        if diagram["shape"] not in ("round", "square"):
            raise ReleaseError(f"{item}.shape: expected round or square")
        parts = diagram["parts"]
        if type(parts) is not int or parts not in (2, 4, 8):
            raise ReleaseError(f"{item}.parts: expected 2, 4 or 8")
        highlighted = diagram["highlighted"]
        if type(highlighted) is not int or not 0 <= highlighted <= parts:
            raise ReleaseError(f"{item}.highlighted: expected a count from 0 to {parts}")
        nonempty(diagram["description"], f"{item}.description")


def validate_pair_variations(game: dict[str, Any]) -> None:
    source = game.get("id", "game")
    sets = game["pairVariations"]
    if not isinstance(sets, list) or not 1 <= len(sets) <= 2:
        raise ReleaseError(f"{source}.pairVariations: provide one or two sets of pairs")
    for number, pairs in enumerate(sets, 1):
        location = f"{source}.pairVariations[{number}]"
        validate_pairs(pairs, location, game["id"])
        if len(pairs) != len(game["pairs"]):
            raise ReleaseError(f"{location}: provide as many pairs as the game's pairs")
    boards = [
        {(normalized_text(pair["left"]), normalized_text(pair["right"])) for pair in pairs}
        for pairs in boards_of(game)
    ]
    if any(boards[i] == boards[j] for i in range(len(boards)) for j in range(i)):
        raise ReleaseError(f"{source}.pairVariations: each set needs different pairs")


def boards_of(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    return [game["pairs"], *game["pairVariations"]]


def validate_pairs(pairs: Any, source: object, game_id: str | None) -> None:
    if not isinstance(pairs, list) or len(pairs) < 2:
        raise ReleaseError(f"{source}: pairs must contain at least two pairs")
    pair_fields = ("left", "right", "correctFeedback", "retryFeedback")
    columns: dict[str, set[str]] = {"left": set(), "right": set()}
    for index, pair in enumerate(pairs, 1):
        location = f"{source}: pair {index}"
        fields(pair, set(pair_fields), {"presentation"} if game_id is not None else set(), location)
        for key in pair_fields:
            nonempty(pair[key], f"{location}.{key}")
        for side, labels in columns.items():
            label = normalized_text(pair[side])
            if label in labels:
                raise ReleaseError(
                    f"{location}.{side}: use distinct labels in each matching column"
                )
            labels.add(label)
        if game_id is not None and "presentation" in pair:
            validate_presentation(
                pair["presentation"], {"left", "right"} | FEEDBACK_ROLES, game_id, location
            )


def starter_games(context: ReleaseContext) -> dict[str, dict[str, Any]]:
    catalogue = context.starter / "catalogue.json"
    data = read_json(catalogue)
    fields(data, {"games"}, set(), catalogue)
    if not isinstance(data["games"], list) or not data["games"]:
        raise ReleaseError(f"{catalogue}: games must list at least one game definition")

    games = {}
    approvals = read_json(context.approvals)
    if not isinstance(approvals, dict):
        raise ReleaseError(f"{context.approvals}: expected game IDs and their approval hashes")
    for name in data["games"]:
        if (
            not isinstance(name, str)
            or name == catalogue.name
            or not re.fullmatch(rf"{GAME_ID}\.json", name)
        ):
            raise ReleaseError(f"{catalogue}: invalid game asset name {name!r}")
        path = context.starter / name
        if not path.is_file():
            raise ReleaseError(f"{catalogue}: missing game asset {path}")
        game = validate_game(read_json(path), path, context)
        if game["id"] in games:
            raise ReleaseError(f"{catalogue}: duplicate game ID {game['id']!r}")
        if approvals.get(game["id"]) != receipt(game)["sha256"]:
            raise ReleaseError(
                f"{path}: restore the approved starter; approve changes as a separate revision"
            )
        games[game["id"]] = game
    for game_id in sorted(approvals.keys() - games.keys()):
        raise ReleaseError(f"{catalogue}: missing game asset for approved starter {game_id!r}")
    return games


def receipt(game: dict[str, Any]) -> dict[str, Any]:
    return {"sha256": hashlib.sha256(encoded(game)).hexdigest(), "game": game}


def publish_receipt(store: Path, identifier: str, approval: dict[str, Any]) -> None:
    store.mkdir(mode=0o700, parents=True, exist_ok=True)
    target = store / f"{identifier}.json"
    with tempfile.TemporaryDirectory(dir=store) as directory:
        temporary = Path(directory) / "approval.json"
        temporary.write_bytes(encoded(approval))
        try:
            os.link(temporary, target)
        except FileExistsError:
            if read_json(target) != approval:
                raise ReleaseError(
                    f"{identifier} already has an approval; increase the revision"
                ) from None


def release_games(
    store: Path | None,
    identifiers: list[str],
    context: ReleaseContext,
    snapshots: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    games = starter_games(context)
    selected = set()
    for identifier in identifiers:
        match = SELECTOR.fullmatch(identifier)
        if not match:
            raise ReleaseError(f"Invalid selection {identifier!r}; use game-id@revision")
        game_id, revision = match.groups()
        if game_id in selected:
            raise ReleaseError(f"Duplicate game ID {game_id!r}; select only one approved revision")
        selected.add(game_id)
        if store is None:
            raise ReleaseError("--store is required when choosing approved games")
        path = store / context.app.id / f"{identifier}.json"
        if not path.is_file() and context.app.id == PETITS_PAS:
            path = store / f"{identifier}.json"
        if not path.is_file():
            raise ReleaseError(f"{identifier} is not approved; missing approval asset {path}")
        data = read_json(path)
        frozen = None
        if isinstance(data, dict) and "snapshot" in data:
            from release_snapshot import verified_approval

            frozen = verified_approval(data, context)
            game = frozen["game"]
        else:
            if context.app.id != PETITS_PAS:
                raise ReleaseError(f"{path}: legacy approvals are only valid for Petits Pas")
            fields(data, {"sha256", "game"}, set(), path)
            game = validate_game(data["game"], path, context)
            if data != receipt(game) or "app" in game:
                raise ReleaseError(f"{path}: approval does not match its game")
        if game["id"] != game_id or str(game["revision"]) != revision:
            raise ReleaseError(f"{path}: approval does not match its game")
        if frozen is not None:
            if game_id in games and game["revision"] < games[game_id]["revision"]:
                raise ReleaseError(f"{path}: approved revision is older than its bundled starter")
            if snapshots is not None:
                snapshots.append(frozen)
            games[game_id] = game
            continue
        # A saved release selection can still list an approval already shipped in the catalogue.
        if game_id in games and game["revision"] <= games[game_id]["revision"]:
            continue
        games[game_id] = game
    return games


def package_catalogue(
    output: Path,
    selection: Path | None,
    context: ReleaseContext,
    *,
    with_media: bool = False,
) -> None:
    store, identifiers = None, []
    if selection:
        manifest = read_json(selection)
        fields(manifest, {"store", "games"}, {"app"}, selection)
        if manifest.get("app", PETITS_PAS) != context.app.id:
            raise ReleaseError(f"{selection}: release selection belongs to a different app")
        identifiers = manifest["games"]
        text_array(identifiers, f"{selection}: games", 0)
        store_value = manifest["store"]
        if store_value is not None or identifiers:
            nonempty(store_value, f"{selection}: store")
            store = Path(store_value)
    snapshots: list[dict[str, Any]] = []
    games = release_games(store, identifiers, context, snapshots)

    output.mkdir(parents=True, exist_ok=True)
    for version in context.digests:
        vocabulary = verified_vocabulary(version, context)
        shutil.copyfile(vocabulary, output / vocabulary.name)
    assets = output / "games"
    assets.mkdir(parents=True, exist_ok=True)
    filenames = [f"{game_id}.json" for game_id in games]
    for obsolete in assets.glob("*.json"):
        if obsolete.name != "catalogue.json" and obsolete.name not in filenames:
            obsolete.unlink()
    for game_id, game in games.items():
        (assets / f"{game_id}.json").write_bytes(encoded(game))
    (assets / "catalogue.json").write_bytes(encoded({"games": filenames}))
    if with_media or snapshots:
        from release_snapshot import stage_media

        stage_media(output, context, snapshots)


def inspect_apk(apk: Path, sdk_tools: Path) -> tuple[str, int, list[str]]:
    signature = subprocess.run(
        [sdk_tools / "apksigner", "verify", "--print-certs", apk],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    certificates = re.findall(r"^Signer #\d+ certificate SHA-256 digest: (\w+)$", signature, re.M)
    manifest = subprocess.run(
        [sdk_tools / "aapt", "dump", "badging", apk],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    identity = re.search(r"^package: name='([^']+)' versionCode='(\d+)'", manifest, re.M)
    if not certificates or not identity:
        raise ReleaseError(f"{apk}: could not read the signed APK identity and version")
    return identity[1], int(identity[2]), certificates


def build_apk(args: argparse.Namespace, context: ReleaseContext) -> None:
    if args.game and args.store is None:
        raise ReleaseError("--store is required when choosing approved games")
    snapshots: list[dict[str, Any]] = []
    release_games(args.store, args.game, context, snapshots)
    if not 1 <= args.version_code <= 2100000000:
        raise ReleaseError("--version-code must be between 1 and 2100000000")
    if args.output.suffix != ".apk":
        raise ReleaseError("--output must end in .apk")

    for key in (
        "APPFORKIDS_KEYSTORE",
        "APPFORKIDS_KEY_ALIAS",
        "APPFORKIDS_STORE_PASSWORD",
        "APPFORKIDS_KEY_PASSWORD",
    ):
        if not os.environ.get(key):
            raise ReleaseError(f"Set {key} to configure release signing; see the README")
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT")
    if not sdk:
        raise ReleaseError("Set ANDROID_HOME to the Android SDK; see the README")
    sdk_tools = Path(sdk) / "build-tools/35.0.0"
    previous_certificates = None
    if args.previous_apk:
        previous_package, previous_version, previous_certificates = inspect_apk(
            args.previous_apk.resolve(), sdk_tools
        )
        if previous_package != context.app.application_id or args.version_code <= previous_version:
            raise ReleaseError(
                f"Use a previous {context.app.application_id} APK and a version code higher than {previous_version}"
            )

    with tempfile.TemporaryDirectory(prefix="appforkids-release-") as directory:
        work = Path(directory)
        manifest = work / "selection.json"
        manifest.write_bytes(
            encoded(
                {
                    "app": context.app.id,
                    "store": str(args.store.resolve()) if args.store else None,
                    "games": args.game,
                }
            )
        )
        build = work / "build"
        subprocess.run(
            [
                REPO / "gradlew",
                f":app:assemble{context.app.gradle_variant('release')}",
                f"-PappforkidsReleaseSelection={manifest}",
                f"-PappforkidsReleaseBuildDir={build}",
                f"-PappforkidsVersionCode={args.version_code}",
            ],
            cwd=REPO,
            check=True,
        )
        apk = context.app.apk(build, "release")
        package, version, certificates = inspect_apk(apk, sdk_tools)
        if package != context.app.application_id or version != args.version_code:
            raise ReleaseError(f"{apk}: unexpected APK identity {package!r} or version {version}")
        if previous_certificates is not None and certificates != previous_certificates:
            raise ReleaseError("The update was signed with a different key from the previous APK")
        from zipfile import ZipFile

        from release_snapshot import fingerprint, verify_preview_apk

        with ZipFile(apk) as archive:
            for payload in snapshots:
                snapshot = {"sha256": fingerprint(payload), "snapshot": payload}
                verify_preview_apk(snapshot, context, apk, aapt2=sdk_tools / "aapt2")
                game = payload["game"]
                if archive.read(f"assets/games/{game['id']}.json") != encoded(game):
                    raise ReleaseError(f"{apk}: packaged game differs from approved snapshot")
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=args.output.parent) as publication:
            temporary = Path(publication) / "release.apk"
            shutil.copyfile(apk, temporary)
            temporary.replace(args.output)
    print(f"Built signed {context.app.application_id} version {args.version_code}: {args.output}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("validate", help="check a draft before preview")
    validation.add_argument("--app", default=PETITS_PAS, help="registered app ID")
    validation.add_argument("draft", type=Path)
    approval = commands.add_parser("approve", help="approve the reviewed draft")
    approval.add_argument("--app", default=PETITS_PAS, help="registered app ID")
    approval.add_argument("--store", required=True, type=Path)
    approval.add_argument("--fingerprint", help="fingerprint printed when the preview opened")
    approval.add_argument("draft", type=Path, help="opened preview receipt")
    release = commands.add_parser("build", help="build a signed APK from selected approvals")
    release.add_argument("--app", default=PETITS_PAS, help="registered app ID")
    release.add_argument("--store", type=Path)
    release.add_argument("--game", action="append", default=[], metavar="ID@REVISION")
    release.add_argument("--version-code", required=True, type=int)
    release.add_argument("--output", required=True, type=Path)
    release.add_argument(
        "--previous-apk", type=Path, help="verify an update against this signed APK"
    )
    package = commands.add_parser("package-catalogue", help="stage the game assets for Gradle")
    package.add_argument("output", type=Path)
    package.add_argument("--selection", type=Path)
    package.add_argument("--with-media", action="store_true")
    package.add_argument("--app", default=PETITS_PAS, help="registered app ID")
    args = parser.parse_args()
    try:
        starter = (
            REPO / "tests/fixtures/starter-catalogue"
            if os.environ.get("APPFORKIDS_TEST_STARTERS") == "1"
            else None
        )
        app = registry().app(args.app)
        context = context_for(app.id, starter if app.id == PETITS_PAS else None)

        if args.command == "validate":
            game = validate_game(read_json(args.draft), args.draft, context)
            print(
                f"Validated {game['id']}@{game['revision']} — {classification_labels(game, args.draft, context)}"
            )
        elif args.command == "approve":
            from release_snapshot import approve_opened

            approve_opened(args.store, args.draft, args.fingerprint, context)
        elif args.command == "build":
            build_apk(args, context)
        else:
            package_catalogue(args.output, args.selection, context, with_media=args.with_media)
    except (OSError, ValueError, ReleaseError, subprocess.CalledProcessError) as error:
        print(f"Release stopped: {error}", file=sys.stderr)
        if isinstance(error, subprocess.CalledProcessError) and error.stderr:
            print(error.stderr, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.modules["release"] = sys.modules[__name__]
    sys.exit(main())
