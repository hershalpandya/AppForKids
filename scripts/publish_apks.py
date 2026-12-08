#!/usr/bin/env python3
"""Build every app with the family key and publish the APKs as GitHub Releases.

A build of main replaces the files of one rolling release tagged `latest`. A build of a `v*`
tag gets its own release, which is kept. CI runs both; see docs/adr/0010-publish-signed-apks.md.
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

from app_registry import REPO, load_registry
from release import ReleaseError, inspect_apk

CERTIFICATE = REPO / "config/release-certificate.sha256"
ROLLING = "latest"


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


def check_ref(ref: str, sha: str) -> None:
    """Refuse, before the key is used, anything but main or a v* tag on main.

    This catches mistakes. A tagged commit supplies its own workflow, so it is no defence
    against someone who can push tags.
    """
    if ref == "refs/heads/main":
        return
    if not ref.startswith("refs/tags/v"):
        raise PublishError(f"{ref}: publish only from main or a v* tag")
    status = gh("api", f"repos/{{owner}}/{{repo}}/compare/main...{sha}", "--jq", ".status")
    if status.stdout.strip() not in ("identical", "behind"):
        raise PublishError(f"{ref}: the tagged commit is not on main")


def publish(directory: Path, ref: str, sha: str, version_code: int) -> None:
    check_ref(ref, sha)
    files = sorted(str(apk) for apk in directory.glob("*.apk"))
    if not files:
        raise PublishError(f"{directory}: no APKs to publish")
    notes = (
        f"Family-signed APKs, Android version code {version_code}, built from {sha}.\n\n"
        "They contain the games in this repository. Install over the existing app; "
        "uninstalling erases the children's profiles."
    )
    if ref != "refs/heads/main":
        tag = ref.removeprefix("refs/tags/")
        release(tag, files, tag, notes, "--latest=false")
        return
    head = gh("api", "repos/{owner}/{repo}/commits/main", "--jq", ".sha").stdout.strip()
    if head != sha:
        print(f"main has moved on to {head}; its own run publishes {ROLLING}")
        return
    move_tag(ROLLING, sha)
    release(ROLLING, files, "Latest build of main", notes, "--latest")


def move_tag(tag: str, sha: str) -> None:
    if gh("api", f"repos/{{owner}}/{{repo}}/git/ref/tags/{tag}", check=False).returncode == 0:
        reference = f"repos/{{owner}}/{{repo}}/git/refs/tags/{tag}"
        gh("api", "-X", "PATCH", reference, "-f", f"sha={sha}", "-F", "force=true")
    else:
        reference = "repos/{owner}/{repo}/git/refs"
        gh("api", reference, "-f", f"ref=refs/tags/{tag}", "-f", f"sha={sha}")


def release(tag: str, files: list[str], title: str, notes: str, latest: str) -> None:
    """Create the release of an existing tag, or replace its files."""
    described = ["--title", title, "--notes", notes, latest]
    if gh("release", "view", tag, check=False).returncode == 0:
        gh("release", "upload", tag, *files, "--clobber")
        gh("release", "edit", tag, *described)
    else:
        gh("release", "create", tag, *files, "--verify-tag", *described)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    building = commands.add_parser("build")
    publishing = commands.add_parser("publish")
    checking = commands.add_parser("check-ref")
    for command in (building, publishing):
        command.add_argument("directory", type=Path)
        command.add_argument("--version-code", required=True, type=int)
    for command in (checking, publishing):
        command.add_argument("--ref", required=True)
        command.add_argument("--sha", required=True)
    args = parser.parse_args()
    try:
        if args.command == "build":
            build(args.directory.resolve(), args.version_code)
        elif args.command == "check-ref":
            check_ref(args.ref, args.sha)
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
