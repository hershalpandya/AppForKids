"""Tests for code-drawn diagrams: the helpers keep their facts exact, the measurers catch a
drawing that does not, and programs are logged, redrawn and approved by their hash."""

import contextlib
import hashlib
import io
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from collections.abc import Callable
from fractions import Fraction
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import diagram  # noqa: E402
import diagram_shapes as shapes  # noqa: E402
import game_art  # noqa: E402
from clay import DiagramError, Picture, facts_of  # noqa: E402
from diagram_measure import measure  # noqa: E402


def problems(svg: str, answer: str | None = None) -> list[str]:
    with contextlib.redirect_stdout(io.StringIO()):
        return measure(svg, facts_of(svg), answer)


def on(width: float, draw: Callable[[Picture], None]) -> str:
    picture = Picture(width)
    draw(picture)
    return picture.svg()


def edited(svg: str, attribute: str, value: str, change: Callable[[ET.Element], None]) -> str:
    """The SVG with `change` applied to the first element whose attribute has that value."""
    ET.register_namespace("", "http://www.w3.org/2000/svg")
    root = ET.fromstring(svg)
    change(next(e for e in root.iter() if e.get(attribute) == value))
    return ET.tostring(root, "unicode")


def clock_at(hour: int, minute: int) -> str:
    return on(720, lambda p: shapes.clock(p, 360, 360, 300, hour, minute, shade=15))


def ruler() -> str:
    return on(
        1440,
        lambda p: shapes.ruler(p, 80, 1360, 260, 1, Fraction(1, 4), (0, 1), Fraction(1, 4)),
    )


class HelperTest(unittest.TestCase):
    """Every helper's drawing measures clean."""

    def test_cakes_have_equal_parts_and_exact_shading(self) -> None:
        cakes = [("round", n, 1) for n in (2, 3, 4, 8, 12)] + [("square", n, 1) for n in (2, 4, 8)]
        for cake in cakes:
            with self.subTest(cake=cake):
                self.assertEqual(problems(shapes.cakes(cake).svg()), [])
        self.assertEqual(problems(shapes.cakes(("round", 2, 1), ("square", 8, 3)).svg()), [])

    def test_angles_are_exact(self) -> None:
        for degrees, turn in ((1, 0), (45, 0), (90, 20), (135, 300), (179, 90)):
            with self.subTest(degrees=degrees, turn=turn):
                self.assertEqual(problems(shapes.angle(degrees, turn).svg()), [])

    def test_planets_sit_on_their_orbits_in_order_and_size(self) -> None:
        for planets in (shapes.PLANETS, ("neptune", "mercury", "jupiter")):
            with self.subTest(planets=planets):
                self.assertEqual(problems(shapes.solar_system(planets).svg()), [])
        for body in shapes.BODIES:
            with self.subTest(body=body):
                self.assertEqual(problems(shapes.planet(body).svg()), [])

    def test_clock_hands_point_at_the_time(self) -> None:
        for hour, minute in ((12, 0), (12, 15), (3, 30), (7, 45), (11, 59)):
            with self.subTest(hour=hour, minute=minute):
                self.assertEqual(problems(clock_at(hour, minute)), [])

    def test_rulers_strips_blocks_counters_and_polygons_measure_clean(self) -> None:
        drawings = [
            ruler(),
            on(1100, lambda p: shapes.strip(p, 550, 360, 8, 2)),
            on(640, lambda p: shapes.base_ten(p, 40, 680, 4, 6)),
            on(900, lambda p: shapes.counters(p, "beads", 3, 5, 450, 360)),
            on(shapes.plates_width(7), lambda p: shapes.plates(p, "plates", 7, 10, new=1)),
            on(720, lambda p: shapes.polygon(p, "hexagon", 360, 360, 250, 6)),
        ]
        for svg in drawings:
            self.assertEqual(problems(svg), [])

    def test_refuses_what_cannot_be_drawn_exactly(self) -> None:
        bad: list[Callable[[], object]] = [
            lambda: shapes.cakes(("square", 3, 1)),
            lambda: shapes.cakes(("round", 4, 5)),
            lambda: shapes.cakes(("round", 13, 1)),
            lambda: shapes.cakes(),
            lambda: shapes.angle(180),
            lambda: shapes.angle(True),
            lambda: shapes.solar_system(("pluto",)),
            lambda: shapes.planet("moon"),
            lambda: shapes.clock(Picture(720), 360, 360, 300, 13, 0),
            lambda: shapes.clock(Picture(720), 360, 360, 300, 3, 0, shade=7),
            lambda: shapes.ruler(Picture(900), 0, 900, 100, 1, Fraction(1, 3), (Fraction(1, 2),)),
            lambda: shapes.strip(Picture(900), 450, 360, 8, 9),
            lambda: shapes.base_ten(Picture(900), 0, 700, 10, 0),
            lambda: shapes.polygon(Picture(900), "p", 450, 360, 200, 2),
        ]
        for index, draw in enumerate(bad):
            with self.subTest(index=index), self.assertRaises(DiagramError):
                draw()


class MeasurementTest(unittest.TestCase):
    """The measurement reads what was drawn, so it catches a drawing that is wrong."""

    def test_unequal_parts_are_caught(self) -> None:
        svg = edited(
            shapes.cakes(("square", 4, 1)).svg(),
            "data-part",
            "cake-1",
            lambda e: e.set("d", e.get("d", "").replace("M", "M 10,10 L", 1)),
        )
        self.assertIn("not equal", " ".join(problems(svg)))

    def test_wrong_shading_is_caught(self) -> None:
        svg = shapes.cakes(("round", 8, 3)).svg().replace('data-shaded="0"', 'data-shaded="1"', 1)
        self.assertIn("4 parts shaded", " ".join(problems(svg)))

    def test_a_wrong_angle_is_caught(self) -> None:
        svg = shapes.angle(46).svg().replace('"degrees": 46', '"degrees": 45')
        self.assertIn("46.0000°", " ".join(problems(svg)))

    def test_planets_out_of_order_are_caught(self) -> None:
        svg = (
            shapes.solar_system(("earth", "mars"))
            .svg()
            .replace('data-planet="earth"', 'data-planet="x"')
            .replace('data-planet="mars"', 'data-planet="earth"')
            .replace('data-planet="x"', 'data-planet="mars"')
        )
        self.assertTrue(problems(svg))

    def test_a_clock_showing_another_time_is_caught(self) -> None:
        svg = clock_at(3, 30).replace('"minute": 30', '"minute": 35')
        self.assertIn("minute hand is 30.00° off", " ".join(problems(svg)))

    def test_an_uneven_ruler_and_a_misplaced_label_are_caught(self) -> None:
        moved = edited(ruler(), "data-value", "1/4", lambda e: e.set("d", "M420,260 L420,300"))
        self.assertIn("not evenly spaced", " ".join(problems(moved)))
        label = edited(ruler(), "data-at", "ruler", lambda e: e.set("x", "90"))
        self.assertIn("not under its tick", " ".join(problems(label)))

    def test_a_hidden_or_missing_counter_is_caught(self) -> None:
        svg = on(640, lambda p: shapes.base_ten(p, 40, 680, 4, 6))
        missing = svg.replace('"count": 6', '"count": 7')
        self.assertIn("6 drawn, 7 asked", " ".join(problems(missing)))
        # Move the second loose cube onto the first.
        root = ET.fromstring(svg)
        cubes = [e for e in root.iter() if e.get("data-count") == "ones"]
        cubes[1].set("x", cubes[0].get("x", ""))
        cubes[1].set("y", cubes[0].get("y", ""))
        self.assertIn("mostly hidden", " ".join(problems(ET.tostring(root, "unicode"))))

    def test_a_plate_with_another_number_of_chocolates_is_caught(self) -> None:
        svg = on(shapes.plates_width(3), lambda p: shapes.plates(p, "plates", 3, 4))
        self.assertEqual([], problems(svg))
        ET.register_namespace("", "http://www.w3.org/2000/svg")
        root = ET.fromstring(svg)
        second = next(e for e in root.iter() if e.get("data-count") == "plates-2")
        second.set("data-count", "plates-1")  # one chocolate moves to the first plate's count
        found = " ".join(problems(ET.tostring(root, "unicode")))
        self.assertIn("plates-1: 5 drawn, 4 asked", found)
        self.assertIn("plates-2: 3 drawn, 4 asked", found)

    def test_a_polygon_with_unequal_sides_is_caught(self) -> None:
        svg = edited(
            on(720, lambda p: shapes.polygon(p, "square", 360, 360, 250, 4)),
            "data-polygon",
            "square",
            lambda e: e.set("d", "M110,110 L610,110 L610,610 L110,500 Z"),
        )
        self.assertIn("not equal", " ".join(problems(svg)))

    def test_labels_hold_only_numbers_in_the_bundled_font_never_the_answer(self) -> None:
        svg = clock_at(12, 15)
        self.assertEqual(problems(svg, answer="1/4"), [])
        self.assertIn("gives the answer away", " ".join(problems(svg, answer="3")))
        worded = svg.replace(">12<", ">midi<")
        self.assertIn("more than digits", " ".join(problems(worded)))
        other_font = svg.replace('font-family="Andika"', 'font-family="Arial"', 1)
        self.assertIn("bundled font", " ".join(problems(other_font)))

    def test_charts_and_tables_are_measured(self) -> None:
        chart = on(820, lambda p: shapes.bar_chart(p, 20, 660, (3, 5, 2, 4), 6, 1))
        # An axis lists every value, so its labels may include the answer; a free label may not.
        self.assertEqual(problems(chart, answer="5"), [])
        taller = edited(chart, "data-bar", "bars", lambda e: e.set("height", "400"))
        self.assertIn("off by", " ".join(problems(taller)))
        cells = (("+", "1"), ("10", "11"))
        grid = on(600, lambda p: shapes.table(p, 40, 200, cells))
        self.assertEqual(problems(grid), [])
        self.assertIn("reads '12'", " ".join(problems(grid.replace(">11<", ">12<"))))

    def test_a_picture_without_facts_is_caught(self) -> None:
        self.assertIn("no fact", " ".join(problems(Picture(100).svg())))


PROGRAM = """\
from clay import Picture
from diagram_shapes import strip

ASKS = "A strip of 4 equal cells, 1 dark."
YEAR = "P3"
ANSWER = "1/4"


def draw() -> Picture:
    picture = Picture(600)
    strip(picture, 300, 360, 4, {shaded})
    return picture
"""


class ProgramTest(unittest.TestCase):
    def write(self, folder: Path, name: str, text: str) -> Path:
        path = folder / name
        path.write_text(text)
        return path

    def test_a_program_declares_what_it_asks_and_draws_a_picture(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            program = diagram.load(self.write(Path(folder), "quart.py", PROGRAM.format(shaded=1)))
            self.assertEqual((program.year, program.answer), ("P3", "1/4"))
            self.assertEqual(problems(program.draw(), program.answer), [])

    def test_bad_programs_are_refused(self) -> None:
        bad = {
            "Quart.py": PROGRAM.format(shaded=1),
            "no-asks.py": PROGRAM.format(shaded=1).replace("ASKS", "TOLD"),
            "no-draw.py": "ASKS = 'x'\n",
        }
        with tempfile.TemporaryDirectory() as folder:
            for name, text in bad.items():
                with self.subTest(name=name), self.assertRaises(DiagramError):
                    diagram.load(self.write(Path(folder), name, text))
            wrong = diagram.load(self.write(Path(folder), "wrong.py", "ASKS='x'\ndraw=lambda: 1\n"))
            with self.assertRaises(DiagramError):
                wrong.draw()

    def test_draw_logs_each_program_and_verify_redraws_and_measures_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            source = self.write(Path(folder), "quart.py", PROGRAM.format(shaded=1))
            review = Path(folder) / "review"
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw([source], review)
                diagram.verify(review)
            log = json.loads((review / "review.json").read_text())
            entry = log["diagrams/quart.webp"]
            self.assertEqual(entry["program"], "diagrams/quart.py")
            self.assertEqual(
                entry["programSha256"], hashlib.sha256(source.read_bytes()).hexdigest()
            )
            self.assertEqual((entry["year"], entry["answer"]), ("P3", "1/4"))
            self.assertTrue((review / "diagrams/quart.webp").read_bytes().startswith(b"RIFF"))

            copy = review / "diagrams/quart.py"
            copy.write_text(PROGRAM.format(shaded=2))
            with contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(DiagramError):
                diagram.verify(review)
            self.assertIn("program differs", out.getvalue())

    def test_every_example_program_draws_and_measures_clean(self) -> None:
        examples = sorted((diagram.REPO / "scripts/diagram_examples").glob("*.py"))
        self.assertGreaterEqual(len(examples), 6)
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            diagram.draw(examples, Path(folder))
            diagram.verify(Path(folder))

    def test_the_bundled_programs_redraw_their_approved_pictures(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            diagram.verify(None)


class ApprovalTest(unittest.TestCase):
    """Approval commits a code-drawn picture's program, and the build checks its hash."""

    def test_approve_commits_the_program_and_check_guards_it(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            art = root / "app/src/main/assets/art"
            for asset in game_art.ASSETS:
                (art / "argile").mkdir(parents=True, exist_ok=True)
                (art / f"argile/{asset}.webp").write_bytes(b"RIFF" + asset.encode())
            (art / "manifest.json").write_text(
                json.dumps(
                    {
                        f"argile/{asset}.webp": {
                            "sha256": game_art.digest(art / f"argile/{asset}.webp")
                        }
                        for asset in game_art.ASSETS
                    }
                )
            )
            source = root / "quart.py"
            source.write_text(PROGRAM.format(shaded=1))
            review = root / "review"
            with contextlib.redirect_stdout(io.StringIO()):
                diagram.draw([source], review)
                with (
                    mock.patch.object(game_art, "ART", art),
                    mock.patch.object(game_art, "MANIFEST", art / "manifest.json"),
                ):
                    game_art.approve(review, ["diagrams/quart.webp"])
                game_art.check(art, root / "app/src/main")
            program = root / "app/src/main/diagrams/quart.py"
            self.assertEqual(program.read_text(), PROGRAM.format(shaded=1))

            program.write_text(PROGRAM.format(shaded=2))
            with self.assertRaisesRegex(game_art.ArtError, "Program changed"):
                game_art.check(art, root / "app/src/main")
            (root / "app/src/main/diagrams/extra.py").write_text("")
            with self.assertRaisesRegex(game_art.ArtError, "Program not approved"):
                game_art.check(art, root / "app/src/main")


if __name__ == "__main__":
    unittest.main()
