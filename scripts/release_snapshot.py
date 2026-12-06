"""Capture the game-specific data that a parent sees or hears in a preview.

This module does not publish an approval. A caller must first verify review evidence and
that the preview APK contains the captured assets, then open the captured game itself.
"""

import base64
import binascii
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

from app_registry import AppProfile
from game_format import CLASSIFICATION_STRINGS, AppVocabulary, classification_labels, validate_game
from jsonio import DataError, encoded, read_json

ART = Path(__file__).resolve().parents[1] / "app/src/main/assets/art"
ASSET_PATH = re.compile(
    r"art/[a-z0-9-]+/[a-z0-9-]+\.webp|audio/[a-z0-9-]+\.mp3|classification-v[1-9][0-9]*\.json"
)


def _named_references(value: Any, clips: set[str], art: set[str]) -> None:
    if isinstance(value, list):
        for item in value:
            _named_references(item, clips, art)
    elif isinstance(value, dict):
        if "clip" in value:
            clips.add(value["clip"])
        if "art" in value:
            art.add(value["art"] + ".webp")
        for row in value.get("visualRows", []):
            symbols = row.replace(" ", "")
            if symbols and set(symbols) == {"★"}:
                art.add("argile/star.webp")
        for item in value.values():
            _named_references(item, clips, art)


def fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(encoded(payload)).hexdigest()


def capture(game: dict[str, Any], vocabulary: AppVocabulary) -> dict[str, Any]:
    """Produce canonical, self-contained bytes for a validated game and its assets."""
    game = validate_game(json.loads(encoded(game)), "preview snapshot", vocabulary)
    if "completionMessage" not in game:
        key = "completion_pairs" if game["type"] == "matching" else "completion_questions"
        game["completionMessage"] = vocabulary.strings({key})[key]
    game_id = game["id"]
    clips = {f"game-{game_id}-{part}" for part in ("title", "instructions")}
    if "clip" not in game.get("presentation", {}).get("workedExample", {}):
        clips.add(f"game-{game_id}-worked-example")
    # Retry clips are addressed by position for both question and matching games.
    count = max(len(game.get("questions", [])), len(game.get("pairs", [])))
    clips.update(f"game-{game_id}-retry-{index}" for index in range(1, count + 1))
    art = {f"games/{game_id}.webp"}
    _named_references(game, clips, art)
    audio_dir = vocabulary.app.assets / "audio"
    manifest = read_json(audio_dir / "manifest.json")
    audio = manifest.get("clips", {})
    art_manifest = read_json(ART / "manifest.json")
    assets: dict[str, str | None] = {}
    entries: dict[str, Any] = {}
    version = 1 if game["schemaVersion"] == 1 else game["vocabularyVersion"]
    vocabulary_file = vocabulary.verified(version)
    assets[vocabulary_file.name] = base64.b64encode(vocabulary_file.read_bytes()).decode("ascii")
    for key in sorted(clips):
        path = audio_dir / f"{key}.mp3"
        name = f"audio/{key}.mp3"
        entry = audio.get(key)
        if entry is None and not path.exists():
            assets[name] = None
            continue
        if not isinstance(entry, dict) or not path.is_file():
            raise DataError(f"Incomplete referenced audio: {key}")
        data = path.read_bytes()
        approval = entry.get("approval", {})
        if approval.get("sha256") != hashlib.sha256(data).hexdigest():
            raise DataError(f"Unapproved referenced audio: {key}")
        entries[key] = entry
        assets[name] = base64.b64encode(data).decode("ascii")
    for key in sorted(art):
        path = ART / key
        name = f"art/{key}"
        entry = art_manifest.get(key)
        if entry is None and not path.exists() and key == f"games/{game_id}.webp":
            assets[name] = None
            continue
        if not isinstance(entry, dict) or not path.is_file():
            raise DataError(f"Missing approved art: {key}")
        data = path.read_bytes()
        if entry.get("sha256") != hashlib.sha256(data).hexdigest():
            raise DataError(f"Unapproved referenced art: {key}")
        assets[name] = base64.b64encode(data).decode("ascii")
    payload = {
        "app": vocabulary.app.id,
        "game": game,
        "classification": classification_labels(game, game_id, vocabulary),
        "assets": assets,
        "audioEntries": entries,
    }
    return {"sha256": fingerprint(payload), "snapshot": payload}


def verify(snapshot: Any, app: str) -> dict[str, Any]:
    """Reject wrong-app, malformed or changed snapshots before they are used."""
    if not isinstance(snapshot, dict) or set(snapshot) != {"sha256", "snapshot"}:
        raise DataError("Invalid preview snapshot")
    payload = snapshot["snapshot"]
    if not isinstance(payload, dict) or set(payload) != {
        "app",
        "game",
        "classification",
        "assets",
        "audioEntries",
    }:
        raise DataError("Invalid preview snapshot content")
    if payload["app"] != app:
        raise DataError("Preview snapshot belongs to a different app")
    if snapshot["sha256"] != fingerprint(payload):
        raise DataError("Preview snapshot fingerprint does not match")
    assets, audio = payload["assets"], payload["audioEntries"]
    if not isinstance(payload["game"], dict) or not isinstance(payload["classification"], str):
        raise DataError("Invalid snapshot game or classification")
    if not isinstance(assets, dict) or not isinstance(audio, dict):
        raise DataError("Invalid snapshot asset inventory")
    for name, value in assets.items():
        if not isinstance(name, str) or not ASSET_PATH.fullmatch(name):
            raise DataError(f"Invalid approved asset path {name!r}")
        if value is not None:
            try:
                base64.b64decode(value, validate=True)
            except (TypeError, ValueError, binascii.Error) as error:
                raise DataError(f"Invalid captured bytes for {name}") from error
    clip_keys = {
        Path(name).stem
        for name, value in assets.items()
        if name.startswith("audio/") and value is not None
    }
    if clip_keys != set(audio) or any(
        not isinstance(entry, dict) or not isinstance(entry.get("text"), str)
        for entry in audio.values()
    ):
        raise DataError("Invalid snapshot audio metadata")
    return payload


def verify_preview_apk(
    snapshot: Any, vocabulary: AppVocabulary, apk: Path, *, aapt2: Path | None = None
) -> None:
    """Check that the installed preview contains the exact captured game assets."""
    from zipfile import BadZipFile, ZipFile

    payload = verify(snapshot, vocabulary.app.id)
    if aapt2 is not None:
        dump = subprocess.run(
            [aapt2, "dump", "resources", apk], check=True, capture_output=True, text=True
        ).stdout
        strings = dict(
            re.findall(
                r'^ +resource +[0-9a-fx]+ +string/([a-z_]+)\s*\n +\(\) "(.*)"$',
                dump,
                re.MULTILINE,
            )
        )
        expected = vocabulary.strings(CLASSIFICATION_STRINGS)
        if any(strings.get(name) != value for name, value in expected.items()):
            raise DataError("APK classification strings differ from the current app; rebuild it")
    try:
        with ZipFile(apk) as archive:
            manifest = json.loads(archive.read("assets/audio/manifest.json"))
            clips = manifest.get("clips", {})
            for key, entry in payload["audioEntries"].items():
                if clips.get(key, {}).get("text") != entry["text"]:
                    raise DataError(f"Preview APK has different audio metadata: {key}")
            for name, value in payload["assets"].items():
                path = f"assets/{name}"
                if value is None:
                    if path in archive.namelist():
                        raise DataError(f"Preview APK has an unexpected asset: {name}")
                elif archive.read(path) != base64.b64decode(value, validate=True):
                    raise DataError(f"Preview APK has different asset bytes: {name}")
    except (AttributeError, BadZipFile, KeyError, ValueError, TypeError) as error:
        raise DataError(f"Preview APK is missing or has invalid assets: {error}") from error


def opened(snapshot: Any, vocabulary: AppVocabulary) -> dict[str, Any]:
    payload = verify(snapshot, vocabulary.app.id)
    art = {
        name.removeprefix("art/")
        for name, value in payload["assets"].items()
        if name.startswith("art/") and value is not None
    }
    game = validate_game(payload["game"], "opened preview", vocabulary, approved_art=art)
    if game.get("app") != vocabulary.app.id:
        raise DataError("Opened preview requires explicit game app identity")
    return payload


def verified_approval(snapshot: Any, vocabulary: AppVocabulary) -> dict[str, Any]:
    payload = opened(snapshot, vocabulary)
    game = payload["game"]
    if classification_labels(game, "approval", vocabulary) != payload["classification"]:
        raise DataError("Approved classification no longer matches the app vocabulary")
    return payload


def stage_media(output: Path, app: AppProfile, snapshots: list[dict[str, Any]]) -> None:
    """Stage app media, substituting only the exact assets from selected approvals."""
    import shutil

    for folder, source in (("art", ART), ("audio", app.assets / "audio")):
        target = output / folder
        if target.exists():
            shutil.rmtree(target)
        if source.is_dir():
            shutil.copytree(source, target)

    assets: dict[str, str | None] = {}
    audio_entries: dict[str, Any] = {}
    for snapshot in snapshots:
        for name, value in snapshot["assets"].items():
            if name in assets and assets[name] != value:
                raise DataError(f"Selected approvals disagree on asset {name}")
            assets[name] = value
        for key, entry in snapshot["audioEntries"].items():
            if key in audio_entries and audio_entries[key] != entry:
                raise DataError(f"Selected approvals disagree on audio metadata {key}")
            audio_entries[key] = entry
    art_manifest_path = output / "art/manifest.json"
    art_manifest = read_json(art_manifest_path)
    manifest_path = output / "audio/manifest.json"
    manifest = read_json(manifest_path) if manifest_path.exists() else {"clips": {}, "required": {}}
    for name, value in assets.items():
        target = output / name
        if name.startswith("audio/"):
            key = target.stem
            if value is None:
                manifest["clips"].pop(key, None)
                manifest["required"].pop(key, None)
            else:
                manifest["clips"][key] = audio_entries[key]
                if key in manifest["required"]:
                    manifest["required"][key] = audio_entries[key]["text"]
        if value is None:
            target.unlink(missing_ok=True)
            if name.startswith("art/"):
                art_manifest.pop(name.removeprefix("art/"), None)
        else:
            data = base64.b64decode(value, validate=True)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if name.startswith("art/"):
                art_manifest[name.removeprefix("art/")] = {
                    "sha256": hashlib.sha256(data).hexdigest()
                }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_bytes(encoded(manifest))
    art_manifest_path.write_bytes(encoded(art_manifest))

    from game_art import ArtError
    from game_art import check as check_art
    from languages import speech_for_app
    from read_aloud import check as check_audio

    try:
        check_art(output / "art")
        check_audio(output / "audio", speech_for_app(app.id))
    except ArtError as error:
        raise DataError(str(error)) from error
    art_manifest_path.unlink()
