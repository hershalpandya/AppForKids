#!/usr/bin/env python3
"""Validate and approve a reviewed game revision and build a signed family APK."""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app_registry import AppProfile, app_of, default_app_id, registry
from game_format import GAME_ID, AppVocabulary, classification_labels, validate_game
from jsonio import DataError, encoded, fields, nonempty, read_json, text_array, unique_fields
from release_snapshot import fingerprint, opened, stage_media, verified_approval, verify_preview_apk

REPO = Path(__file__).resolve().parents[1]

# Any failure of the release tools, including a game or JSON file they refuse.
ReleaseError = DataError

__all__ = ["ReleaseError", "encoded", "read_json", "unique_fields", "validate_game"]


@dataclass(frozen=True)
class ReleaseContext:
    """Where an app's bundled starters and their approvals live, and the app's vocabulary."""

    starter: Path
    approvals: Path
    vocabulary: AppVocabulary

    @property
    def app(self) -> AppProfile:
        return self.vocabulary.app


def context_for(app_id: str, starter: Path | None = None) -> ReleaseContext:
    vocabulary = AppVocabulary.for_app(app_id)
    app = vocabulary.app
    approvals = app.folder / "starter-approvals.json"
    if starter is not None:
        approvals = starter / "approvals.json"
    return ReleaseContext(starter or app.assets / "games", approvals, vocabulary)


SELECTOR = re.compile(rf"({GAME_ID})@([1-9][0-9]*)")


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
        game = validate_game(read_json(path), path, context.vocabulary)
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


def approve_opened(
    store: Path, preview: Path, fingerprint: str | None, context: ReleaseContext
) -> None:
    from worksheet_drafts import private

    store = private(store)
    record = read_json(private(preview))
    if not isinstance(record, dict) or set(record) != {"openedPreview"}:
        raise ReleaseError("Open a frozen preview before recording its approval")
    snapshot = record["openedPreview"]
    payload = opened(snapshot, context.vocabulary)
    if fingerprint is None or fingerprint != snapshot["sha256"]:
        raise ReleaseError("Supply the exact fingerprint printed when the preview opened")
    game = payload["game"]
    starter = starter_games(context).get(game["id"])
    if (
        starter
        and game["revision"] <= starter["revision"]
        and game != {**starter, "app": context.app.id}
    ):
        raise ReleaseError("Increase the revision beyond the bundled starter revision")
    identifier = f"{game['id']}@{game['revision']}"
    publish_receipt(store / context.app.id, identifier, snapshot)
    print(f"Approved {context.app.id} {identifier} {fingerprint} — {payload['classification']}")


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
        if not path.is_file() and context.app.legacy_approvals:
            path = store / f"{identifier}.json"
        if not path.is_file():
            raise ReleaseError(f"{identifier} is not approved; missing approval asset {path}")
        data = read_json(path)
        frozen = None
        if isinstance(data, dict) and "snapshot" in data:
            frozen = verified_approval(data, context.vocabulary)
            game = frozen["game"]
        else:
            if not context.app.legacy_approvals:
                raise ReleaseError(f"{path}: legacy approvals are only valid for Petits Pas")
            fields(data, {"sha256", "game"}, set(), path)
            game = validate_game(data["game"], path, context.vocabulary)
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
        if app_of(manifest) != context.app.id:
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
    for version in context.vocabulary.digests:
        vocabulary = context.vocabulary.verified(version)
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
        stage_media(output, context.app, snapshots)


def inspect_apk(apk: Path, sdk_tools: Path) -> tuple[str, int, list[str]]:
    signature = subprocess.run(
        [
            sdk_tools / ("apksigner.bat" if sys.platform == "win32" else "apksigner"),
            "verify",
            "--print-certs",
            apk,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    certificates = re.findall(r"^Signer #\d+ certificate SHA-256 digest: (\w+)$", signature, re.M)
    manifest = subprocess.run(
        [sdk_tools / ("aapt.exe" if sys.platform == "win32" else "aapt"), "dump", "badging", apk],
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
                REPO / ("gradlew.bat" if sys.platform == "win32" else "gradlew"),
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

        with ZipFile(apk) as archive:
            aapt2 = sdk_tools / ("aapt2.exe" if sys.platform == "win32" else "aapt2")
            for payload in snapshots:
                snapshot = {"sha256": fingerprint(payload), "snapshot": payload}
                verify_preview_apk(snapshot, context.vocabulary, apk, aapt2=aapt2)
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
    validation.add_argument("--app", default=default_app_id(), help="registered app ID")
    validation.add_argument("draft", type=Path)
    approval = commands.add_parser("approve", help="approve the reviewed draft")
    approval.add_argument("--app", default=default_app_id(), help="registered app ID")
    approval.add_argument("--store", required=True, type=Path)
    approval.add_argument("--fingerprint", help="fingerprint printed when the preview opened")
    approval.add_argument("draft", type=Path, help="opened preview receipt")
    release = commands.add_parser("build", help="build a signed APK from selected approvals")
    release.add_argument("--app", default=default_app_id(), help="registered app ID")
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
    package.add_argument("--app", default=default_app_id(), help="registered app ID")
    args = parser.parse_args()
    try:
        starter = (
            REPO / "tests/fixtures/starter-catalogue"
            if os.environ.get("APPFORKIDS_TEST_STARTERS") == "1"
            else None
        )
        app = registry().app(args.app)
        context = context_for(app.id, starter if app.legacy_approvals else None)

        if args.command == "validate":
            game = validate_game(read_json(args.draft), args.draft, context.vocabulary)
            print(
                f"Validated {game['id']}@{game['revision']} — {classification_labels(game, args.draft, context.vocabulary)}"
            )
        elif args.command == "approve":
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
