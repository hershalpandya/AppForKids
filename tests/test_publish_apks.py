"""Check what APK publishing refuses before it reaches GitHub."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import publish_apks


class RefusalTest(unittest.TestCase):
    def test_other_refs_are_refused(self) -> None:
        with self.assertRaisesRegex(publish_apks.PublishError, "main or a v"):
            publish_apks.check_ref("refs/heads/feature", "a" * 40)

    def test_an_empty_build_publishes_nothing(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            self.assertRaisesRegex(publish_apks.PublishError, "no APKs"),
        ):
            publish_apks.publish(Path(directory), "refs/heads/main", "a" * 40, 101)

    def test_only_the_family_certificate_is_accepted(self) -> None:
        family = publish_apks.family_certificate()
        publish_apks.require_family_signature(Path("a.apk"), [family])
        with self.assertRaisesRegex(publish_apks.PublishError, "family key"):
            publish_apks.require_family_signature(Path("a.apk"), ["0" * 64])


if __name__ == "__main__":
    unittest.main()
