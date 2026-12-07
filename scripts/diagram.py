#!/usr/bin/env python3
"""Draw worksheet diagrams from exact values, with no Gemini call, and measure what was drawn.

`draw` turns a request file into an SVG and a transparent WebP for each diagram, in the clay style
of the app's pictures, and logs each request in the review folder's review.json. Once reviewed,
`game_art.py approve` bundles the WebP like any other picture. `verify` measures the drawn SVGs for
the review: part areas and shading, angles, and the planets' order, sizes and orbits. `sheet` lays
the pictures out at tablet size, beside any picture they replace.
"""

import argparse
import hashlib
import io
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import drawsvg as dw
import resvg_py
from jsonio import DataError, fields, nonempty, read_json

REPO = Path(__file__).resolve().parents[1]
ART = REPO / "app/src/main/assets/art"
DRAWN_BY = "scripts/diagram.py"
PATH = re.compile(r"diagrams/[a-z0-9]+(?:-[a-z0-9]+)*")
KINDS = ("cakes", "angle", "solar-system", "planet")
COMMON = {"path", "kind", "asks"}

# A picture in a question is 230 dp high on the tablet (240 dpi, so 345 px). Draw at twice that.
HEIGHT = 720
TABLET_HEIGHT = 345

PLANETS = ("mercury", "venus", "earth", "mars", "jupiter", "saturn", "uranus", "neptune")
BODIES = ("sun", *PLANETS)
# Mean radii in km (NASA planetary fact sheet). Only their order is used: drawn sizes are
# hand-picked so small planets stay visible, but must keep the true order of size.
TRUE_RADIUS = {
    "mercury": 2440,
    "venus": 6052,
    "earth": 6371,
    "mars": 3390,
    "jupiter": 69911,
    "saturn": 58232,
    "uranus": 25362,
    "neptune": 24622,
}
# Radius in a 720 px high solar system.
DRAWN_RADIUS = {
    "mercury": 27,
    "venus": 44,
    "earth": 46,
    "mars": 34,
    "jupiter": 116,
    "saturn": 92,
    "uranus": 64,
    "neptune": 61,
}
SATURN_RING = 2.15  # the ring's outer radius, in planet radii
SATURN_TILT = -16

STRAWBERRY = "#f590b0"
VANILLA = "#fff4dc"
CUT = "#9c5a4a"


class DiagramError(Exception):
    """A request that cannot be drawn, or a drawing that does not match its request."""


# ---------------------------------------------------------------------------- requests


def whole(value: Any, location: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise DataError(f"{location}: expected a whole number from {low} to {high}")
    return value


def parse_request(value: Any, location: str) -> dict[str, Any]:
    """Check one request and return it with every default filled in."""
    if not isinstance(value, dict) or value.get("kind") not in KINDS:
        raise DataError(f"{location}: expected an object with a kind from {', '.join(KINDS)}")
    kind = value["kind"]
    optional = {
        "cakes": set(),
        "angle": {"turn", "marker"},
        "solar-system": {"planets"},
        "planet": set(),
    }[kind]
    required = COMMON | {"cakes": {"cakes"}, "angle": {"degrees"}, "planet": {"body"}}.get(
        kind, set()
    )
    fields(value, required, optional | {"year"}, location)
    if not isinstance(value["path"], str) or not PATH.fullmatch(value["path"]):
        raise DataError(f"{location}: path must look like diagrams/a-short-name")
    nonempty(value["asks"], f"{location}.asks")
    request = dict(value)
    if "year" in request:
        nonempty(request["year"], f"{location}.year")
    if kind == "cakes":
        cakes = value["cakes"]
        if not isinstance(cakes, list) or not 1 <= len(cakes) <= 3:
            raise DataError(f"{location}.cakes: expected one to three cakes")
        for index, cake in enumerate(cakes, 1):
            where = f"{location}.cakes[{index}]"
            fields(cake, {"shape", "parts", "highlighted"}, set(), where)
            if cake["shape"] == "round":
                whole(cake["parts"], f"{where}.parts", 2, 12)
            elif cake["shape"] == "square":
                if cake["parts"] not in (2, 4, 8) or isinstance(cake["parts"], bool):
                    raise DataError(f"{where}.parts: a square cake has 2, 4 or 8 parts")
            else:
                raise DataError(f"{where}.shape: expected round or square")
            whole(cake["highlighted"], f"{where}.highlighted", 0, cake["parts"])
    elif kind == "angle":
        whole(value["degrees"], f"{location}.degrees", 1, 179)
        request["turn"] = whole(value.get("turn", 0), f"{location}.turn", 0, 359)
        request["marker"] = value.get("marker", True)
        if not isinstance(request["marker"], bool):
            raise DataError(f"{location}.marker: expected true or false")
    elif kind == "solar-system":
        planets = value.get("planets", list(PLANETS))
        if (
            not isinstance(planets, list)
            or not planets
            or any(planet not in PLANETS for planet in planets)
            or len(set(planets)) != len(planets)
        ):
            raise DataError(f"{location}.planets: expected planet names from {', '.join(PLANETS)}")
        request["planets"] = sorted(planets, key=PLANETS.index)
    elif value["body"] not in BODIES:
        raise DataError(f"{location}.body: expected one of {', '.join(BODIES)}")
    return request


def read_requests(path: Path) -> list[dict[str, Any]]:
    data = read_json(path)
    entries = data.get("diagrams") if isinstance(data, dict) else data
    if not isinstance(entries, list) or not entries:
        raise DataError(f"{path}: expected a list of diagram requests, or {{'diagrams': [...]}}")
    requests = [parse_request(entry, f"{path}[{index}]") for index, entry in enumerate(entries, 1)]
    paths = [request["path"] for request in requests]
    if len(set(paths)) != len(paths):
        raise DataError(f"{path}: two requests share a path")
    return requests


# ---------------------------------------------------------------------------- clay style


def number(value: float) -> str:
    """Coordinates with three decimals, so the SVG text is the same on every run."""
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


def clay_filter(
    fid: str,
    soften: float,
    relief: float,
    seed: int,
    grain: float,
    lumps: float,
    shine: float,
    mottle: float,
) -> dw.Raw:
    """Matte modelling clay: rounded, lit edges from the shape's blurred outline, a faint lumpy
    surface from fixed noise, and a soft sheen. It shades the shape and never moves its edge.

    soften is how far in from the edge the clay rounds over, relief how high it rises there,
    grain how high the lumps are and lumps how wide, all in pixels; shine is the sheen's
    strength. mottle lightens and darkens the clay by up to that share along the same lumps:
    large lumps read better as mottling than as lit bumps, which 8-bit lighting draws as
    contour lines."""
    height = relief + grain
    return dw.Raw(
        f'<filter id="{fid}" x="-10%" y="-10%" width="120%" height="120%"'
        ' color-interpolation-filters="sRGB">'
        f'<feGaussianBlur in="SourceAlpha" stdDeviation="{number(soften)}" result="soft"/>'
        f'<feTurbulence type="fractalNoise" baseFrequency="{number(1 / lumps)}" numOctaves="3"'
        f' seed="{seed}" result="noise"/>'
        '<feColorMatrix in="noise" type="matrix"'
        ' values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 1 0 0 0 0" result="lumps"/>'
        # The bump map stays within 0..1, so the lumps never flatten where the clay is thickest.
        '<feComposite in="soft" in2="lumps" operator="arithmetic"'
        f' k2="{number(relief / height)}" k3="{number(grain / height)}" result="bump"/>'
        f'<feDiffuseLighting in="bump" surfaceScale="{number(height)}" diffuseConstant="1"'
        ' lighting-color="#ffffff" result="light">'
        '<feDistantLight azimuth="225" elevation="52"/></feDiffuseLighting>'
        f'<feSpecularLighting in="bump" surfaceScale="{number(height)}" specularConstant="{number(shine)}"'
        ' specularExponent="16" lighting-color="#ffffff" result="shine">'
        '<feDistantLight azimuth="225" elevation="62"/></feSpecularLighting>'
        '<feColorMatrix in="noise" type="matrix"'
        ' values="1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 0 0 0 0 1" result="grey"/>'
        '<feComposite in="SourceGraphic" in2="grey" operator="arithmetic"'
        f' k1="{number(2 * mottle)}" k2="{number(1 - mottle)}" result="mottled"/>'
        '<feComposite in="mottled" in2="light" operator="arithmetic" k1="0.72" k2="0.45"'
        ' result="lit"/>'
        '<feComposite in="shine" in2="SourceAlpha" operator="in" result="sheen"/>'
        '<feComposite in="lit" in2="sheen" operator="arithmetic" k2="1" k3="0.4" result="clay"/>'
        '<feComposite in="clay" in2="SourceAlpha" operator="in"/>'
        "</filter>"
    )


def shared_defs(drawing: dw.Drawing) -> None:
    drawing.append_def(
        dw.Raw(
            '<filter id="shadow" x="-30%" y="-30%" width="160%" height="160%">'
            '<feGaussianBlur stdDeviation="9"/></filter>'
            '<radialGradient id="ball" cx="0.36" cy="0.3" r="0.78">'
            '<stop offset="0" stop-color="#ffffff" stop-opacity="0.32"/>'
            '<stop offset="0.32" stop-color="#ffffff" stop-opacity="0"/>'
            '<stop offset="0.7" stop-color="#000000" stop-opacity="0"/>'
            '<stop offset="1" stop-color="#000000" stop-opacity="0.4"/>'
            "</radialGradient>"
        )
    )


class Clay:
    """Hands out one clay filter per size of shape, since the rounding depends on size."""

    def __init__(self, drawing: dw.Drawing) -> None:
        self.drawing = drawing
        self.made: set[str] = set()

    def __call__(
        self,
        soften: float,
        seed: int = 7,
        grain: float = 1.0,
        relief: float = 0.9,
        lumps: float = 22,
        shine: float = 0.4,
        mottle: float = 0,
    ) -> str:
        """A clay filter rounding over `soften` pixels from the edge, rising `relief` times that,
        with lumps `grain` pixels high and about `lumps` pixels wide."""
        values = (soften, seed, grain, relief, lumps, shine, mottle)
        fid = "clay-" + "-".join(number(v).replace(".", "_") for v in values)
        if fid not in self.made:
            self.made.add(fid)
            self.drawing.append_def(
                clay_filter(fid, soften, soften * relief, seed, grain, lumps, shine, mottle)
            )
        return f"url(#{fid})"


def shadow(cx: float, cy: float, rx: float, ry: float, opacity: float = 0.2) -> dw.Ellipse:
    return dw.Ellipse(cx, cy, rx, ry, fill="#4a3a5a", fill_opacity=opacity, filter="url(#shadow)")


def bead(clay: Clay, x: float, y: float, r: float, colour: str) -> dw.Group:
    group = dw.Group(filter=clay(r * 0.45, seed=3, grain=0.2))
    group.append(dw.Circle(x, y, r, fill=colour))
    group.append(dw.Circle(x, y, r, fill="url(#ball)"))
    return group


# ---------------------------------------------------------------------------- cakes

CAKE_WIDTH = 720
CAKE_RADIUS = 292
SQUASH = 0.5  # the top seen at a slant: an affine squash, so equal parts keep equal areas
DEPTH = 120
SQUARE_SIDE = 0.8  # half a square's side, in cake radii, so both shapes look the same size
SQUARE_TURN = math.radians(18)  # a square cake turns a little to show two of its sides
SQUARE_EDGE = ((1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1))
SQUARE_CORNERS = ((1, -1), (1, 1), (-1, 1), (-1, -1))
SIDE_BANDS = (("#f6d27c", 0.0, 0.38), ("#a6dcc3", 0.38, 0.6), ("#f6d27c", 0.6, 1.0))
BEADS = ("#b9a6ee", "#7fd3b4", "#ffd86e", "#ffffff")


def part_outline(shape: str, parts: int, index: int) -> list[tuple[float, float]]:
    """A part of the flat top, in unit coordinates (y down), as the corners of a polygon.
    A round part lists its centre and arc ends; `part_path` draws the arc between them."""
    if shape == "round":
        start = -90 + 360 * index / parts
        corners = [(0.0, 0.0)]
        for step in range(3):
            angle = math.radians(start + 360 / parts * step / 2)
            corners.append((math.cos(angle), math.sin(angle)))
        return corners
    reach = 8 // parts
    return [(0.0, 0.0)] + [
        (float(x), float(y))
        for x, y in (SQUARE_EDGE[(index * reach + step) % 8] for step in range(reach + 1))
    ]


def on_top(shape: str, point: tuple[float, float], cx: float, cy: float) -> tuple[float, float]:
    """Where a point of the flat top lands in the picture. Turning, scaling and squashing are
    affine, so every part keeps its share of the top's area."""
    x, y = point
    if shape == "square":
        turn = SQUARE_TURN
        x, y = (
            SQUARE_SIDE * (x * math.cos(turn) - y * math.sin(turn)),
            SQUARE_SIDE * (x * math.sin(turn) + y * math.cos(turn)),
        )
    return cx + CAKE_RADIUS * x, cy + CAKE_RADIUS * SQUASH * y


def part_path(shape: str, outline: list[tuple[float, float]], cx: float, cy: float) -> str:
    def at(point: tuple[float, float]) -> str:
        x, y = on_top(shape, point, cx, cy)
        return f"{number(x)},{number(y)}"

    if shape == "round":
        # Two arcs of half the part each, so a half cake never needs an ambiguous 180° arc.
        radii = f"{number(CAKE_RADIUS)},{number(CAKE_RADIUS * SQUASH)}"
        centre, first, middle, last = outline
        return f"M{at(centre)} L{at(first)} A{radii} 0 0 1 {at(middle)} A{radii} 0 0 1 {at(last)} Z"
    return "M" + " L".join(at(point) for point in outline) + " Z"


def bead_spots(outline: list[tuple[float, float]], count: int) -> Iterator[tuple[float, float]]:
    """Points well inside a convex part: between its centroid and its corners."""
    cx = sum(x for x, _ in outline) / len(outline)
    cy = sum(y for _, y in outline) / len(outline)
    yield cx, cy
    for x, y in outline[1 : 1 + count - 1]:
        yield cx + 0.55 * (x - cx), cy + 0.55 * (y - cy)


def side_faces(shape: str, cx: float, cy: float, top: float, bottom: float) -> list[str]:
    """The visible sides of the cake, between two depths below the top's rim."""
    r, ry = CAKE_RADIUS, CAKE_RADIUS * SQUASH
    if shape == "round":
        return [
            f"M{number(cx - r)},{number(cy + top)} L{number(cx - r)},{number(cy + bottom)}"
            f" A{number(r)},{number(ry)} 0 0 0 {number(cx + r)},{number(cy + bottom)}"
            f" L{number(cx + r)},{number(cy + top)}"
            f" A{number(r)},{number(ry)} 0 0 1 {number(cx - r)},{number(cy + top)} Z"
        ]
    corners = [on_top(shape, corner, cx, cy) for corner in SQUARE_CORNERS]
    faces = []
    for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1], strict=True):
        if x1 < x0:  # an edge drawn right to left faces the viewer (corners go clockwise)
            faces.append(
                f"M{number(x0)},{number(y0 + top)} L{number(x1)},{number(y1 + top)}"
                f" L{number(x1)},{number(y1 + bottom)} L{number(x0)},{number(y0 + bottom)} Z"
            )
    return faces


def top_reach(shape: str) -> float:
    """How far the top reaches above its centre, in pixels."""
    if shape == "round":
        return CAKE_RADIUS * SQUASH
    return -min(on_top(shape, corner, 0, 0)[1] for corner in SQUARE_CORNERS)


def cake(drawing: dw.Drawing, clay: Clay, number_: int, spec: dict[str, Any], cx: float) -> None:
    shape, parts, shaded = spec["shape"], spec["parts"], spec["highlighted"]
    r, ry = CAKE_RADIUS, CAKE_RADIUS * SQUASH
    above = top_reach(shape)
    plate_rx, plate_ry = r * 1.16, ry * 1.16
    # Centre the whole cake, plate included, in the picture's height.
    cy = (HEIGHT - (above + DEPTH + plate_ry)) / 2 + above
    plate_y = cy + DEPTH
    drawing.append(shadow(cx + 16, plate_y + plate_ry * 0.55, plate_rx * 0.98, plate_ry * 0.5))
    plate = dw.Group(filter=clay(14, seed=11, grain=0.5))
    plate.append(dw.Ellipse(cx, plate_y, plate_rx, plate_ry, fill="#f4f1f6"))
    plate.append(dw.Ellipse(cx, plate_y - 4, plate_rx * 0.86, plate_ry * 0.84, fill="#ebe6ef"))
    drawing.append(plate)
    for colour, start, end in SIDE_BANDS:
        for face in side_faces(shape, cx, cy, start * DEPTH, end * DEPTH):
            band = dw.Group(filter=clay(9, seed=5))
            band.append(dw.Path(face, fill=colour))
            drawing.append(band)
    beads = 0
    for index in range(parts):
        outline = part_outline(shape, parts, index)
        highlighted = index < shaded
        piece = dw.Group(filter=clay(7, seed=9, grain=0.5, relief=0.7))
        piece.append(
            dw.Path(
                part_path(shape, outline, cx, cy),
                fill=STRAWBERRY if highlighted else VANILLA,
                stroke=CUT,
                stroke_width=3,
                stroke_opacity=0.7,
                stroke_linejoin="round",
                data_cake=str(number_),
                data_part=str(index + 1),
            )
        )
        drawing.append(piece)
        if highlighted:
            count = 2 if parts > 8 else 3
            for point in bead_spots(outline, count):
                x, y = on_top(shape, point, cx, cy)
                drawing.append(bead(clay, x, y, 11, BEADS[beads % len(BEADS)]))
                beads += 1
    if shape == "square" and parts == 8:
        # Like the app's cakes: thicker diagonals group the eighths into quarters.
        for first, second in (
            (SQUARE_CORNERS[0], SQUARE_CORNERS[2]),
            (SQUARE_CORNERS[1], SQUARE_CORNERS[3]),
        ):
            (x0, y0), (x1, y1) = on_top(shape, first, cx, cy), on_top(shape, second, cx, cy)
            groove = dw.Group(filter=clay(3, seed=6, grain=0.3))
            groove.append(
                dw.Line(x0, y0, x1, y1, stroke=CUT, stroke_width=6, stroke_linecap="butt")
            )
            drawing.append(groove)


def cakes_drawing(request: dict[str, Any]) -> dw.Drawing:
    specs = request["cakes"]
    drawing = dw.Drawing(CAKE_WIDTH * len(specs), HEIGHT)
    shared_defs(drawing)
    clay = Clay(drawing)
    for index, spec in enumerate(specs):
        cake(drawing, clay, index + 1, spec, CAKE_WIDTH * (index + 0.5))
    return drawing


# ---------------------------------------------------------------------------- angle

ROD = "#f08a5d"
ROD_WIDTH = 30
ANGLE_WIDTH = 1200  # the widest an angle picture gets


def angle_drawing(request: dict[str, Any]) -> dw.Drawing:
    """Two clay rods from one corner, the second exactly `degrees` anticlockwise of the first."""
    degrees, turn = request["degrees"], request["turn"]
    length, mark = 1.0, 0.27
    directions = [math.radians(turn), math.radians(turn + degrees)]
    ends = [(length * math.cos(a), -length * math.sin(a)) for a in directions]
    xs = [0.0] + [x for x, _ in ends]
    ys = [0.0] + [y for _, y in ends]
    pad = 70
    span_x, span_y = max(max(xs) - min(xs), 0.3), max(max(ys) - min(ys), 0.3)
    scale = min((ANGLE_WIDTH - 2 * pad) / span_x, (HEIGHT - 2 * pad) / span_y)
    width = max(HEIGHT, round(scale * span_x + 2 * pad))
    vx = width / 2 - scale * (max(xs) + min(xs)) / 2
    vy = HEIGHT / 2 - scale * (max(ys) + min(ys)) / 2
    drawing = dw.Drawing(width, HEIGHT)
    shared_defs(drawing)
    clay = Clay(drawing)
    if request["marker"]:
        size = mark * scale
        a, b = ((vx + size * math.cos(d), vy - size * math.sin(d)) for d in directions)
        marker = dw.Group(filter=clay(size * 0.4, seed=2, grain=0.5))
        if degrees == 90:
            corner = (a[0] + b[0] - vx, a[1] + b[1] - vy)
            square = [(vx, vy), a, corner, b]
            marker.append(dw.Lines(*[c for p in square for c in p], close=True, fill="#ffe08a"))
        else:
            marker.append(
                dw.Path(
                    f"M{number(vx)},{number(vy)} L{number(a[0])},{number(a[1])}"
                    f" A{number(size)},{number(size)} 0 0 0 {number(b[0])},{number(b[1])} Z",
                    fill="#ffe08a",
                )
            )
        drawing.append(marker)
    for index, (x, y) in enumerate(ends, 1):
        drawing.append(
            dw.Line(
                vx + 8,
                vy + 12,
                vx + scale * x + 8,
                vy + scale * y + 12,
                stroke="#4a3a5a",
                stroke_opacity=0.18,
                stroke_width=ROD_WIDTH,
                stroke_linecap="round",
                filter="url(#shadow)",
            )
        )
        rod = dw.Group(filter=clay(ROD_WIDTH, seed=4 + index))
        rod.append(
            dw.Line(
                vx,
                vy,
                vx + scale * x,
                vy + scale * y,
                stroke=ROD,
                stroke_width=ROD_WIDTH,
                stroke_linecap="round",
                data_ray=str(index),
            )
        )
        drawing.append(rod)
    drawing.append(bead(clay, vx, vy, ROD_WIDTH * 0.75, "#b9a6ee"))
    return drawing


# ---------------------------------------------------------------------------- planets


def scattered(seed: str, count: int) -> Iterator[tuple[float, float, float]]:
    """Fixed pseudo-random (angle, distance, size) triples, the same on every run."""
    state = int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16)
    for _ in range(count):
        values = []
        for _ in range(3):
            state = (1103515245 * state + 12345) % 2**31
            values.append(state / 2**31)
        yield values[0] * 2 * math.pi, values[1], values[2]


def blob(cx: float, cy: float, r: float, points: list[tuple[float, float]], colour: str) -> dw.Path:
    """A smooth closed lump through points given in planet radii."""
    corners = [(cx + x * r, cy + y * r) for x, y in points]
    path = dw.Path(fill=colour)
    mids = [
        ((x0 + x1) / 2, (y0 + y1) / 2)
        for (x0, y0), (x1, y1) in zip(corners, corners[1:] + corners[:1], strict=True)
    ]
    path.M(*mids[-1])
    for corner, mid in zip(corners, mids, strict=True):
        path.Q(*corner, *mid)
    return path.Z()


def craters(
    name: str, cx: float, cy: float, r: float, count: int, lip: str, bowl: str
) -> list[Any]:
    """Pressed-in dents spread over the whole face: a dark bowl inside a raised lip. A golden-angle
    spiral keeps them apart; the seed only varies their sizes."""
    shapes: list[Any] = []
    for index, (wobble, nudge, size) in enumerate(scattered(name, count)):
        d = r * min(0.82, 0.8 * math.sqrt((index + 0.5) / count) + 0.12 * (nudge - 0.5))
        angle = index * 2.39996 + len(name) + 0.4 * math.sin(wobble)
        x, y, cr = cx + d * math.cos(angle), cy + d * math.sin(angle), (0.04 + 0.16 * size**2) * r
        shapes.append(dw.Circle(x, y, cr, fill=bowl, stroke=lip, stroke_width=0.35 * cr))
    return shapes


# Earth seen over Africa and Europe, with South America at the edge, in planet radii.
LAND, DESERT = "#5fbb5b", "#a8875a"
EARTH = (
    (  # Africa
        [
            (-0.36, -0.2),
            (-0.24, -0.3),
            (0.05, -0.34),
            (0.22, -0.3),
            (0.38, -0.27),
            (0.48, -0.12),
            (0.58, 0.0),
            (0.7, -0.02),
            (0.6, 0.18),
            (0.52, 0.32),
            (0.48, 0.5),
            (0.36, 0.62),
            (0.22, 0.72),
            (0.12, 0.58),
            (0.08, 0.36),
            (0.02, 0.14),
            (-0.14, 0.08),
            (-0.32, 0.04),
            (-0.42, -0.08),
        ],
        LAND,
    ),
    (  # Europe
        [
            (-0.34, -0.42),
            (-0.2, -0.42),
            (-0.1, -0.5),
            (0.04, -0.44),
            (0.12, -0.36),
            (0.16, -0.44),
            (0.28, -0.42),
            (0.46, -0.38),
            (0.62, -0.46),
            (0.66, -0.66),
            (0.4, -0.8),
            (0.14, -0.86),
            (0.02, -0.74),
            (-0.1, -0.64),
            (-0.22, -0.56),
            (-0.32, -0.52),
        ],
        LAND,
    ),
    (  # Arabia
        [(0.5, -0.24), (0.7, -0.22), (0.84, -0.06), (0.72, 0.02), (0.6, -0.08)],
        DESERT,
    ),
    (  # South America
        [
            (-0.94, 0.02),
            (-0.78, 0.04),
            (-0.64, 0.18),
            (-0.66, 0.36),
            (-0.76, 0.52),
            (-0.86, 0.66),
            (-0.95, 0.4),
        ],
        LAND,
    ),
    (  # the Sahara
        [
            (-0.3, -0.18),
            (-0.1, -0.26),
            (0.2, -0.24),
            (0.4, -0.18),
            (0.34, -0.04),
            (0.06, -0.02),
            (-0.24, -0.04),
        ],
        DESERT,
    ),
)


VENUS_SWIRLS = (
    (-0.64, 0.34, "#d4ad60"),
    (-0.26, -0.32, "#fff6dc"),
    (0.08, 0.36, "#cfa458"),
    (0.44, -0.28, "#fff6dc"),
    (0.72, 0.22, "#d4ad60"),
)


def planet_surface(name: str, cx: float, cy: float, r: float) -> list[Any]:
    shapes: list[Any] = []
    if name == "mercury":
        shapes.append(dw.Circle(cx, cy, r, fill="#aaa5a9"))
        shapes += craters(name, cx, cy, r, 13, "#c4bfc3", "#77717a")
    elif name == "venus":
        shapes.append(dw.Circle(cx, cy, r, fill="#ecc785"))
        # Thick clouds: curved, swirling streaks rather than straight bands.
        for k, (y, bend, colour) in enumerate(VENUS_SWIRLS):
            streak = dw.Path(
                fill="none",
                stroke=colour,
                stroke_width=0.2 * r,
                stroke_linecap="round",
                stroke_opacity=1,
            )
            x0 = cx + (-0.95 + 0.12 * (k % 2)) * r
            streak.M(x0, cy + y * r).C(
                cx - 0.4 * r,
                cy + (y + bend) * r,
                cx + 0.3 * r,
                cy + (y - bend) * r,
                cx + 0.95 * r,
                cy + (y - 0.1) * r,
            )
            shapes.append(streak)
    elif name == "earth":
        shapes.append(dw.Circle(cx, cy, r, fill="#3b8fde"))
        for outline, colour in EARTH:
            shapes.append(blob(cx, cy, r, outline, colour))
        for x, y, w in (
            (-0.1, -0.9, 0.34),
            (0.5, 0.82, 0.3),
            (-0.5, -0.62, 0.2),
            (0.82, 0.3, 0.16),
        ):
            puff = dw.Group(fill="#ffffff")
            for dx, dy, size in ((-0.6, 0.02, 0.3), (0, -0.03, 0.44), (0.6, 0.02, 0.34)):
                puff.append(dw.Circle(cx + (x + dx * w) * r, cy + (y + dy) * r, size * w * r))
            shapes.append(puff)
    elif name == "mars":
        shapes.append(dw.Circle(cx, cy, r, fill="#c9572f"))
        shapes.append(
            blob(
                cx,
                cy,
                r,
                [(-0.6, -0.1), (-0.1, -0.3), (0.4, -0.05), (0.1, 0.25), (-0.4, 0.3)],
                "#a8401f",
            )
        )
        shapes += craters(name, cx, cy, r, 8, "#dc7a52", "#933619")
        # A small white polar cap, inside the ball near its top.
        shapes.append(
            blob(
                cx,
                cy - 0.74 * r,
                r,
                [
                    (-0.3, 0.0),
                    (-0.18, -0.1),
                    (0.04, -0.13),
                    (0.26, -0.08),
                    (0.32, 0.03),
                    (0.1, 0.09),
                    (-0.16, 0.08),
                ],
                "#f8e8de",
            )
        )
    elif name == "jupiter":
        shapes.append(dw.Circle(cx, cy, r, fill="#ecd0a8"))
        bands = ("#c88654", "#f7e8cf", "#b56a43", "#f4d9b3", "#c88654", "#f7e8cf", "#d39b6b")
        for k, colour in enumerate(bands):
            y = cy - r + (k + 1) * 2 * r / (len(bands) + 1)
            wave = 0.03 * r * (1 if k % 2 else -1)
            shapes.append(
                blob(
                    cx,
                    y,
                    r,
                    [
                        (-1.2, -0.09),
                        (-0.4, -0.09 - wave / r),
                        (0.4, -0.08 + wave / r),
                        (1.2, -0.09),
                        (1.2, 0.08),
                        (0.4, 0.09 + wave / r),
                        (-0.4, 0.08 - wave / r),
                        (-1.2, 0.08),
                    ],
                    colour,
                )
            )
        shapes.append(dw.Ellipse(cx + 0.3 * r, cy + 0.38 * r, 0.27 * r, 0.15 * r, fill="#e9b48f"))
        shapes.append(dw.Ellipse(cx + 0.3 * r, cy + 0.38 * r, 0.21 * r, 0.1 * r, fill="#c4432a"))
    elif name == "saturn":
        shapes.append(dw.Circle(cx, cy, r, fill="#e8c47e"))
        for k, colour in enumerate(("#cc9a4e", "#f4dfa8", "#c18a42", "#cc9a4e")):
            y = cy - 0.62 * r + k * 0.4 * r
            shapes.append(dw.Rectangle(cx - r, y - 0.07 * r, 2 * r, 0.14 * r, fill=colour))
    elif name == "uranus":
        shapes.append(dw.Circle(cx, cy, r, fill="#9fdcdf"))
        shapes.append(dw.Rectangle(cx - r, cy - 0.5 * r, 2 * r, 0.2 * r, fill="#b5e7e9"))
        shapes.append(dw.Rectangle(cx - r, cy + 0.15 * r, 2 * r, 0.18 * r, fill="#8bcfd3"))
    elif name == "neptune":
        shapes.append(dw.Circle(cx, cy, r, fill="#355ccb"))
        for k in range(3):
            y = cy - 0.45 * r + k * 0.45 * r
            shapes.append(dw.Rectangle(cx - r, y - 0.06 * r, 2 * r, 0.12 * r, fill="#2e52b8"))
        shapes.append(dw.Ellipse(cx - 0.25 * r, cy + 0.22 * r, 0.24 * r, 0.13 * r, fill="#1b3484"))
        shapes.append(
            dw.Ellipse(
                cx + 0.35 * r, cy - 0.35 * r, 0.16 * r, 0.05 * r, fill="#ffffff", fill_opacity=0.8
            )
        )
    return shapes


def ring_path(cx: float, cy: float, r: float, outer: float, inner: float, colour: str) -> dw.Path:
    """A band of Saturn's ring: an annulus of two ellipses, filled even-odd."""
    path = dw.Path(
        fill=colour,
        fill_rule="evenodd",
        transform=f"rotate({SATURN_TILT} {number(cx)} {number(cy)})",
    )
    for rx in (outer * r, inner * r):
        ry = rx * 0.3
        path.M(cx - rx, cy).A(rx, ry, 0, 1, 0, cx + rx, cy).A(rx, ry, 0, 1, 0, cx - rx, cy).Z()
    return path


RING_BANDS = ((SATURN_RING, 1.78, "#c49c5a"), (1.74, 1.5, "#e8d09a"), (1.46, 1.3, "#a87d42"))


def planet(clay: Clay, name: str, cx: float, cy: float, r: float) -> dw.Group:
    """A clay planet whose ball is the circle (cx, cy, r) marked with data-planet."""
    group = dw.Group()
    group.append(
        dw.Circle(
            cx + 0.1 * r,
            cy + 0.16 * r,
            r * 1.04,
            fill="#4a3a5a",
            fill_opacity=0.22,
            filter="url(#shadow)",
        )
    )
    clip = dw.ClipPath()
    clip.append(dw.Circle(cx, cy, r))
    ball = dw.Group(
        filter=clay(
            r * 0.4, seed=len(name), grain=0, relief=0.12, lumps=r * 0.12, shine=0.2, mottle=0.1
        )
    )
    surface = dw.Group(clip_path=clip)
    base, *features = planet_surface(name, cx, cy, r)
    surface.append(base)
    raised = clay(max(1.5, r * 0.035), seed=5, grain=0.4, relief=1.2, shine=0.2)
    for feature in features:
        # Each mark is its own piece of clay pressed onto the ball, so it stands out a little.
        piece = dw.Group(filter=raised)
        piece.append(feature)
        surface.append(piece)
    ball.append(surface)
    ball.append(dw.Circle(cx, cy, r, fill="url(#ball)", data_planet=name))
    if name != "saturn":
        group.append(ball)
        return group
    # The ring's back half passes behind the ball, its front half in front of it.
    halves = []
    for top in (True, False):
        half = dw.ClipPath()
        half.append(
            dw.Rectangle(
                cx - 3 * r,
                cy - 3 * r if top else cy,
                6 * r,
                3 * r,
                transform=f"rotate({SATURN_TILT} {number(cx)} {number(cy)})",
            )
        )
        ring = dw.Group(clip_path=half)
        for outer, inner, colour in RING_BANDS:
            band = dw.Group(filter=clay(r * 0.06 + 1, seed=13, grain=0.4))
            band.append(ring_path(cx, cy, r, outer, inner, colour))
            ring.append(band)
        halves.append(ring)
    group.append(halves[0])
    group.append(ball)
    group.append(halves[1])
    return group


def sun(clay: Clay, cx: float, cy: float, r: float) -> dw.Group:
    group = dw.Group()
    glow = dw.RadialGradient(cx, cy, r * 1.4)
    glow.add_stop(0.62, "#ffcf55", 0.5)
    glow.add_stop(1, "#ffcf55", 0)
    group.append(dw.Circle(cx, cy, r * 1.4, fill=glow))
    rim = dw.Group(filter=clay(r * 0.1, seed=1))
    edge = dw.Path(fill="#ffa526")
    for step in range(721):
        a = math.radians(step / 2)
        rr = r * (1 + 0.05 * math.sin(18 * a))
        (edge.M if step == 0 else edge.L)(cx + rr * math.cos(a), cy + rr * math.sin(a))
    rim.append(edge.Z())
    group.append(rim)
    body = dw.Group(filter=clay(r * 0.3, seed=2, grain=1.6, relief=0.5))
    body.append(dw.Circle(cx, cy, r * 0.86, fill="#ffc735", data_sun="true"))
    body.append(dw.Circle(cx, cy, r * 0.86, fill="url(#ball)"))
    group.append(body)
    return group


Placed = tuple[str, float, float, float]  # a planet's name, centre and radius


def solar_layout(planets: list[str]) -> tuple[float, float, list[Placed]]:
    """Place each planet on a flattened orbit around a Sun at the left edge.

    Returns the picture's width, the Sun's radius and each planet's (name, x, y, radius). Planets
    sit left to right in order from the Sun, a little above and below the middle line in turn."""
    sun_r = HEIGHT * 0.46
    x = sun_r * 0.5 + 70
    placed: list[Placed] = []
    for index, name in enumerate(planets):
        r = float(DRAWN_RADIUS[name])
        reach = r * SATURN_RING * 0.97 if name == "saturn" else r
        x += reach
        dy = (-1) ** index * min(70.0, HEIGHT / 2 - r - 40)
        placed.append((name, x, HEIGHT / 2 + dy, r))
        x += reach + 46
    return x + 24, sun_r, placed


ORBIT_FLATNESS = 0.42  # minor over major axis of every orbit


def solar_system_drawing(request: dict[str, Any]) -> dw.Drawing:
    width, sun_r, placed = solar_layout(request["planets"])
    drawing = dw.Drawing(width, HEIGHT)
    shared_defs(drawing)
    clay = Clay(drawing)
    sx, sy = -sun_r * 0.5, HEIGHT / 2
    for name, x, y, _ in placed:
        # The orbit through the planet's centre: (dx/a)² + (dy/(k·a))² = 1.
        dx, dy = x - sx, y - sy
        a = math.sqrt(dx**2 + (dy / ORBIT_FLATNESS) ** 2)
        drawing.append(
            dw.Ellipse(
                sx,
                sy,
                a,
                a * ORBIT_FLATNESS,
                fill="none",
                stroke="#a99fcf",
                stroke_width=5,
                stroke_opacity=0.75,
                data_orbit=name,
            )
        )
    drawing.append(sun(clay, sx, sy, sun_r))
    for name, x, y, r in placed:
        drawing.append(planet(clay, name, x, y, r))
    return drawing


def planet_drawing(request: dict[str, Any]) -> dw.Drawing:
    name = request["body"]
    width, height = (800, 480) if name == "saturn" else (640, 640)
    drawing = dw.Drawing(width, height)
    shared_defs(drawing)
    clay = Clay(drawing)
    if name == "sun":
        drawing.append(sun(clay, width / 2, height / 2, height * 0.32))
    elif name == "saturn":
        drawing.append(planet(clay, name, width / 2, height / 2, width * 0.44 / SATURN_RING))
    else:
        drawing.append(planet(clay, name, width / 2, height / 2, height * 0.44))
    return drawing


# ---------------------------------------------------------------------------- output

DRAWERS: dict[str, Callable[[dict[str, Any]], dw.Drawing]] = {
    "cakes": cakes_drawing,
    "angle": angle_drawing,
    "solar-system": solar_system_drawing,
    "planet": planet_drawing,
}


def svg_for(request: dict[str, Any]) -> str:
    svg: str = DRAWERS[request["kind"]](request).as_svg()
    return svg


def raster(svg: str, scale: float = 1.0) -> Any:
    from PIL import Image

    width = round(float(ET.fromstring(svg).get("width", "0")) * scale)
    png = resvg_py.svg_to_bytes(svg_string=svg, width=width, skip_system_fonts=True)
    return Image.open(io.BytesIO(bytes(png))).convert("RGBA")


def webp(svg: str) -> bytes:
    """The bundled picture, cut to what was drawn with a small margin, so the app's picture box
    shows the drawing as large as it fits."""
    picture = raster(svg)
    solid = picture.getchannel("A").point(lambda alpha: 255 if alpha > 8 else 0)
    left, top, right, bottom = solid.getbbox() or (0, 0, *picture.size)
    margin = round(0.03 * max(right - left, bottom - top))
    box = (
        max(0, left - margin),
        max(0, top - margin),
        min(picture.width, right + margin),
        min(picture.height, bottom + margin),
    )
    out = io.BytesIO()
    picture.crop(box).save(out, "WEBP", quality=90, method=4)
    return out.getvalue()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def draw(requests: list[dict[str, Any]], review: Path) -> None:
    """Write each diagram's SVG and WebP to the review folder and log its request."""
    log_path = review / "review.json"
    log: dict[str, Any] = json.loads(log_path.read_text()) if log_path.exists() else {}
    for request in requests:
        svg = svg_for(request)
        target = review / f"{request['path']}.webp"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.with_suffix(".svg").write_text(svg, encoding="utf-8")
        target.write_bytes(webp(svg))
        log[f"{request['path']}.webp"] = {
            "request": request,
            "drawnBy": DRAWN_BY,
            "svgSha256": sha256(svg.encode()),
        }
        print(target)
    review.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------- measuring

SVG_NS = "{http://www.w3.org/2000/svg}"


def marked(root: ET.Element, attribute: str) -> list[ET.Element]:
    return [element for element in root.iter() if element.get(attribute) is not None]


def flat_colour(index: int) -> tuple[int, int, int]:
    """A distinct opaque colour for each of up to 36 parts (3 cakes of 12)."""
    return 40 + index * 6, 250 - index * 6, 128


def measure_cakes(request: dict[str, Any], root: ET.Element) -> list[str]:
    """Fill every drawn part with its own flat colour, render it at twice the size without smoothing and count
    pixels: each part's share of its cake's top and the share that is shaded."""
    problems: list[str] = []
    pieces = marked(root, "data-part")
    plain = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{root.get("width")}"'
        f' height="{root.get("height")}" shape-rendering="crispEdges">'
    ]
    for index, piece in enumerate(pieces):
        red, green, blue = flat_colour(index)
        plain.append(f'<path d="{piece.get("d")}" fill="rgb({red},{green},{blue})"/>')
    plain.append("</svg>")
    flat = raster("".join(plain), 2).convert("RGB")
    tally = {colour: count for count, colour in flat.getcolors(flat.width * flat.height)}
    for number_, spec in enumerate(request["cakes"], 1):
        own = [i for i, piece in enumerate(pieces) if piece.get("data-cake") == str(number_)]
        areas = [tally.get(flat_colour(i), 0) for i in own]
        shares = [area / (sum(areas) or 1) for area in areas]
        shaded = [pieces[i].get("fill") == STRAWBERRY for i in own]
        shaded_share = sum(share for share, on in zip(shares, shaded, strict=True) if on)
        ideal = 1 / spec["parts"]
        if len(own) != spec["parts"]:
            problems.append(f"cake {number_}: {len(own)} parts drawn, {spec['parts']} asked")
        elif sum(shaded) != spec["highlighted"]:
            problems.append(
                f"cake {number_}: {sum(shaded)} parts shaded, {spec['highlighted']} asked"
            )
        elif not all(abs(share - ideal) <= 0.01 * ideal for share in shares):
            problems.append(f"cake {number_}: parts are not equal: {shares}")
        if own:
            print(
                f"  cake {number_}: {spec['shape']}, {len(own)} parts, each"
                f" {min(shares):.4f}–{max(shares):.4f} of the top (ideal {ideal:.4f});"
                f" {sum(shaded)} shaded = {shaded_share:.4f} of the top"
                f" (ideal {spec['highlighted'] * ideal:.4f})"
            )
    return problems


def line_ends(ray: ET.Element) -> tuple[float, float, float, float]:
    """The two ends of a straight path drawn as `M x,y L x,y`."""
    values = [float(v) for v in re.findall(r"-?[\d.]+(?:e-?\d+)?", ray.get("d", ""))]
    if len(values) != 4 or not all(math.isfinite(v) for v in values):
        raise DiagramError(f"a ray is not one straight line: {ray.get('d')!r}")
    return values[0], values[1], values[2], values[3]


def measure_angle(request: dict[str, Any], root: ET.Element) -> list[str]:
    rays = sorted(marked(root, "data-ray"), key=lambda ray: ray.get("data-ray", ""))
    if len(rays) != 2:
        return [f"{len(rays)} rays drawn, 2 expected"]
    ends = [line_ends(ray) for ray in rays]
    if ends[0][:2] != ends[1][:2]:
        return ["the rays do not start at the same corner"]
    first, second = (math.degrees(math.atan2(-(y2 - y1), x2 - x1)) for x1, y1, x2, y2 in ends)
    measured = (second - first) % 360
    print(f"  angle between the rays: {measured:.4f}° (asked {request['degrees']}°)")
    if not abs(measured - request["degrees"]) <= 0.01:
        return [f"angle is {measured:.4f}°, asked {request['degrees']}°"]
    return []


def measure_solar_system(request: dict[str, Any], root: ET.Element) -> list[str]:
    problems: list[str] = []
    width, height = float(root.get("width", 0)), float(root.get("height", 0))
    suns = marked(root, "data-sun")
    orbits = {o.get("data-orbit"): o for o in marked(root, "data-orbit")}
    balls = {b.get("data-planet"): b for b in marked(root, "data-planet")}
    if len(suns) != 1:
        return ["expected one Sun"]
    sx, sy = float(suns[0].get("cx", 0)), float(suns[0].get("cy", 0))
    asked = request["planets"]
    if list(balls) != asked or set(orbits) != set(asked):
        return [f"planets drawn {list(balls)} and orbits {list(orbits)}, asked {asked}"]
    sizes = {}
    for name in asked:
        orbit, ball = orbits[name], balls[name]
        ox, oy = float(orbit.get("cx", 0)), float(orbit.get("cy", 0))
        rx, ry = float(orbit.get("rx", 0)), float(orbit.get("ry", 0))
        x, y, r = (float(ball.get(key, 0)) for key in ("cx", "cy", "r"))
        sizes[name] = r
        if abs(ox - sx) > 0.01 or abs(oy - sy) > 0.01:
            problems.append(f"{name}'s orbit is not centred on the Sun")
        on_orbit = ((x - ox) / rx) ** 2 + ((y - oy) / ry) ** 2
        if abs(on_orbit - 1) > 0.005:
            problems.append(f"{name} is not on its orbit ({on_orbit:.4f})")
        reach = r * SATURN_RING if name == "saturn" else r
        if x - reach < 0 or x + reach > width or y - r < 0 or y + r > height:
            problems.append(f"{name} does not fit in the picture")
    by_orbit = sorted(asked, key=lambda name: float(orbits[name].get("rx", 0)))
    if by_orbit != asked:
        problems.append(f"orbits are in the order {by_orbit}")
    by_size = sorted(asked, key=lambda name: -sizes[name])
    true_size = sorted(asked, key=lambda name: -TRUE_RADIUS[name])
    if by_size != true_size:
        problems.append(f"sizes are in the order {by_size}, true order {true_size}")
    for first, second in zip(asked, asked[1:], strict=False):
        gap = float(balls[second].get("cx", 0)) - float(balls[first].get("cx", 0))
        reach = sum(sizes[n] * (SATURN_RING if n == "saturn" else 1) for n in (first, second))
        if gap < reach * 0.9:
            problems.append(f"{first} and {second} overlap")
    print(
        f"  {len(asked)} orbits, concentric on the Sun; order from the Sun: {', '.join(by_orbit)}"
    )
    print(f"  drawn radii, largest first: {', '.join(f'{n} {sizes[n]:g}' for n in by_size)}")
    return problems


def measure(entry: dict[str, Any], svg: str) -> list[str]:
    request = entry["request"]
    root = ET.fromstring(svg)
    if request["kind"] == "cakes":
        return measure_cakes(request, root)
    if request["kind"] == "angle":
        return measure_angle(request, root)
    if request["kind"] == "solar-system":
        return measure_solar_system(request, root)
    if not marked(root, "data-planet") and not marked(root, "data-sun"):
        return ["no planet drawn"]
    print(f"  one body: {request['body']}")
    return []


def verify(review: Path) -> None:
    """Redraw each logged diagram, check it matches the files, and measure it."""
    log: dict[str, Any] = json.loads((review / "review.json").read_text())
    problems: list[str] = []
    for path, entry in sorted(log.items()):
        if entry.get("drawnBy") != DRAWN_BY:
            continue
        print(path)
        request = parse_request(entry["request"], path)
        svg_path = (review / path).with_suffix(".svg")
        svg = svg_path.read_text(encoding="utf-8")
        found = [f"{path}: {problem}" for problem in measure(entry, svg)]
        if svg != svg_for(request) or sha256(svg.encode()) != entry.get("svgSha256"):
            found.append(f"{path}: the SVG differs from a fresh drawing of its request")
        if not (review / path).exists():
            found.append(f"{path}: the WebP is missing")
        problems += found
        print("  ok" if not found else "\n".join(f"  PROBLEM {problem}" for problem in found))
    if problems:
        raise DiagramError(f"{len(problems)} problem(s)")


# ---------------------------------------------------------------------------- review sheet


def sheet(review: Path, out: Path, compare: list[str]) -> None:
    """Each picture as the tablet shows it (230 dp high, on the white task card), with the
    picture it replaces on the left when given as NEW=OLD (paths under assets/art)."""
    from PIL import Image, ImageDraw, ImageFont

    replaced = dict(item.split("=", 1) for item in compare)
    log: dict[str, Any] = json.loads((review / "review.json").read_text())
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
            picture.thumbnail((1100, TABLET_HEIGHT))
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
    drawing = commands.add_parser("draw", help="draw diagrams from a request file for review")
    drawing.add_argument("requests", type=Path)
    drawing.add_argument("--out", type=Path, required=True, help="the private review folder")
    checking = commands.add_parser("verify", help="measure the drawn diagrams against requests")
    checking.add_argument("review", type=Path)
    showing = commands.add_parser("sheet", help="lay the diagrams out at tablet size")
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
            draw(read_requests(arguments.requests), arguments.out)
        elif arguments.command == "verify":
            verify(arguments.review)
        else:
            sheet(arguments.review, arguments.out, arguments.compare)
    except (DiagramError, DataError, OSError, KeyError, json.JSONDecodeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
