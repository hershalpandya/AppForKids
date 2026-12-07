# Code-drawn diagrams

A worksheet picture whose question depends on something measured, counted or placed in it is
drawn by a short Python program, not by Gemini. An agent writes one program per picture, using
the shared clay helpers. `scripts/diagram.py` runs it, measures the drawing and writes an SVG and
a transparent WebP in the clay style of the app's pictures ([game art](game-art.md)). The WebP is
approved and bundled like any other picture, and its program is committed beside it. The library
choice is recorded in [diagram library research](diagram-library-research.md): drawsvg draws the
SVG, resvg-py renders it.

## Draw or generate

Draw a picture with code when the question depends on equal parts, shading, counts, angles,
times, positions on a scale, order or sizes. An image model gets these wrong, and each Gemini call
costs money. Generate with Gemini only what has nothing exact in it, such as a game's card picture
or a scene.

A picture is exact where its question needs it and approximate elsewhere. The program records
each exact thing as a **fact**, and `verify` measures every fact on the drawing. Decoration (clay
texture, colours, sprinkles, shadows) stays approximate; the reviewer judges it.

## Write a program

Write the program in the private draft folder, named after what the picture shows, never after
the answer: `bande-8-cases-2-noires.py`.

```python
"""L'atelier des fractions, question 3: a strip of 8 equal cells, 2 of them dark."""

from clay import Picture
from diagram_shapes import strip

ASKS = "A strip of 8 equal square cells, the first 2 dark: which fraction in eighths is dark?"
YEAR = "P3"
ANSWER = "2/8"


def draw() -> Picture:
    picture = Picture(1120)
    strip(picture, 560, 360, cells=8, shaded=2, size=130)
    return picture
```

- `ASKS` says, in English, what the child must read from the picture. The reviewer judges the
  picture against it.
- `YEAR` is the game's school year. `ANSWER` is the question's answer: `verify` fails if any label
  spells it.
- `draw()` returns a `clay.Picture`: 720 px tall, twice the 345 px a 230 dp picture box needs
  at 240 dpi, and as wide as the program asks. The WebP is cut to the drawing, so the app's picture
  box shows it as large as it fits.

Compose pictures from the helpers in `scripts/diagram_shapes.py`. Each helper records its own
facts:

| Helper                  | Draws                                                           | Facts it records                                |
| ----------------------- | --------------------------------------------------------------- | ----------------------------------------------- |
| `cakes(*specs)`         | 1 to 3 round (2–12 parts) or square (2, 4, 8 parts) cakes       | `parts` per cake: equal, and how many shaded    |
| `angle(degrees)`        | two clay rods from one corner, 1° to 179°                       | `angle`                                         |
| `solar_system(planets)` | the Sun and planets on their orbits                             | `orbits`: order from the Sun, true size order   |
| `planet(body)`          | the Sun or one planet, by colour and surface                    | `body`                                          |
| `clock(...)`            | a clock at hour:minute, with chosen numbers and a shaded sector | `clock` hands; `parts` for the shaded sector    |
| `ruler(...)`            | a measuring stick with ticks, labels and coloured bands         | `scale`: evenly spaced ticks, labels under them |
| `strip(...)`            | a strip of equal cells, the first ones dark                     | `parts`                                         |
| `base_ten(...)`         | tens rods of ten cubes and loose ones                           | `count` of rods and cubes; `parts` for each rod |
| `counters(...)`         | an array of counters                                            | `count`                                         |
| `polygon(...)`          | a regular polygon                                               | `polygon`: sides, all equal                     |

A program may draw anything else with drawsvg on `picture.drawing`, in the clay look through
`picture.clay(soften)`. Anything a question depends on must be a fact. Mark its elements with the
`data-` attributes the measurer reads, and call `picture.fact(kind, ...)`:

| Fact      | Marks                                                            | Measured                                                         |
| --------- | ---------------------------------------------------------------- | ---------------------------------------------------------------- |
| `parts`   | `data-part=group`, `data-shaded="1"` or `"0"`                    | each part's area in pixels: all equal; the shaded count          |
| `count`   | `data-count=group`                                               | how many; none more than a third hidden by another               |
| `angle`   | `data-ray="group:1"` and `"group:2"`, straight lines             | the angle between the rays                                       |
| `clock`   | `data-dial=group` circle, `data-hand="group:hour"`, `…:minute`   | each hand's direction from the dial's centre; minute hand longer |
| `scale`   | `data-tick=group` lines with `data-value`; labels with `data-at` | the ticks' values and even spacing; each label under its tick    |
| `orbits`  | `data-sun`, `data-orbit`, `data-planet`                          | orbits centred on the Sun, planets on them, in order and size    |
| `body`    | `data-sun` or `data-planet`                                      | that body, alone                                                 |
| `polygon` | `data-polygon=group` path                                        | its corners, and equal sides when regular                        |

Keep every random choice seeded, so a program always draws the same picture.

### Labels

`picture.label(x, y, text)` writes digits and simple symbols (`0–9 , . / : + − × ÷ = < > ?`) in
Andika Bold, bundled in `scripts/fonts` under the [SIL Open Font License](../scripts/fonts/OFL.txt).
Words stay in the prompt, where they are read aloud. Rendering never uses system fonts, so a
picture draws the same everywhere. `verify` checks every label for its characters, font and the
answer.

## Draw, measure and preview

```sh
uv run --locked scripts/diagram.py draw "$draft"/diagrams/*.py --out "$review"
uv run --locked scripts/diagram.py verify "$review"
uv run --locked scripts/diagram.py sheet "$review" --out "$review/sheet.png" \
  --compare diagrams/mars.webp=planets/mars.webp
```

`draw` writes each `diagrams/<name>.svg` and `.webp` to the review folder with a copy of the
program, and logs the program's SHA-256 in `review.json`. `verify` checks that each copy is the
logged program, runs it again, fails if the drawing differs from the logged SVG, and measures every
fact and label on the drawing. `sheet` shows each picture on a white task card as the tablet
does: at most 230 dp high and no wider than the question's picture box, so a wide picture shows as
small as it will be on the tablet. Keep a picture's numbers and lines large enough at that size. The
sheet sets each picture beside the picture it replaces (`NEW=OLD`, paths under `assets/art`). A changed helper
can't pass `verify` until its pictures are drawn again.

## Review

Dispatch a fresh reviewer with [the diagram review brief](../.agents/skills/worksheet-to-game/diagram-review.md),
the programs, the `verify` output, the sheet and the year. Record its verdict in the source review.
Fix and redraw after a REJECT; only an APPROVE with no blocking finding is approval.

## Approve and use

```sh
uv run --locked scripts/game_art.py approve "$review" diagrams/bande-8-cases-2-noires.webp
```

This bundles the WebP in `assets/art/diagrams/` and commits its program to
`app/src/main/diagrams/`, outside the packaged assets. `assets/art/manifest.json` records the
picture's SHA-256 and the program's path, SHA-256, `asks`, `year` and `answer`. The build's
`game_art.py check` fails if a committed program differs from its approved hash, and the Python
tests run `diagram.py verify --bundled`, which redraws and measures every bundled picture from its
program. A question shows it with
`"picture": {"art": "diagrams/bande-8-cases-2-noires", "description": "…"}`, described for
TalkBack as in [game mechanics](game-mechanics.md).

## Add a helper

Add it to `scripts/diagram_shapes.py` when a second picture needs the same shape. It draws in the
clay look, marks its exact elements and records their facts. A new kind of fact needs a measurer in
`scripts/diagram_measure.py` that reads the marked elements' coordinates or pixels, never the
program's numbers. Add tests that a correct drawing measures clean and a wrong one is caught.
