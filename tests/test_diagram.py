"""Tests for scripts/diagram.py: requests, exact geometry, measurement and the review log."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagram  # noqa: E402
from jsonio import DataError  # noqa: E402


def request(kind: str, **values: Any) -> dict[str, Any]:
    return diagram.parse_request(
        {"path": "diagrams/test", "kind": kind, "asks": "What the child reads from it.", **values},
        "test",
    )


def measured(entry: dict[str, Any], svg: str) -> list[str]:
    with contextlib.redirect_stdout(io.StringIO()):
        return diagram.measure({"request": entry}, svg)


class RequestTest(unittest.TestCase):
    def test_defaults_are_filled_in(self) -> None:
        angle = request("angle", degrees=45)
        self.assertEqual((angle["turn"], angle["marker"]), (0, True))
        planets = request("solar-system", planets=["mars", "earth"])
        self.assertEqual(planets["planets"], ["earth", "mars"])

    def test_refuses_what_cannot_be_drawn_exactly(self) -> None:
        bad: list[tuple[str, dict[str, Any]]] = [
            ("cakes", {"cakes": [{"shape": "square", "parts": 3, "highlighted": 1}]}),
            ("cakes", {"cakes": [{"shape": "round", "parts": 4, "highlighted": 5}]}),
            ("cakes", {"cakes": [{"shape": "round", "parts": 13, "highlighted": 1}]}),
            ("cakes", {"cakes": []}),
            ("angle", {"degrees": 180}),
            ("angle", {"degrees": 45.5}),
            ("angle", {"degrees": True}),
            ("solar-system", {"planets": ["pluto"]}),
            ("planet", {"body": "moon"}),
            ("planet", {"body": "mars", "colour": "red"}),
        ]
        for kind, values in bad:
            with self.subTest(kind=kind, values=values), self.assertRaises(DataError):
                request(kind, **values)

    def test_path_names_a_diagram(self) -> None:
        for path in ("planets/mars", "diagrams/Mars", "diagrams/../x", "diagrams/a b"):
            with self.subTest(path=path), self.assertRaises(DataError):
                diagram.parse_request(
                    {"path": path, "kind": "planet", "body": "mars", "asks": "Mars"}, "test"
                )

    def test_two_requests_cannot_share_a_path(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "requests.json"
            entry = {"path": "diagrams/x", "kind": "angle", "degrees": 30, "asks": "30°"}
            path.write_text(json.dumps({"diagrams": [entry, entry]}))
            with self.assertRaises(DataError):
                diagram.read_requests(path)


class GeometryTest(unittest.TestCase):
    def test_equal_parts_and_exact_shading(self) -> None:
        for shape, parts in [("round", n) for n in (2, 3, 4, 8, 12)] + [
            ("square", n) for n in (2, 4, 8)
        ]:
            entry = request("cakes", cakes=[{"shape": shape, "parts": parts, "highlighted": 1}])
            with self.subTest(shape=shape, parts=parts):
                self.assertEqual(measured(entry, diagram.svg_for(entry)), [])

    def test_angles_are_exact(self) -> None:
        for degrees, turn in ((1, 0), (45, 0), (90, 20), (135, 300), (179, 90)):
            entry = request("angle", degrees=degrees, turn=turn)
            with self.subTest(degrees=degrees, turn=turn):
                self.assertEqual(measured(entry, diagram.svg_for(entry)), [])

    def test_planets_sit_on_their_orbits_in_order_and_size(self) -> None:
        for planets in (list(diagram.PLANETS), ["mercury", "jupiter", "neptune"]):
            entry = request("solar-system", planets=planets)
            with self.subTest(planets=planets):
                self.assertEqual(measured(entry, diagram.svg_for(entry)), [])


class MeasurementTest(unittest.TestCase):
    """The measurement reads what was drawn, so it catches a drawing that is wrong."""

    def test_unequal_parts_are_caught(self) -> None:
        entry = request("cakes", cakes=[{"shape": "square", "parts": 4, "highlighted": 1}])
        root = ET.fromstring(diagram.svg_for(entry))
        part = next(e for e in root.iter() if e.get("data-part") == "1")
        part.set("d", part.get("d", "").replace("M", "M 10,10 L", 1))
        self.assertIn("not equal", " ".join(measured(entry, ET.tostring(root, "unicode"))))

    def test_wrong_shading_is_caught(self) -> None:
        entry = request("cakes", cakes=[{"shape": "round", "parts": 8, "highlighted": 3}])
        svg = diagram.svg_for(entry).replace(diagram.VANILLA, diagram.STRAWBERRY, 1)
        self.assertIn("4 parts shaded", " ".join(measured(entry, svg)))

    def test_a_wrong_angle_is_caught(self) -> None:
        entry = request("angle", degrees=45)
        other = diagram.svg_for(request("angle", degrees=46))
        self.assertIn("46.0000°", " ".join(measured(entry, other)))

    def test_planets_out_of_order_are_caught(self) -> None:
        entry = request("solar-system", planets=["earth", "mars"])
        svg = (
            diagram.svg_for(entry)
            .replace('data-planet="earth"', 'data-planet="x"')
            .replace('data-planet="mars"', 'data-planet="earth"')
            .replace('data-planet="x"', 'data-planet="mars"')
        )
        self.assertTrue(measured(entry, svg))


class ReviewFolderTest(unittest.TestCase):
    def test_draw_logs_requests_for_approval_and_verify_redraws_them(self) -> None:
        entries = [
            {"path": "diagrams/angle", "kind": "angle", "degrees": 60, "asks": "60°"},
            {
                "path": "diagrams/half",
                "kind": "cakes",
                "asks": "A half",
                "cakes": [{"shape": "square", "parts": 2, "highlighted": 1}],
            },
        ]
        with tempfile.TemporaryDirectory() as folder:
            review = Path(folder)
            (review / "requests.json").write_text(json.dumps(entries))
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw(diagram.read_requests(review / "requests.json"), review)
                diagram.verify(review)
            log = json.loads((review / "review.json").read_text())
            self.assertEqual(set(log), {"diagrams/angle.webp", "diagrams/half.webp"})
            self.assertEqual(log["diagrams/angle.webp"]["drawnBy"], "scripts/diagram.py")
            self.assertEqual(log["diagrams/angle.webp"]["request"]["degrees"], 60)
            self.assertTrue((review / "diagrams/half.webp").read_bytes().startswith(b"RIFF"))

            svg = review / "diagrams/angle.svg"
            svg.write_text(svg.read_text().replace("#f08a5d", "#000000"))
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(diagram.DiagramError):
                diagram.verify(review)


if __name__ == "__main__":
    unittest.main()
