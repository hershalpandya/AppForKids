"""Exercise APK publishing with GitHub and the Android build replaced by fakes."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import publish_apks

SHA = "a" * 40


class FakeGitHub:
    def __init__(self, *, main: str = SHA, compare: str = "identical", existing: bool = False):
        self.main = main
        self.compare = compare
        self.existing = existing
        self.calls: list[list[str]] = []

    def __call__(self, *arguments: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        self.calls.append(list(arguments))
        output, status = "", 0
        if arguments[:2] == ("api", "repos/{owner}/{repo}/commits/main"):
            output = self.main
        elif arguments[0] == "api" and "/compare/" in arguments[1]:
            output = self.compare
        elif arguments[:2] == ("release", "view") or arguments[:2] == (
            "api",
            "repos/{owner}/{repo}/git/ref/tags/latest",
        ):
            status = 0 if self.existing else 1
        return subprocess.CompletedProcess(arguments, status, output + "\n", "")

    def commands(self) -> list[str]:
        return [" ".join(call) for call in self.calls]


class PublishTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.apks = Path(directory.name)
        for name in ("petits-pas.apk", "little-steps.apk"):
            (self.apks / name).write_bytes(b"apk")

    def publish(self, github: FakeGitHub, ref: str) -> list[str]:
        publish_apks.publish(self.apks, ref, SHA, 123, github)
        return github.commands()

    def test_first_main_build_creates_the_rolling_release(self) -> None:
        commands = self.publish(FakeGitHub(), "refs/heads/main")
        self.assertTrue(any("git/refs -f ref=refs/tags/latest" in c for c in commands))
        created = next(c for c in commands if c.startswith("release create latest"))
        self.assertIn("petits-pas.apk", created)
        self.assertIn("little-steps.apk", created)

    def test_later_main_build_replaces_files_and_moves_the_tag(self) -> None:
        commands = self.publish(FakeGitHub(existing=True), "refs/heads/main")
        self.assertTrue(any("-X PATCH" in c and "git/refs/tags/latest" in c for c in commands))
        self.assertTrue(any(c.startswith("release upload latest") for c in commands))
        self.assertFalse(any(c.startswith("release create") for c in commands))
        self.assertFalse(any("delete" in c for c in commands))

    def test_outdated_main_build_publishes_nothing(self) -> None:
        commands = self.publish(FakeGitHub(main="b" * 40), "refs/heads/main")
        self.assertFalse(any(c.startswith("release") for c in commands))

    def test_version_tag_gets_its_own_release_without_touching_latest(self) -> None:
        commands = self.publish(FakeGitHub(compare="behind"), "refs/tags/v3")
        created = next(c for c in commands if c.startswith("release create v3"))
        self.assertIn("--latest=false", created)
        self.assertFalse(any("tags/latest" in c for c in commands))

    def test_existing_tag_release_receives_the_files(self) -> None:
        commands = self.publish(FakeGitHub(existing=True), "refs/tags/v3")
        self.assertTrue(any(c.startswith("release upload v3") for c in commands))

    def test_tag_outside_main_is_refused(self) -> None:
        with self.assertRaisesRegex(publish_apks.PublishError, "not on main"):
            self.publish(FakeGitHub(compare="diverged"), "refs/tags/v3")

    def test_other_refs_are_refused(self) -> None:
        with self.assertRaisesRegex(publish_apks.PublishError, "main or a v"):
            self.publish(FakeGitHub(), "refs/heads/feature")


class CertificateTest(unittest.TestCase):
    def test_only_the_family_certificate_is_accepted(self) -> None:
        family = publish_apks.family_certificate()
        publish_apks.require_family_signature(Path("a.apk"), [family])
        with self.assertRaisesRegex(publish_apks.PublishError, "family key"):
            publish_apks.require_family_signature(Path("a.apk"), ["0" * 64])


if __name__ == "__main__":
    unittest.main()
