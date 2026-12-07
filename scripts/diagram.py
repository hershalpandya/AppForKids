#!/usr/bin/env python3
"""Draw worksheet pictures from short programs, with no Gemini call, and measure what was drawn.

Each picture is a program, `<name>.py`, that defines what the child must read from it (ASKS), the
school YEAR, optionally the question's ANSWER, and `draw()`, which returns a `clay.Picture` drawn
with the helpers in `diagram_shapes.py`. Helpers and programs record the facts the question needs
exact; `verify` measures each fact on the drawn SVG (`diagram_measure.py`).

`draw` writes each program's SVG and transparent WebP to a review folder, with a copy of the
program, and logs the program's hash in review.json. Once reviewed, `game_art.py approve` bundles
the WebP and commits the program beside it. `verify` redraws every logged or bundled program and
measures it again. `sheet` lays the pictures out at tablet size, beside any picture they replace.
"""

import argparse
import hashlib
import importlib.util
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from clay import TABLET_HEIGHT, TABLET_WIDTH, DiagramError, Picture, facts_of, webp
from diagram_measure import measure
from game_art import programs_root
from jsonio import DataError, encoded, read_json

REPO = Path(__file__).resolve().parents[1]
ART = REPO / "app/src/main/assets/art"
DRAWN_BY = "scripts/diagram.py"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


@dataclass
class Program:
    name: str
    source: bytes
    asks: str
    year: str | None
    answer: str | None
    module: ModuleType

    @property
    def path(self) -> str:
        """Where the picture lives under assets/art, and the program under its root."""
        return f"diagrams/{self.name}"

    def draw(self) -> str:
        picture = self.module.draw()
        if not isinstance(picture, Picture):
            raise DiagramError(f"{self.name}: draw() must return a clay.Picture")
        svg: str = picture.svg()
        return svg


def text_constant(module: ModuleType, key: str, required: bool) -> str | None:
    value = getattr(module, key, None)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip():
        raise DiagramError(f"{module.__file__}: {key} must be a non-empty string")
    return value


def load(path: Path) -> Program:
    """Run a program file and check what it declares."""
    name = path.stem
    if path.suffix != ".py" or not NAME.fullmatch(name):
        raise DiagramError(f"{path}: name a program like a-short-name.py, after what it shows")
    spec = importlib.util.spec_from_file_location(f"diagram_program_{name.replace('-', '_')}", path)
    if spec is None or spec.loader is None:
        raise DiagramError(f"{path}: cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    if not callable(getattr(module, "draw", None)):
        raise DiagramError(f"{path}: define draw() returning a clay.Picture")
    return Program(
        name,
        path.read_bytes(),
        text_constant(module, "ASKS", True) or "",
        text_constant(module, "YEAR", False),
        text_constant(module, "ANSWER", False),
        module,
    )


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def draw(paths: list[Path], review: Path) -> None:
    """Write each program's SVG and WebP, and a copy of the program, to the review folder, and
    log the program's hash."""
    programs = [load(path) for path in paths]
    names = [program.name for program in programs]
    if len(set(names)) != len(names):
        raise DiagramError("two programs share a name")
    log_path = review / "review.json"
    log: dict[str, Any] = read_json(log_path) if log_path.exists() else {}
    for program in programs:
        svg = program.draw()
        target = review / f"{program.path}.webp"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.with_suffix(".py").write_bytes(program.source)
        target.with_suffix(".svg").write_text(svg, encoding="utf-8")
        target.write_bytes(webp(svg))
        entry = {
            "program": f"{program.path}.py",
            "programSha256": sha256(program.source),
            "asks": program.asks,
            "drawnBy": DRAWN_BY,
            "svgSha256": sha256(svg.encode()),
        }
        if program.year:
            entry["year"] = program.year
        if program.answer:
            entry["answer"] = program.answer
        log[f"{program.path}.webp"] = entry
        print(target)
    log_path.write_bytes(encoded(log))


def check_one(path: str, entry: dict[str, Any], program_file: Path) -> list[str]:
    """Redraw one logged picture from its program, and measure the drawing."""
    found = []
    if not program_file.exists():
        return [f"{path}: its program {entry.get('program')} is missing"]
    if sha256(program_file.read_bytes()) != entry.get("programSha256"):
        # Run only the program that was reviewed.
        return [f"{path}: the program differs from the one logged"]
    program = load(program_file)
    svg = program.draw()
    if sha256(svg.encode()) != entry.get("svgSha256"):
        found.append(f"{path}: a fresh drawing differs from the logged SVG")
    found += [f"{path}: {problem}" for problem in measure(svg, facts_of(svg), program.answer)]
    return found


def verify(review: Path | None) -> None:
    """Redraw every program in the review folder, or every bundled one, and measure it."""
    if review is None:
        log: dict[str, Any] = read_json(ART / "manifest.json")
        root = programs_root(ART)
    else:
        log = read_json(review / "review.json")
        root = review
    problems: list[str] = []
    checked = 0
    for path, entry in sorted(log.items()):
        if entry.get("drawnBy") != DRAWN_BY:
            continue
        print(path)
        checked += 1
        found = check_one(path, entry, root / entry.get("program", ""))
        if review is not None:
            svg_path = (review / path).with_suffix(".svg")
            if not svg_path.exists() or sha256(svg_path.read_bytes()) != entry.get("svgSha256"):
                found.append(f"{path}: the SVG in the review folder differs from the logged one")
            if not (review / path).exists():
                found.append(f"{path}: the WebP is missing")
        problems += found
        print("  ok" if not found else "\n".join(f"  PROBLEM {problem}" for problem in found))
    print(f"{checked} drawn picture(s) checked")
    if problems:
        raise DiagramError(f"{len(problems)} problem(s)")


# ---------------------------------------------------------------------------- review sheet


def sheet(review: Path, out: Path, compare: list[str]) -> None:
    """Each picture as the tablet shows it (at most 230 dp high and as wide as the picture box, on
    the white task card), with the
    picture it replaces on the left when given as NEW=OLD (paths under assets/art)."""
    from PIL import Image, ImageDraw, ImageFont

    replaced = dict(item.split("=", 1) for item in compare)
    log: dict[str, Any] = read_json(review / "review.json")
    if not log:
        raise DiagramError(f"{review} has no drawn pictures")
    pairs: list[tuple[Path | None, Path]] = [
        (ART / replaced[path] if path in replaced else None, review / path) for path in sorted(log)
    ]
    font = ImageFont.load_default(size=22)
    rows = []
    for old, new in pairs:
        tiles = []
        for source in (old, new):
            if source is None:
                continue
            picture = Image.open(source).convert("RGBA")
            picture.thumbnail((TABLET_WIDTH, TABLET_HEIGHT))
            tile = Image.new("RGB", (picture.width + 40, TABLET_HEIGHT + 80), "#ffffff")
            tile.paste(picture, (20, 20 + (TABLET_HEIGHT - picture.height) // 2), picture)
            if source == old:
                caption = f"today: {source.relative_to(ART).as_posix()}"
            else:
                caption = f"code-drawn: {source.relative_to(review).as_posix()}"
            ImageDraw.Draw(tile).text((20, TABLET_HEIGHT + 34), caption, fill="#333333", font=font)
            tiles.append(tile)
        row = Image.new(
            "RGB", (sum(t.width for t in tiles) + 20 * len(tiles), tiles[0].height), "#e9e6ef"
        )
        x = 0
        for tile in tiles:
            row.paste(tile, (x, 0))
            x += tile.width + 20
        rows.append(row)
    page = Image.new(
        "RGB", (max(r.width for r in rows), sum(r.height + 20 for r in rows)), "#e9e6ef"
    )
    y = 0
    for row in rows:
        page.paste(row, (0, y))
        y += row.height + 20
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
    print(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    drawing = commands.add_parser("draw", help="draw programs into a review folder")
    drawing.add_argument("programs", type=Path, nargs="+", help="program files, a-short-name.py")
    drawing.add_argument("--out", type=Path, required=True, help="the private review folder")
    checking = commands.add_parser("verify", help="redraw and measure the drawn pictures")
    where = checking.add_mutually_exclusive_group(required=True)
    where.add_argument("review", type=Path, nargs="?", help="a review folder")
    where.add_argument("--bundled", action="store_true", help="the approved, bundled pictures")
    showing = commands.add_parser("sheet", help="lay the pictures out at tablet size")
    showing.add_argument("review", type=Path)
    showing.add_argument("--out", type=Path, required=True, help="the PNG to write")
    showing.add_argument(
        "--compare",
        action="append",
        default=[],
        metavar="NEW=OLD",
        help="diagrams/x.webp=planets/y.webp: show the picture it replaces",
    )
    arguments = parser.parse_args()
    try:
        if arguments.command == "draw":
            draw(arguments.programs, arguments.out)
        elif arguments.command == "verify":
            verify(None if arguments.bundled else arguments.review)
        else:
            sheet(arguments.review, arguments.out, arguments.compare)
    except (DiagramError, DataError, OSError, KeyError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
