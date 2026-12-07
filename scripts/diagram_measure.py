"""Measure a drawn diagram against the facts it records.

Each fact names elements by their `data-` marks; its measurer reads those elements' coordinates
or renders them flat and counts pixels. Nothing here trusts the program's numbers: a fact says
what must be true, and the measurement checks the drawing. Every picture's labels are checked too.
"""

import math
import re
import xml.etree.ElementTree as ET
from collections.abc import Callable
from fractions import Fraction
from typing import Any

from clay import FONT_FAMILY, raster
from diagram_shapes import SATURN_RING, TRUE_RADIUS

Report = list[str]
SHAPE_ATTRIBUTES = ("d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "points")
# Digits and the few symbols a label may hold: words belong in the prompt, read aloud.
LABEL = re.compile(r"[0-9 ,./:+\-−×÷=<>?½¼¾]+")


def marked(root: ET.Element, attribute: str, value: str | None = None) -> list[ET.Element]:
    return [
        element
        for element in root.iter()
        if element.get(attribute) is not None and (value is None or element.get(attribute) == value)
    ]


def numbers_in(text: str) -> list[float]:
    values = [float(v) for v in re.findall(r"-?\d*\.?\d+(?:e-?\d+)?", text)]
    if not all(math.isfinite(v) for v in values):
        raise ValueError(text)
    return values


def line_ends(element: ET.Element) -> tuple[float, float, float, float]:
    """The two ends of a straight line drawn as `M x,y L x,y`."""
    values = numbers_in(element.get("d", ""))
    if len(values) != 4:
        raise ValueError(f"not one straight line: {element.get('d')!r}")
    return values[0], values[1], values[2], values[3]


def flat_colour(index: int) -> tuple[int, int, int]:
    """A distinct opaque colour for each of up to 200 shapes."""
    return 20 + index, 250 - index, 128


class Areas:
    """Renders marked shapes flat, each in its own colour and with its ancestors' transforms, in
    document order, without smoothing, and counts each shape's pixels."""

    def __init__(self, root: ET.Element) -> None:
        self.root = root
        self.parents = {child: parent for parent in root.iter() for child in parent}

    def wrapped(self, element: ET.Element, colour: tuple[int, int, int]) -> str:
        tag = element.tag.split("}")[-1]
        shape = " ".join(
            f'{key}="{element.get(key)}"'
            for key in SHAPE_ATTRIBUTES
            if element.get(key) is not None
        )
        own = element.get("transform")
        text = f'<{tag} {shape} fill="rgb{colour}"{f' transform="{own}"' if own else ""}/>'
        parent = self.parents.get(element)
        while parent is not None and parent is not self.root:
            if parent.get("transform"):
                text = f'<g transform="{parent.get("transform")}">{text}</g>'
            parent = self.parents.get(parent)
        return text

    def visible(self, elements: list[ET.Element], scale: float = 2) -> list[int]:
        """Each element's visible pixels when all of them are drawn together."""
        body = "".join(self.wrapped(e, flat_colour(i)) for i, e in enumerate(elements))
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.root.get("width")}"'
            f' height="{self.root.get("height")}" shape-rendering="crispEdges">{body}</svg>'
        )
        flat = raster(svg, scale).convert("RGB")
        tally = {colour: count for count, colour in flat.getcolors(flat.width * flat.height)}
        return [tally.get(flat_colour(i), 0) for i in range(len(elements))]


def measure_parts(fact: dict[str, Any], root: ET.Element) -> Report:
    """Equal parts, and exactly the asked number shaded (when the fact asks one)."""
    group, asked, shaded_asked = fact["group"], fact["parts"], fact.get("shaded")
    parts = marked(root, "data-part", group)
    if len(parts) != asked:
        return [f"{group}: {len(parts)} parts drawn, {asked} asked"]
    areas = Areas(root).visible(parts)
    shares = [area / (sum(areas) or 1) for area in areas]
    shaded = [part.get("data-shaded") == "1" for part in parts]
    ideal = 1 / asked
    print(
        f"  {group}: {asked} parts, each {min(shares):.4f}–{max(shares):.4f} of the whole"
        f" (ideal {ideal:.4f}); {sum(shaded)} shaded"
        f" = {sum(s for s, on in zip(shares, shaded, strict=True) if on):.4f}"
    )
    problems = []
    if shaded_asked is not None and sum(shaded) != shaded_asked:
        problems.append(f"{group}: {sum(shaded)} parts shaded, {shaded_asked} asked")
    if not all(abs(share - ideal) <= 0.01 * ideal for share in shares):
        problems.append(f"{group}: parts are not equal: {[round(s, 4) for s in shares]}")
    return problems


def measure_count(fact: dict[str, Any], root: ET.Element) -> Report:
    """The asked number of things, none of them more than a third hidden by another."""
    group, asked = fact["group"], fact["count"]
    things = marked(root, "data-count", group)
    if len(things) != asked:
        return [f"{group}: {len(things)} drawn, {asked} asked"]
    areas = Areas(root)
    together = areas.visible(things)
    alone = [areas.visible([thing])[0] for thing in things]
    shown = [t / (a or 1) for t, a in zip(together, alone, strict=True)]
    print(f"  {group}: {asked} drawn, the least visible shows {min(shown, default=1):.0%}")
    if any(share < 2 / 3 for share in shown):
        return [f"{group}: one is mostly hidden ({min(shown):.0%} shows)"]
    return []


def direction(x1: float, y1: float, x2: float, y2: float) -> float:
    """Degrees anticlockwise from the right, on screen (y down)."""
    return math.degrees(math.atan2(-(y2 - y1), x2 - x1))


def measure_angle(fact: dict[str, Any], root: ET.Element) -> Report:
    group = fact["group"]
    rays = [marked(root, "data-ray", f"{group}:{n}") for n in (1, 2)]
    if any(len(ray) != 1 for ray in rays):
        return [f"{group}: expected two rays"]
    ends = [line_ends(ray[0]) for ray in rays]
    if ends[0][:2] != ends[1][:2]:
        return [f"{group}: the rays do not start at the same corner"]
    measured = (direction(*ends[1]) - direction(*ends[0])) % 360
    print(f"  {group}: the rays make {measured:.4f}° (asked {fact['degrees']}°)")
    if abs(measured - fact["degrees"]) > 0.01:
        return [f"{group}: the angle is {measured:.4f}°, asked {fact['degrees']}°"]
    return []


def measure_clock(fact: dict[str, Any], root: ET.Element) -> Report:
    """Both hands start at the dial's centre and point where hour:minute puts them; the minute
    hand is the longer."""
    group, hour, minute = fact["group"], fact["hour"], fact["minute"]
    dials = marked(root, "data-dial", group)
    hands = {name: marked(root, "data-hand", f"{group}:{name}") for name in ("hour", "minute")}
    if len(dials) != 1 or any(len(found) != 1 for found in hands.values()):
        return [f"{group}: expected one dial and one hour and one minute hand"]
    cx, cy = float(dials[0].get("cx", 0)), float(dials[0].get("cy", 0))
    problems = []
    lengths = {}
    asked = {"hour": (hour % 12) * 30 + minute * 0.5, "minute": minute * 6.0}
    for name, (element,) in hands.items():
        x1, y1, x2, y2 = line_ends(element)
        if abs(x1 - cx) > 0.01 or abs(y1 - cy) > 0.01:
            problems.append(f"{group}: the {name} hand does not start at the centre")
        clockwise = (90 - direction(x1, y1, x2, y2)) % 360
        lengths[name] = math.hypot(x2 - x1, y2 - y1)
        print(f"  {group}: {name} hand at {clockwise:.3f}° from 12 (asked {asked[name]:g}°)")
        off = abs((clockwise - asked[name] + 180) % 360 - 180)
        if off > 0.05:
            problems.append(f"{group}: the {name} hand is {off:.2f}° off")
    if lengths["minute"] <= lengths["hour"] * 1.2:
        problems.append(f"{group}: the minute hand is not clearly longer than the hour hand")
    return problems


def measure_scale(fact: dict[str, Any], root: ET.Element) -> Report:
    """Ticks at the asked values, evenly spaced by value along a straight line, and each label
    under the tick of its value."""
    group = fact["group"]
    ticks = {t.get("data-value", ""): line_ends(t) for t in marked(root, "data-tick", group)}
    if sorted(ticks, key=Fraction) != fact["ticks"] or len(ticks) != len(fact["ticks"]):
        return [f"{group}: ticks drawn at {sorted(ticks)}, asked {fact['ticks']}"]
    values = [Fraction(v) for v in fact["ticks"]]
    xs = [ticks[v][0] for v in fact["ticks"]]
    problems = []
    if (
        any(abs(t[0] - t[2]) > 0.01 for t in ticks.values())
        or len({t[1] for t in ticks.values()}) != 1
    ):
        problems.append(f"{group}: ticks are not upright from one straight edge")
    first, last = values[0], values[-1]
    per_unit = (xs[-1] - xs[0]) / float(last - first)
    worst = max(
        abs(x - (xs[0] + per_unit * float(v - first))) for v, x in zip(values, xs, strict=True)
    )
    print(
        f"  {group}: {len(values)} ticks from {first} to {last}, {per_unit:.2f} px per unit;"
        f" furthest from even spacing {worst:.3f} px"
    )
    if per_unit <= 0 or worst > 0.05:
        problems.append(f"{group}: ticks are not evenly spaced ({worst:.3f} px off)")
    labels = {label.get("data-value", ""): label for label in marked(root, "data-at", group)}
    if sorted(labels, key=Fraction) != sorted(fact["labels"], key=Fraction):
        problems.append(f"{group}: labels {sorted(labels)}, asked {fact['labels']}")
    for value, label in labels.items():
        if value in ticks and abs(float(label.get("x", 0)) - ticks[value][0]) > 0.01:
            problems.append(f"{group}: the label {value} is not under its tick")
        if (label.text or "").strip() != value:
            problems.append(f"{group}: the label at {value} reads {label.text!r}")
    return problems


def measure_orbits(fact: dict[str, Any], root: ET.Element) -> Report:
    problems: Report = []
    width, height = float(root.get("width", 0)), float(root.get("height", 0))
    suns = marked(root, "data-sun")
    orbits = {o.get("data-orbit"): o for o in marked(root, "data-orbit")}
    balls = {b.get("data-planet"): b for b in marked(root, "data-planet")}
    if len(suns) != 1:
        return ["expected one Sun"]
    sx, sy = float(suns[0].get("cx", 0)), float(suns[0].get("cy", 0))
    asked = fact["planets"]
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


def measure_body(fact: dict[str, Any], root: ET.Element) -> Report:
    name = fact["name"]
    found = marked(root, "data-sun") if name == "sun" else marked(root, "data-planet", name)
    others = [
        p.get("data-planet") for p in marked(root, "data-planet") if p.get("data-planet") != name
    ]
    print(f"  one body: {name}")
    if len(found) != 1 or others:
        return [f"expected {name} alone, found {len(found)} and {others}"]
    return []


def measure_polygon(fact: dict[str, Any], root: ET.Element) -> Report:
    group = fact["group"]
    shapes = marked(root, "data-polygon", group)
    if len(shapes) != 1:
        return [f"{group}: expected one polygon"]
    values = numbers_in(shapes[0].get("d", ""))
    corners = list(zip(values[::2], values[1::2], strict=True))
    sides = [math.dist(a, b) for a, b in zip(corners, corners[1:] + corners[:1], strict=True)]
    print(f"  {group}: {len(corners)} corners, sides {min(sides):.2f}–{max(sides):.2f} px")
    problems = []
    if len(corners) != fact["sides"]:
        problems.append(f"{group}: {len(corners)} corners drawn, {fact['sides']} asked")
    elif fact.get("regular") and max(sides) - min(sides) > 0.01:
        problems.append(f"{group}: the sides are not equal")
    return problems


def measure_bars(fact: dict[str, Any], root: ET.Element) -> Report:
    """Every bar stands on one baseline, its height in proportion to its value, and each axis
    label sits at the height of its value."""
    group = fact["group"]
    bars = marked(root, "data-bar", group)
    drawn = [int(b.get("data-value", "-1")) for b in bars]
    if drawn != fact["values"]:
        return [f"{group}: bars drawn for {drawn}, asked {fact['values']}"]
    tops = [float(b.get("y", 0)) for b in bars]
    heights = [float(b.get("height", 0)) for b in bars]
    bottoms = {round(t + h, 3) for t, h in zip(tops, heights, strict=True)}
    problems = []
    if len(bottoms) != 1:
        problems.append(f"{group}: the bars do not share one baseline")
    bottom = bottoms.pop()
    labels = {
        int(e.get("data-value", "-1")): float(e.get("y", 0)) for e in marked(root, "data-at", group)
    }
    if sorted(labels) != fact["axis"]:
        problems.append(f"{group}: axis labels {sorted(labels)}, asked {fact['axis']}")
    top_value = max(fact["axis"])
    per_unit = (bottom - labels.get(top_value, bottom)) / top_value if top_value else 0
    worst = max(
        [abs(h - v * per_unit) for h, v in zip(heights, drawn, strict=True)]
        + [abs(bottom - y - v * per_unit) for v, y in labels.items()]
    )
    print(f"  {group}: {len(bars)} bars {drawn}, {per_unit:.2f} px per unit; worst {worst:.3f} px")
    if per_unit <= 0 or worst > 0.05:
        problems.append(f"{group}: bar heights or axis labels are off by {worst:.3f} px")
    return problems


def measure_table(fact: dict[str, Any], root: ET.Element) -> Report:
    """Each cell holds what the fact says, its label inside the cell."""
    group = fact["group"]
    cells = {e.get("data-cell"): e for e in marked(root, "data-part", group)}
    labels = {e.get("data-cell"): e for e in marked(root, "data-in", group)}
    problems = []
    for r, row in enumerate(fact["cells"]):
        for c, text in enumerate(row):
            key = f"{r},{c}"
            cell, label = cells.get(key), labels.get(key)
            if cell is None:
                problems.append(f"{group}: cell {key} is missing")
                continue
            read = "".join(label.itertext()) if label is not None else ""
            if read != text:
                problems.append(f"{group}: cell {key} reads {read!r}, asked {text!r}")
            if label is not None:
                x, y = float(label.get("x", 0)), float(label.get("y", 0))
                cx, cy = float(cell.get("x", 0)), float(cell.get("y", 0))
                if not (
                    cx < x < cx + float(cell.get("width", 0))
                    and cy < y < cy + float(cell.get("height", 0))
                ):
                    problems.append(f"{group}: the label of cell {key} is outside it")
    print(
        f"  {group}: {len(fact['cells'])} rows of {len(fact['cells'][0])} cells, contents checked"
    )
    return problems


MEASURERS: dict[str, Callable[[dict[str, Any], ET.Element], Report]] = {
    "parts": measure_parts,
    "count": measure_count,
    "angle": measure_angle,
    "clock": measure_clock,
    "scale": measure_scale,
    "orbits": measure_orbits,
    "body": measure_body,
    "polygon": measure_polygon,
    "bars": measure_bars,
    "table": measure_table,
}


def plain(text: str) -> str:
    return re.sub(r"\s+", "", text).replace("−", "-")


def measure_labels(root: ET.Element, answer: str | None) -> Report:
    """Every label is digits or simple symbols in the bundled font, and none but a scale's
    spells the answer."""
    problems = []
    texts = [element for element in root.iter() if element.tag.split("}")[-1] == "text"]
    for text in texts:
        content = "".join(text.itertext())
        if not LABEL.fullmatch(content):
            problems.append(f"the label {content!r} has more than digits and symbols")
        if text.get("font-family") != FONT_FAMILY:
            problems.append(f"the label {content!r} is not in the bundled font")
        # A scale's labels list every value on it: reading the scale is the task, so they may
        # include the answer. A free label never spells it.
        on_scale = text.get("data-at") is not None
        if answer is not None and not on_scale and plain(content) == plain(answer):
            problems.append(f"the label {content!r} gives the answer away")
    if texts:
        print(f"  labels: {', '.join(''.join(t.itertext()) for t in texts)}")
    return problems


def measure(svg: str, facts: list[dict[str, Any]], answer: str | None) -> Report:
    """Every fact measured on the drawing, then its labels."""
    root = ET.fromstring(svg)
    problems: Report = []
    if not facts:
        problems.append("the picture records no fact to measure")
    for fact in facts:
        measurer = MEASURERS.get(fact.get("kind", ""))
        if measurer is None:
            problems.append(f"no measurer for a {fact.get('kind')!r} fact")
            continue
        try:
            problems += measurer(fact, root)
        except (KeyError, ValueError, TypeError) as error:
            problems.append(f"a {fact['kind']} fact cannot be measured: {error}")
    return problems + measure_labels(root, answer)
