"""The clay look of code-drawn pictures, and the Picture a diagram program draws on.

A Picture is an SVG canvas with the app's matte modelling-clay filters, labels in the bundled
Andika font, and the facts its drawing must keep exact. Each fact names elements marked with
`data-` attributes; `diagram_measure.py` measures those elements, never the program's intent.
"""

import io
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

import drawsvg as dw
import resvg_py

REPO = Path(__file__).resolve().parents[1]
FONT = REPO / "scripts/fonts/Andika-Bold.ttf"
FONT_FAMILY = "Andika"
INK = "#4a3a5a"

# A picture in a question is 230 dp high on the tablet (240 dpi, so 345 px). Draw at twice that.
HEIGHT = 720
TABLET_HEIGHT = 345
# The question's picture box is about 760 px wide on the tablet: a wide picture shrinks to fit it.
TABLET_WIDTH = 760


class DiagramError(Exception):
    """A program that cannot be drawn, or a drawing that does not keep its facts."""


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


class Picture:
    """A canvas in the clay look. Draw on it with `add`, write numbers with `label`, and record
    with `fact` what the question needs exact; the facts are written into the SVG."""

    def __init__(self, width: float, height: float = HEIGHT) -> None:
        self.width, self.height = width, height
        self.drawing = dw.Drawing(width, height)
        shared_defs(self.drawing)
        self.clay = Clay(self.drawing)
        self.facts: list[dict[str, Any]] = []

    def add(self, *elements: Any) -> None:
        for element in elements:
            self.drawing.append(element)

    def fact(self, kind: str, **values: Any) -> None:
        self.facts.append({"kind": kind, **values})

    def label(
        self,
        x: float,
        y: float,
        text: str,
        size: float = 64,
        colour: str = INK,
        **marks: str,
    ) -> None:
        """A number or symbol centred on (x, y), in the bundled font. Words belong in the prompt."""
        self.drawing.append(
            dw.Text(
                text,
                size,
                x,
                y,
                fill=colour,
                font_family=FONT_FAMILY,
                font_weight="bold",
                text_anchor="middle",
                dominant_baseline="central",
                data_label="true",
                **marks,
            )
        )

    def svg(self) -> str:
        svg: str = self.drawing.as_svg()
        facts = escape(json.dumps(self.facts, ensure_ascii=False, sort_keys=True))
        return svg.replace("</svg>", f'<metadata id="facts">{facts}</metadata>\n</svg>', 1)


def facts_of(svg: str) -> list[dict[str, Any]]:
    """The facts a drawn SVG says it keeps."""
    root = ET.fromstring(svg)
    for element in root.iter():
        if element.tag.endswith("metadata") and element.get("id") == "facts":
            facts: list[dict[str, Any]] = json.loads(element.text or "[]")
            return facts
    return []


def raster(svg: str, scale: float = 1.0) -> Any:
    from PIL import Image

    width = round(float(ET.fromstring(svg).get("width", "0")) * scale)
    png = resvg_py.svg_to_bytes(
        svg_string=svg, width=width, skip_system_fonts=True, font_files=[str(FONT)]
    )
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
