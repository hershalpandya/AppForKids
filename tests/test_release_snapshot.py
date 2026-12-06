"""Snapshots bind game content and the game-specific assets used by the app."""

import base64
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "scripts"))
from release import (  # noqa: E402
    ReleaseError,
    approve_opened,
    context_for,
    encoded,
    package_catalogue,
    read_json,
)
from release_snapshot import capture, verify, verify_preview_apk  # noqa: E402


class ReleaseSnapshotTest(unittest.TestCase):
    def setUp(self) -> None:
        self.context = context_for("petits-pas")
        self.game = read_json(self.context.app.assets / "games/les-mots-de-meme-sens.json")

    def test_snapshot_contains_explicit_and_implicit_assets(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        content = verify(snapshot, "petits-pas")
        self.assertIn("Français", content["classification"])
        self.assertTrue(content["assets"]["art/games/les-mots-de-meme-sens.webp"])
        self.assertTrue(content["assets"]["audio/game-les-mots-de-meme-sens-title.mp3"])
        self.assertTrue(content["assets"]["audio/game-les-mots-de-meme-sens-variation-audio-1.mp3"])
        self.assertIn("approval", content["audioEntries"]["game-les-mots-de-meme-sens-title"])
        self.assertEqual(snapshot, capture(self.game, self.context.vocabulary))

    def test_counting_stars_include_shared_art(self) -> None:
        game = read_json(self.context.app.assets / "games/compter-les-etoiles.json")
        snapshot = capture(game, self.context.vocabulary)
        self.assertTrue(snapshot["snapshot"]["assets"]["art/argile/star.webp"])

    def test_changed_game_changes_fingerprint(self) -> None:
        original = capture(self.game, self.context.vocabulary)
        changed = copy.deepcopy(self.game)
        changed["pairs"][0]["left"] = "joyeux"
        self.assertNotEqual(original["sha256"], capture(changed, self.context.vocabulary)["sha256"])

    def test_preview_apk_must_contain_the_captured_bytes(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        content = snapshot["snapshot"]
        with tempfile.TemporaryDirectory() as directory:
            apk = Path(directory) / "preview.apk"

            def write_apk(changed_asset: str | None) -> None:
                with ZipFile(apk, "w") as archive:
                    assets = self.context.app.assets
                    archive.write(assets / "audio/manifest.json", "assets/audio/manifest.json")
                    for name, value in content["assets"].items():
                        if value is None:
                            continue
                        if name.startswith("art/"):
                            path = REPO / "app/src/main/assets" / name
                        else:
                            path = assets / name
                        if name == changed_asset:
                            archive.writestr("assets/" + name, b"different asset")
                        else:
                            archive.write(path, "assets/" + name)

            write_apk(None)
            verify_preview_apk(snapshot, self.context.vocabulary, apk)
            for name in ("art/games/les-mots-de-meme-sens.webp", "classification-v1.json"):
                with self.subTest(asset=name):
                    write_apk(name)
                    with self.assertRaisesRegex(ReleaseError, "different asset bytes"):
                        verify_preview_apk(snapshot, self.context.vocabulary, apk)

    def test_approval_is_idempotent_and_packages_frozen_content(self) -> None:
        self.game["app"] = "petits-pas"
        snapshot = capture(self.game, self.context.vocabulary)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            preview = root / "opened.json"
            preview.write_bytes(encoded({"openedPreview": snapshot}))
            store = root / "approved"
            with self.assertRaisesRegex(ReleaseError, "exact fingerprint"):
                approve_opened(store, preview, "wrong", self.context)
            self.assertFalse(store.exists())
            for _ in range(2):
                approve_opened(store, preview, snapshot["sha256"], self.context)
            preview.unlink()
            self.game["title"] = "Modified working draft"
            selection = root / "selection.json"
            selection.write_bytes(
                encoded(
                    {
                        "app": "petits-pas",
                        "store": str(store),
                        "games": ["les-mots-de-meme-sens@2"],
                    }
                )
            )
            output = root / "assets"
            package_catalogue(output, selection, self.context)
            frozen = snapshot["snapshot"]
            self.assertEqual(read_json(output / "games/les-mots-de-meme-sens.json"), frozen["game"])
            for name, value in frozen["assets"].items():
                if value is not None:
                    self.assertEqual((output / name).read_bytes(), base64.b64decode(value))

    def test_tampering_and_wrong_app_are_rejected(self) -> None:
        snapshot = capture(self.game, self.context.vocabulary)
        with self.assertRaisesRegex(ReleaseError, "different app"):
            verify(snapshot, "little-steps")
        snapshot["snapshot"]["classification"] = "changed"
        with self.assertRaisesRegex(ReleaseError, "fingerprint"):
            verify(snapshot, "petits-pas")


if __name__ == "__main__":
    unittest.main()
