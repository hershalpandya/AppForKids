#!/usr/bin/env python3
"""Build every app with the family key and publish the APKs as GitHub Releases.

A build of main replaces the files of one rolling release tagged `latest`. A build of a `v*`
tag gets its own release, which is kept. CI runs both; see docs/adr/0009-publish-signed-apks.md.
"""

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from app_registry import REPO, load_registry
from release import ReleaseError, inspect_apk

CERTIFICATE = REPO / "config/release-certificate.sha256"
ROLLING = "latest"

GitHub = Callable[..., subprocess.CompletedProcess[str]]


class PublishError(Exception):
    pass


def gh(*arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["gh", *arguments], check=check, capture_output=True, text=True)


def family_certificate() -> str:
    return CERTIFICATE.read_text(encoding="ascii").strip()


def require_family_signature(apk: Path, certificates: list[str]) -> None:
    if certificates != [family_certificate()]:
        raise PublishError(f"{apk}: not signed with the family key, so it cannot update the tablet")


def build(output: Path, version_code: int) -> None:
    sdk_tools = Path(os.environ["ANDROID_HOME"]) / "build-tools/35.0.0"
    for app in load_registry().apps:
        apk = output / f"{app.id}.apk"
        subprocess.run(
            [
                sys.executable,
                REPO / "scripts/release.py",
                "build",
                "--app",
                app.id,
                "--version-code",
                str(version_code),
                "--output",
                apk,
            ],
            check=True,
        )
        require_family_signature(apk, inspect_apk(apk, sdk_tools)[2])


def publish(directory: Path, ref: str, sha: str, version_code: int, github: GitHub = gh) -> None:
    files = sorted(str(apk) for apk in directory.glob("*.apk"))
    if not files:
        raise PublishError(f"{directory}: no APKs to publish")
    notes = (
        f"Family-signed APKs, Android version code {version_code}, built from {sha}.\n\n"
        "They contain the games in this repository. Install over the existing app; "
        "uninstalling erases the children's profiles."
    )
    if ref == "refs/heads/main":
        publish_latest(files, sha, notes, github)
    elif ref.startswith("refs/tags/v"):
        publish_tag(files, ref.removeprefix("refs/tags/"), sha, notes, github)
    else:
        raise PublishError(f"{ref}: publish only from main or a v* tag")


def exists(tag: str, github: GitHub) -> bool:
    return github("release", "view", tag, check=False).returncode == 0


def publish_latest(files: list[str], sha: str, notes: str, github: GitHub) -> None:
    head = github("api", "repos/{owner}/{repo}/commits/main", "--jq", ".sha").stdout.strip()
    if head != sha:
        print(f"main has moved on to {head}; its own run publishes {ROLLING}")
        return
    reference = f"repos/{{owner}}/{{repo}}/git/ref/tags/{ROLLING}"
    if github("api", reference, check=False).returncode == 0:
        github(
            "api",
            "-X",
            "PATCH",
            f"repos/{{owner}}/{{repo}}/git/refs/tags/{ROLLING}",
            "-f",
            f"sha={sha}",
            "-F",
            "force=true",
        )
    else:
        github(
            "api",
            "repos/{owner}/{repo}/git/refs",
            "-f",
            f"ref=refs/tags/{ROLLING}",
            "-f",
            f"sha={sha}",
        )
    title = "Latest build of main"
    if exists(ROLLING, github):
        github("release", "upload", ROLLING, *files, "--clobber")
        github("release", "edit", ROLLING, "--title", title, "--notes", notes, "--latest")
    else:
        github(
            "release",
            "create",
            ROLLING,
            *files,
            "--verify-tag",
            "--title",
            title,
            "--notes",
            notes,
            "--latest",
        )


def publish_tag(files: list[str], tag: str, sha: str, notes: str, github: GitHub) -> None:
    # Only reviewed code gets the family signature.
    status = github(
        "api", f"repos/{{owner}}/{{repo}}/compare/main...{sha}", "--jq", ".status"
    ).stdout.strip()
    if status not in ("identical", "behind"):
        raise PublishError(f"{tag}: the tagged commit is not on main")
    if exists(tag, github):
        github("release", "upload", tag, *files, "--clobber")
    else:
        github(
            "release",
            "create",
            tag,
            *files,
            "--verify-tag",
            "--title",
            tag,
            "--notes",
            notes,
            "--latest=false",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    building = commands.add_parser("build")
    publishing = commands.add_parser("publish")
    for command in (building, publishing):
        command.add_argument("directory", type=Path)
        command.add_argument("--version-code", required=True, type=int)
    publishing.add_argument("--ref", required=True)
    publishing.add_argument("--sha", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.directory.resolve(), args.version_code)
        else:
            publish(args.directory, args.ref, args.sha, args.version_code)
    except (PublishError, ReleaseError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as error:
        print(f"error: {error}\n{error.stderr or ''}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
