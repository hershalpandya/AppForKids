"""Each packaged app names the starters its APK smoke walk plays, in its own flavor folder."""

import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from app_registry import registry  # noqa: E402

# Apps whose walk is written out in scripts/smoke_test.py rather than read from a plan.
DETAILED_WALKS = {"petits-pas"}


class SmokePlanTest(unittest.TestCase):
    def test_each_packaged_app_names_bundled_starters_and_an_empty_year(self) -> None:
        for app in registry().apps:
            if app.id in DETAILED_WALKS or not (app.folder / "starter-approvals.json").is_file():
                continue
            with self.subTest(app=app.id):
                plan = json.loads((app.folder / "smoke-test.json").read_text(encoding="utf-8"))
                self.assertEqual(set(plan), {"choices", "pairs", "emptyYear"})
                for starter in (plan["choices"], plan["pairs"]):
                    self.assertTrue((app.assets / f"games/{starter}.json").is_file(), starter)
                self.assertIn(plan["emptyYear"], app.grades)
