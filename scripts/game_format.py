"""The portable game definition: what a worksheet game may contain and how it is classified.

`validate_game` is the one check every game passes, whether it is a private draft, a frozen
preview, an approval or a starter in a release. It checks a game against its own app through an
`AppVocabulary`: the app's grades, its frozen classification vocabularies and the strings that
render them. Every failure is a `GameError` naming the source and field.
"""

import hashlib
import json
import re
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any, cast
from xml.etree import ElementTree

from app_registry import PETITS_PAS, AppProfile, registry
from jsonio import DataError, fields, nonempty, read_json, text_array

REPO = Path(__file__).resolve().parents[1]
ART_MANIFEST = REPO / "app/src/main/assets/art/manifest.json"

GAME_ID = r"[a-z0-9]+(?:-[a-z0-9]+)*"

WORKSHEET_SYMBOLS = ("game", "mathematics", "language", "finish", "replay")

FEEDBACK_ROLES = {"correctFeedback", "retryFeedback"}

CLASSIFICATION_STRINGS = {"subject_topics", "topic_separator", "subject_separator", "unclassified"}


class GameError(DataError):
    """A game definition that does not fit the format or its app."""


@dataclass(frozen=True)
class AppVocabulary:
    """An app's grades, approved classification vocabularies and the strings that label them."""

    app: AppProfile
    digests: dict[int, str]

    @classmethod
    def for_app(cls, app_id: str) -> AppVocabulary:
        app = registry().app(app_id)
        raw = read_json(app.folder / "vocabulary-digests.json")
        if not isinstance(raw, dict):
            raise GameError("Expected vocabulary versions and approved digests")
        try:
            digests = {int(version): digest for version, digest in raw.items()}
        except (ValueError, TypeError) as error:
            raise GameError("Invalid vocabulary version") from error
        if not digests or any(
            not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value)
            for value in digests.values()
        ):
            raise GameError("Invalid vocabulary digests")
        return cls(app, digests)

    def verified(self, version: int) -> Path:
        """The vocabulary file of this version, refused when its bytes changed after approval."""
        path = self.app.assets / f"classification-v{version}.json"
        if hashlib.sha256(path.read_bytes()).hexdigest() != self.digests[version]:
            raise GameError(
                f"{path.name} changed; retain version {version} and add a reviewed vocabulary version"
            )
        return path

    def strings(self, names: set[str]) -> dict[str, str]:
        """These Android strings of the app, as the app shows them."""
        path = self.app.folder / "res/values/strings.xml"
        try:
            root = ElementTree.parse(path).getroot()
        except ElementTree.ParseError as error:
            raise GameError(f"{path}: invalid Android strings") from error
        result = {}
        for item in root.findall("string"):
            name = item.get("name")
            if name is not None and name in names and item.text is not None:
                result[name] = re.sub(
                    r"\\u([0-9a-fA-F]{4})",
                    lambda match: chr(int(match[1], 16)),
                    item.text.strip('"'),
                )
        if set(result) != names:
            raise GameError(f"{path}: missing classification strings")
        return result


def classification_labels(
    game: dict[str, Any], source: object, vocabulary: AppVocabulary | None = None
) -> str:
    vocabulary = vocabulary or AppVocabulary.for_app(PETITS_PAS)
    version = 1 if game["schemaVersion"] == 1 else game.get("vocabularyVersion")
    if type(version) is not int or version not in vocabulary.digests:
        known = ", ".join(str(number) for number in sorted(vocabulary.digests))
        raise GameError(f"{source}: unsupported vocabularyVersion; expected one of {known}")
    approved = read_json(vocabulary.verified(version))
    if game["schemaVersion"] == 1:
        classification = approved["legacy"].get(f"{game['id']}@{game['revision']}", [])
    else:
        classification = game.get("classification")
        if not isinstance(classification, list) or not classification:
            raise GameError(f"{source}: classification must contain at least one subject")
    labels, seen = [], set()
    strings = vocabulary.strings(CLASSIFICATION_STRINGS)
    for entry in classification:
        fields(entry, {"subject", "topics"}, set(), f"{source}: classification")
        subject = entry["subject"]
        if not isinstance(subject, str) or subject not in approved["subjects"]:
            raise GameError(f"{source}: unknown subject {subject!r}")
        if subject in seen:
            raise GameError(f"{source}: duplicate subject {subject!r}")
        seen.add(subject)
        item = approved["subjects"][subject]
        topics = entry["topics"]
        text_array(topics, f"{source}: topics for {subject}", 1)
        if len(set(topics)) != len(topics):
            raise GameError(f"{source}: duplicate topic for {subject}")
        for topic in topics:
            if topic not in item["topics"]:
                raise GameError(f"{source}: unknown or mismatched topic {topic!r} for {subject}")
        topic_labels = strings["topic_separator"].join(item["topics"][topic] for topic in topics)
        labels.append(
            strings["subject_topics"].replace("%1$s", item["label"]).replace("%2$s", topic_labels)
        )
    return strings["subject_separator"].join(labels) if labels else strings["unclassified"]


def validate_game(
    game: Any,
    source: object,
    vocabulary: AppVocabulary | None = None,
    *,
    approved_art: set[str] | None = None,
) -> dict[str, Any]:
    vocabulary = vocabulary or AppVocabulary.for_app(PETITS_PAS)
    visual_hint = "use visualRows for text or symbols"
    text_fields = {"title", "objective", "instructions", "workedExample"}
    version = game.get("schemaVersion") if isinstance(game, dict) else None
    if type(version) is not int or version not in (1, 2):
        raise GameError(f"{source}: unsupported schemaVersion; expected 1 or 2")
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
    if game.get("app", PETITS_PAS) != vocabulary.app.id:
        raise GameError(f"{source}: game belongs to a different app or lacks app identity")
    classification_labels(game, source, vocabulary)
    if not isinstance(game["id"], str) or not re.fullmatch(GAME_ID, game["id"]):
        raise GameError(f"{source}: id must use lowercase letters or digits separated by hyphens")
    if game["id"] == "catalogue":
        raise GameError(f"{source}: game id 'catalogue' is reserved")
    if type(game["revision"]) is not int or not 1 <= game["revision"] <= 2147483647:
        raise GameError(f"{source}: revision must be a positive 32-bit integer")
    # Games and receipts without an app identity are French, so the year is a Petits Pas grade.
    grades = vocabulary.app.grades
    if game["year"] not in grades:
        raise GameError(
            f"{source}: unsupported year {game['year']!r}; expected one of {', '.join(grades)}"
        )
    validate_content: Callable[[Any, object, str | None], None]
    if game["type"] == "tap-to-choose":
        required, unexpected = "questions", "pairs"
        validate_content = partial(validate_questions, approved_art=approved_art)
    elif game["type"] == "matching":
        required, unexpected, validate_content = "pairs", "questions", validate_pairs
    else:
        raise GameError(
            f"{source}: unsupported game type {game['type']!r}; expected tap-to-choose or matching"
        )
    if required not in game:
        raise GameError(f"{source}: missing field {required!r} for {game['type']}")
    if unexpected in game:
        raise GameError(f"{source}: unsupported field {unexpected!r} for {game['type']}")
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
        raise GameError(
            f"{source}.questionOrder: expected fixed or shuffled, for tap-to-choose only"
        )
    validate_content(game[required], source, game_id)
    if "pairVariations" in game:
        if game["type"] != "matching":
            raise GameError(f"{source}.pairVariations: for matching games only")
        validate_pair_variations(game)
    return cast(dict[str, Any], game)


def validate_presentation(presentation: Any, roles: set[str], game_id: str, source: object) -> None:
    fields(presentation, set(), roles, f"{source}.presentation")
    for role, entry in presentation.items():
        location = f"{source}.presentation.{role}"
        fields(entry, set(), {"clip", "symbol"}, location)
        if not entry:
            raise GameError(f"{location}: provide a clip or symbol")
        if "symbol" in entry and entry["symbol"] not in WORKSHEET_SYMBOLS:
            raise GameError(f"{location}: unknown worksheet symbol {entry['symbol']!r}")
        if "clip" in entry:
            clip = entry["clip"]
            if not isinstance(clip, str) or not re.fullmatch(rf"game-{game_id}-{GAME_ID}", clip):
                raise GameError(f"{location}: clip must start with game-{game_id}-")


def validate_questions(
    questions: Any, source: object, game_id: str | None, *, approved_art: set[str] | None = None
) -> None:
    if not isinstance(questions, list) or not questions:
        raise GameError(f"{source}: questions must contain at least one question")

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
                raise GameError(f"{location}.variations: provide one or two variations")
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
                raise GameError(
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
        raise GameError(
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
        raise GameError(
            f"{location}.choices: use distinct choices after trimming whitespace and normalizing Unicode"
        )
    if question["answer"] not in question["choices"]:
        raise GameError(f"{location}.answer: must match one of the choices exactly")
    if game_id is not None and "presentation" in question:
        choices = {f"choice-{i}" for i in range(1, len(question["choices"]) + 1)}
        validate_presentation(
            question["presentation"], {"prompt"} | FEEDBACK_ROLES | choices, game_id, location
        )


def validate_answer_positions(questions: list[Any], source: object) -> None:
    """A child learns to tap a fixed spot, so the answer must move between questions."""
    positions = {question["choices"].index(question["answer"]) for question in questions}
    if len(questions) >= 3 and len(positions) == 1:
        raise GameError(
            f"{source}: every answer is choice {positions.pop() + 1}; vary where the answer sits"
        )


def validate_picture(picture: Any, location: str, approved_art: set[str] | None) -> None:
    """A picture names approved clay art bundled in the APK, with words for TalkBack."""
    fields(picture, {"art", "description"}, set(), location)
    art = picture["art"]
    if not isinstance(art, str) or not re.fullmatch(rf"{GAME_ID}/{GAME_ID}", art):
        raise GameError(f"{location}.art: expected folder/name, such as planets/mars")
    approved = read_json(ART_MANIFEST) if approved_art is None else approved_art
    if f"{art}.webp" not in approved:
        raise GameError(f"{location}.art: {art}.webp is not an approved picture")
    nonempty(picture["description"], f"{location}.description")


def validate_cake_diagrams(diagrams: Any, location: str) -> None:
    if not isinstance(diagrams, list) or not 1 <= len(diagrams) <= 3:
        raise GameError(f"{location}: expected one to three cake diagrams")
    for index, diagram in enumerate(diagrams, 1):
        item = f"{location}[{index}]"
        fields(diagram, {"shape", "parts", "highlighted", "description"}, set(), item)
        if diagram["shape"] not in ("round", "square"):
            raise GameError(f"{item}.shape: expected round or square")
        parts = diagram["parts"]
        if type(parts) is not int or parts not in (2, 4, 8):
            raise GameError(f"{item}.parts: expected 2, 4 or 8")
        highlighted = diagram["highlighted"]
        if type(highlighted) is not int or not 0 <= highlighted <= parts:
            raise GameError(f"{item}.highlighted: expected a count from 0 to {parts}")
        nonempty(diagram["description"], f"{item}.description")


def validate_pair_variations(game: dict[str, Any]) -> None:
    source = game.get("id", "game")
    sets = game["pairVariations"]
    if not isinstance(sets, list) or not 1 <= len(sets) <= 2:
        raise GameError(f"{source}.pairVariations: provide one or two sets of pairs")
    for number, pairs in enumerate(sets, 1):
        location = f"{source}.pairVariations[{number}]"
        validate_pairs(pairs, location, game["id"])
        if len(pairs) != len(game["pairs"]):
            raise GameError(f"{location}: provide as many pairs as the game's pairs")
    boards = [
        {(normalized_text(pair["left"]), normalized_text(pair["right"])) for pair in pairs}
        for pairs in boards_of(game)
    ]
    if any(boards[i] == boards[j] for i in range(len(boards)) for j in range(i)):
        raise GameError(f"{source}.pairVariations: each set needs different pairs")


def boards_of(game: dict[str, Any]) -> list[list[dict[str, Any]]]:
    return [game["pairs"], *game["pairVariations"]]


def validate_pairs(pairs: Any, source: object, game_id: str | None) -> None:
    if not isinstance(pairs, list) or len(pairs) < 2:
        raise GameError(f"{source}: pairs must contain at least two pairs")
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
                raise GameError(f"{location}.{side}: use distinct labels in each matching column")
            labels.add(label)
        if game_id is not None and "presentation" in pair:
            validate_presentation(
                pair["presentation"], {"left", "right"} | FEEDBACK_ROLES, game_id, location
            )
