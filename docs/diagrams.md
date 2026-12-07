# Code-drawn diagrams

`scripts/diagram.py` draws a worksheet picture from exact values, with no Gemini call. It writes an
SVG and a transparent WebP in the clay style of the app's pictures ([game art](game-art.md)), and
the WebP is approved and bundled like any other picture. The library choice is recorded in
[diagram library research](diagram-library-research.md): drawsvg draws the SVG, resvg-py renders it.

## Draw or generate

Draw a diagram when the question depends on something measured, counted or placed in the picture:
equal parts, shaded parts, angles, counts, positions or order. An image model gets these wrong, and
each Gemini call costs money. Generate with Gemini only what has nothing exact in it, such as a
game's card picture or a scene.

Each diagram is as exact as its question and the child's year need:

| Kind           | Exact                                                                     | Approximate, but recognisable                          |
| -------------- | ------------------------------------------------------------------------- | ------------------------------------------------------ |
| `cakes`        | 1 to 3 same-size cakes; equal parts; which and how many parts are shaded  | the cake's colours, sprinkles and plate                |
| `angle`        | the angle between two rods, in whole degrees from 1 to 179; a right angle | rod length; the marker's size                          |
| `solar-system` | planets in order from the Sun, each on its own orbit around it            | sizes (true order only); distances; flattened orbits   |
| `planet`       | which body it is                                                          | its colours and surface, enough for a child to name it |

Diagrams carry no words, numbers or labels: the prompt and choices say them, and a picture never
names the answer. A round cake has 2 to 12 parts; a square cake has 2 (one diagonal), 4 (both
diagonals) or 8 parts, cut like the app's `cakeDiagrams`, with thicker diagonals grouping eighths into quarters. Uranus has no ring, so it cannot be
mistaken for Saturn. Because there is no text, the drawer bundles no font and renders with system fonts
turned off. Each picture is drawn on a 720 px tall canvas, twice the 345 px a 230 dp picture box
needs at 240 dpi, before the WebP is cut to the drawing.

## Request a diagram

Write the requests in the private draft folder, one entry per picture:

```json
{
  "diagrams": [
    {
      "path": "diagrams/gateau-rond-3-sur-8",
      "kind": "cakes",
      "year": "P3",
      "asks": "Which fraction of the cake has pink icing? 3 of 8 equal parts.",
      "cakes": [{ "shape": "round", "parts": 8, "highlighted": 3 }]
    },
    {
      "path": "diagrams/angle-45",
      "kind": "angle",
      "degrees": 45,
      "asks": "An angle of exactly 45°."
    },
    {
      "path": "diagrams/systeme-solaire",
      "kind": "solar-system",
      "asks": "The planets in order."
    },
    {
      "path": "diagrams/mars",
      "kind": "planet",
      "body": "mars",
      "asks": "Recognise Mars."
    }
  ]
}
```

`asks` says, in English, what the child must read from the picture; the reviewer judges the
picture against it. An angle may also take `turn` (degrees to turn the first rod, default 0) and
`marker: false`. A solar system may list only some `planets`. `body` is `sun` or a planet's English
name. Name each `path` after what it shows, never after the answer.

## Draw, measure and preview

```sh
uv run --locked scripts/diagram.py draw "$draft/diagrams.json" --out "$review"
uv run --locked scripts/diagram.py verify "$review"
uv run --locked scripts/diagram.py sheet "$review" --out "$review/sheet.png" \
  --compare diagrams/mars.webp=planets/mars.webp
```

`draw` writes each `<path>.svg` and `<path>.webp` to the review folder and logs its request in
`review.json`. The WebP is cut to what was drawn, so the app's picture box shows it as large as
it fits. `verify` redraws every logged request, fails if a file differs from the fresh
drawing, and measures the drawn SVG itself:

- each part's share of its cake top, counted in pixels, and the number and share of shaded parts;
- the angle between the two rods, from their coordinates;
- that every orbit is centred on the Sun and passes through its planet, that the orbits run in
  order, that the drawn sizes keep the planets' true order, and that nothing overlaps or leaves
  the picture.

`sheet` shows each picture 230 dp high on a white task card, as the tablet does, beside the
picture it replaces (`NEW=OLD`, paths under `assets/art`). A changed drawer can't pass `verify`
until its pictures are drawn again.

## Review

Dispatch a fresh reviewer with [the diagram review brief](../.agents/skills/worksheet-to-game/diagram-review.md),
the request file, the `verify` output, the sheet and the year. Record its verdict in the source
review. Fix and redraw after a REJECT; only an APPROVE with no blocking finding is approval.

## Approve and use

```sh
uv run --locked scripts/game_art.py approve "$review" diagrams/gateau-rond-3-sur-8.webp
```

This bundles the WebP in `assets/art/diagrams/` and records its request, `drawnBy` and SHA-256 in
`assets/art/manifest.json`, so anyone can draw it again. A question shows it with
`"picture": {"art": "diagrams/gateau-rond-3-sur-8", "description": "…"}`, described for TalkBack
as in [game mechanics](game-mechanics.md).

## Add a kind

Add its request fields to `parse_request`, a drawer to `DRAWERS`, a measurement to `measure` for
everything exact about it, and tests that a correct drawing measures clean and a wrong one is
caught. Mark measured elements with `data-` attributes; measure their coordinates, not the request.
Keep every random choice seeded, so a request always draws the same picture.
