# Diagram library research (issue #109)

Research date: 2026-12-07. Sources are primary only: PyPI metadata (read through the PyPI JSON API), official docs, GitHub repos and their API. Facts that a source did not state are marked "not stated". The library facts come from those sources; the two leading candidates were then tried on the benchmark pictures (see "Benchmark prototypes").

Goal: draw worksheet diagrams in code instead of with Gemini images. Examples are a solar system (Sun, orbit circles, planets with textures, Saturn's ring), fraction cakes (8 equal wedges, a square cut on the diagonal) and angles (45 degrees exactly). The pictures must look like real children's art, next to soft clay pictures. The Android app has no native SVG view, so the output must also reach the app.

A note on "exact geometry": every library below takes coordinates or angles you compute yourself, so equal wedges and a 45 degree angle are exact (up to floating point) whenever the code computes the endpoints from the angle. The difference between libraries is how convenient that is (native wedge or arc call vs hand-written path) and what happens to the shape afterwards (SVG stays exact; a PNG is exact to the pixel).

## Comparison table

| Library               | Version, date      | Licence                        | Output                         | Arc/wedge in degrees                                            | Patterns                       | Gradients                          | Blur / filters                                      | Text and fonts                             | Raster needs native lib?                                   | Maintenance               |
| --------------------- | ------------------ | ------------------------------ | ------------------------------ | --------------------------------------------------------------- | ------------------------------ | ---------------------------------- | --------------------------------------------------- | ------------------------------------------ | ---------------------------------------------------------- | ------------------------- |
| drawsvg               | 2.5.1, 2026-11-19  | MIT                            | SVG; PNG via cairo             | `Arc(cx, cy, r, start_deg, end_deg, cw)`, `ArcLine`, path `arc` | `Pattern` (not drawn by cairo) | linear, radial                     | `Filter`/`FilterItem` (raw)                         | `Text`; `embed_google_font` (browser only) | yes: cairo, not via pip                                    | active                    |
| svgwrite              | 1.4.3, 2022-07-14  | MIT                            | SVG only                       | path arc commands (not shown in docs index)                     | `Pattern`                      | linear, radial                     | feGaussianBlur, feTurbulence                        | `Text`, `TSpan`                            | n/a                                                        | inactive, repo archived   |
| pycairo               | 1.29.2, 2026-10-04 | LGPL-2.1 or MPL-1.1            | PNG, SVG, PDF surfaces         | `arc`, `arc_negative` (radians)                                 | `SurfacePattern`               | linear, radial, mesh               | none built in                                       | toy text API, system fonts                 | yes: cairo + pkg-config to install; wheels on Windows only | active                    |
| matplotlib            | 3.11.2, 2026-09-11 | PSF-style (matplotlib licence) | PNG, SVG, PDF                  | `Wedge(center, r, theta1, theta2, width)` in degrees            | hatch                          | not first-class                    | not stated                                          | `svg.fonttype` path or none                | no (bundled wheels incl. cp314)                            | very active               |
| skia-python           | 144.1, 2026-10-20  | BSD-3-Clause                   | PNG, PDF, experimental SVG     | `Path.addArc`/`arcTo` in degrees                                | `Bitmap` shader                | linear, radial, conical, sweep     | blur mask filter, drop shadow, Perlin noise shaders | typefaces, text blobs                      | no (wheels incl. cp314, macOS arm64)                       | active                    |
| reportlab graphics    | 5.1.3, 2026-12-01  | BSD                            | PDF, EPS, PNG, SVG             | `Wedge` shape, canvas `wedge`, `arc`                            | not documented                 | not documented in graphics chapter | SVG renderer lacks gradients and masking            | Type 1 fonts, TTF via userguide            | not stated for renderPM                                    | active                    |
| schemdraw             | 0.23, 2026-05-29   | MIT                            | SVG, matplotlib                | circuit symbols only                                            | no                             | no                                 | no                                                  | yes                                        | no                                                         | active, wrong domain      |
| cairosvg (rasteriser) | 2.9.1, 2026-09-07  | LGPL-3.0-or-later              | PNG, PDF, PS, SVG from SVG     | n/a                                                             | supported                      | supported                          | only feOffset, feBlend, feFlood                     | system fonts only                          | yes: cairo                                                 | active                    |
| resvg-py (rasteriser) | 0.5.0, 2026-08-24  | MIT (resvg: Apache-2.0 or MIT) | PNG from SVG                   | n/a                                                             | resvg supports static SVG      | yes                                | resvg renders static SVG filters                    | resvg has its own text engine              | no (wheels, abi3, android wheels too)                      | active                    |
| svg.py                | 1.10.0, 2025-12-28 | MIT                            | SVG only                       | not stated                                                      | not stated                     | not stated                         | not stated                                          | not stated                                 | n/a                                                        | active                    |
| vsketch               | 1.2.0, 2025-08-06  | MIT                            | SVG for pen plotters           | line-based                                                      | no                             | no                                 | no                                                  | not stated                                 | n/a                                                        | early stage, Python <3.14 |
| PyX                   | 0.18, 2026-10-18   | GPL v2 or later                | PS, PDF, SVG                   | not stated                                                      | fill patterns                  | not stated                         | not stated                                          | TeX integration                            | not stated                                                 | active                    |
| gizeh                 | 0.1.12, 2025-11-18 | MIT                            | PNG, numpy (no SVG documented) | circles, arcs, polygons                                         | `ImagePattern`                 | `ColorGradient`                    | none                                                | text                                       | yes: cairo                                                 | sparse                    |

## drawsvg

- Version 2.5.1 uploaded 2026-11-19; earlier releases 2.5.0 (2026-11-18), 2.4.2 (2026-08-12), 2.4.1 (2026-01-04), 2.4.0 (2024-06-23). Source: https://pypi.org/pypi/drawsvg/json
- Licence MIT (PyPI classifier; GitHub reports MIT). Python: classifier says only "Python 3"; no `requires_python`, so 3.14 is not stated. Source: https://pypi.org/pypi/drawsvg/json, https://api.github.com/repos/cduck/drawsvg
- Repo is not archived; last push 2026-11-19; about 701 stars, 10 open issues. Source: https://api.github.com/repos/cduck/drawsvg
- Geometry: `dw.Arc(cx, cy, r, start_deg, end_deg, cw=False)` (degrees), `dw.Lines(...)`, `dw.Circle`, `dw.ArcLine`, and `Path.arc(...)`. Source: https://cduck.github.io/drawsvg/ and https://github.com/cduck/drawsvg
- Fills: `LinearGradient`, `RadialGradient`, `GradientStop`, `Pattern(width, height, x, y, patternUnits)`, `ClipPath`, `Mask`, `Filter`, `FilterItem(tag_name, **args)`, `Marker` are defined in `drawsvg/defs.py`. `Filter` is generic: you add `FilterItem('feGaussianBlur', ...)` yourself. Source: https://raw.githubusercontent.com/cduck/drawsvg/master/drawsvg/defs.py
- Images: `dw.Image(x, y, width, height, path=None, data=None, embed=False, mime_type=None)` can embed a PNG as base64 (a route to bitmap texture fills). `Raw` writes any SVG text, so any SVG feature can be used by hand. Sources: https://cduck.github.io/drawsvg/, https://raw.githubusercontent.com/cduck/drawsvg/master/drawsvg/elements.py
- Text: `dw.Text`, `TSpan`; `d.embed_google_font(...)`. README: custom fonts work in most browsers but not in `rasterize()`, `save_png()` or `save_video()`. Source: https://github.com/cduck/drawsvg
- Output: SVG with no dependencies; PNG (`save_png`, `rasterize`) needs the `[all]` extra plus Cairo, "which cannot be installed with pip". The README example notes patterns are "not supported by Cairo, d.rasterize() will not show it". So use another rasteriser (resvg) for patterns. Sources: https://github.com/cduck/drawsvg, https://pypi.org/pypi/drawsvg/json
- Offline: pure Python, no network needed once installed (the README does not state this directly; Google font embedding is the only network feature mentioned).

## svgwrite

- Latest 1.4.3 on 2022-07-14; PyPI classifier "Development Status :: 7 - Inactive"; Python classifiers up to 3.10. Source: https://pypi.org/pypi/svgwrite/json
- README: "This package is inactive!" and the repository is archived read-only (archived: true; last push 2024-02-24). It names no successor. Sources: https://github.com/mozman/svgwrite, https://api.github.com/repos/mozman/svgwrite
- Docs index lists feGaussianBlur, feTurbulence, Pattern, LinearGradient, RadialGradient, ClipPath, Mask, Text, TSpan, Image. Docs say "maintenance mode, no new features will be added". Source: https://svgwrite.readthedocs.io/en/latest/
- Licence MIT. SVG only, no rasteriser. Verdict: confirmed inactive and archived; avoid for new work.

## pycairo (cairo)

- Version 1.29.2 uploaded 2026-10-04; requires Python >=3.10; licence "LGPL-2.1-only OR MPL-1.1". Source: https://pypi.org/pypi/pycairo/json
- Wheels on PyPI for 1.29.2 are Windows only (cp310 to cp315, plus an sdist). On macOS and Linux it builds from source and "requires pkg-config and cairo including its headers" (`brew install cairo pkg-config`, `libcairo2-dev`). Sources: https://pypi.org/pypi/pycairo/json, https://pycairo.readthedocs.io/en/latest/getting_started.html
- Repo not archived, last push 2026-10-11. Source: https://api.github.com/repos/pygobject/pycairo
- Geometry: `Context.arc(xc, yc, radius, angle1, angle2)`, `arc_negative`, `curve_to`, `clip`, `mask`, `set_fill_rule`, `set_antialias`. cairo angles are in radians (cairo convention; the pycairo page quoted here does not state the unit). Source: https://pycairo.readthedocs.io/en/latest/reference/context.html
- Fills: `LinearGradient`, `RadialGradient` (between two circles), `SurfacePattern` (tiling is controlled by `set_extend`), `MeshPattern` (tensor patch meshes). Source: https://pycairo.readthedocs.io/en/latest/reference/patterns.html
- Text: `select_font_face` is the "toy" API; no font embedding documented in the pages read. Source: https://pycairo.readthedocs.io/en/latest/reference/context.html
- Output: PNG, SVG (SVG 1.1 and 1.2 targets), PDF surfaces. Images in SVG are embedded as base64 PNG/JPEG. Source: https://www.cairographics.org/manual/cairo-SVG-Surfaces.html
- No blur or filter primitive in the pages read; soft shadows would be done with gradients or by blurring a raster.

## matplotlib

- 3.11.2 uploaded 2026-09-11; requires Python >=3.11; Python 3.14 classifier present; wheels for cp314 on macOS arm64, Linux, Windows. Licence: matplotlib licence (PSF-based, "License agreement for matplotlib versions 1.3.0 and later"). Source: https://pypi.org/pypi/matplotlib/json
- Geometry: `Wedge(center, r, theta1, theta2, *, width=None)` in degrees, with `width` giving a ring sector. Also `Arc`, `Circle`, `Polygon`. Source: https://matplotlib.org/stable/api/_as_gen/matplotlib.patches.Wedge.html
- Text in SVG: `svg.fonttype` defaults to `path` (glyphs become paths, same look everywhere, not editable) or `none` (text stays text, depends on viewer fonts). Source: https://matplotlib.org/stable/users/explain/text/fonts.html
- Gradients, blur and pattern fills are not first-class patch features in the pages read (not stated). It is a plotting library; the figure layout machinery (axes, aspect) adds work for a pure illustration.
- Output PNG, SVG, PDF with no native dependency. Very large install compared to the others (NumPy, Pillow, etc.).

## skia-python

- 144.1 uploaded 2026-10-20 (previous 144.0.post2 on 2026-03-19). Wheels for cp310 to cp314 (and cp314t) on macOS arm64/x86_64, Linux, Windows. README says CPython 3.9 to 3.15. Licence BSD-3-Clause. Repo last push 2026-12-04. Sources: https://pypi.org/pypi/skia-python/json, https://github.com/skia-python/skia-python, https://api.github.com/repos/skia-python/skia-python
- Geometry: Skia `SkPath::addArc(oval, startAngle, sweepAngle)` and `arcTo`; "Both startAngle and sweepAngle are measured in degrees", positive sweep is clockwise. skia-python mirrors this API (its own reference page was not reachable; the Skia C++ doc is the cited source). Source: https://api.skia.org/classSkPath.html
- Shaders and filters from the tutorial: linear, radial, two-point conical and sweep gradients; bitmap shader; Fractal Perlin Noise and Turbulence shaders; Blur mask filter; Drop Shadow image filter; colour filters. These are the strongest match for "texture fills like Mars" and soft shadows, because noise is procedural. Source: https://raw.githubusercontent.com/skia-python/skia-python/main/docs/tutorial/paint.rst
- Canvas backends: raster, GPU, PDF, Picture, and an "experimental" SVGCanvas. Source: https://raw.githubusercontent.com/skia-python/skia-python/main/docs/tutorial/canvas.rst
- Output is mainly raster PNG straight from Skia, so no SVG rasteriser is needed. The experimental SVG backend means filters and shaders may not survive in SVG; the practical route is PNG/WebP direct. Linux needs OpenGL, libEGL and fontconfig. Source: https://github.com/skia-python/skia-python
- Trade-off: you give up an inspectable SVG intermediate (an SVG is easy to view in a browser and review in a PR).

## reportlab (graphics)

- 5.1.3 uploaded 2026-12-01; requires Python >=3.10 and <4; classifiers include 3.10 to 3.15; pure-Python wheel (py3-none-any). Licence BSD. Sources: https://pypi.org/pypi/reportlab/json
- Shapes: Rect, Circle, Ellipse, `Wedge`, Polygon, Line, PolyLine, String, Group. The graphics chapter states `Path` is "not implemented ... as yet". Renderers: renderPDF, renderPS, renderPM (bitmaps), renderSVG. The SVG renderer is "still pretty experimental" and lacks "more sophisticated clipping, masking or graduation shapes". Gradients and patterns are not documented in that chapter. Source: https://docs.reportlab.com/reportlab/userguide/ch11_graphics/
- The low-level canvas offers `wedge(x1,y1,x2,y2,startAng,extent)`, `arc`, `clipPath`. No gradient method was found in the chapter read. Source: https://docs.reportlab.com/reportlab/userguide/ch2_graphics/
- Fonts: Type 1 base fonts; other fonts via the user guide (embedding details not read).
- Verdict: good for PDF worksheets, weak for textured, shaded illustrations.

## schemdraw

- 0.23 uploaded 2026-05-29, MIT, Python 3.9 to 3.14. Described as "electrical circuit schematic drawing" (also timing diagrams, state machines, flowcharts). Sources: https://pypi.org/pypi/schemdraw/json, https://github.com/cdelker/schemdraw
- It draws circuit and flowchart symbols, not general shapes with fills or textures. Not suitable for this goal; included only because it was asked about.

## Other candidates

- cairosvg 2.9.1 (2026-09-07), LGPL-3.0-or-later, Python 3.10 to 3.14. Rasterises SVG to PNG/PDF/PS/SVG. Supports gradients, patterns, clipping, mostly masking; of filters only `feOffset`, `feBlend`, `feFlood`; fonts must be installed on the system (no `@font-face`). Needs the native Cairo library. Sources: https://pypi.org/pypi/cairosvg/json, https://cairosvg.org/documentation/, https://api.github.com/repos/Kozea/CairoSVG
- resvg (Rust), licence Apache-2.0 or MIT, last push 2026-12-04, repo now at linebender/resvg. Renders "the static SVG subset"; no animation; its list of unsupported SVG 1.1 features names only font elements, `color-profile` and external `use`, so patterns, masks and filters are not listed as unsupported. SVG 2 items such as `feGaussianBlur` `edgeMode` are not yet implemented (unchecked), which does not affect plain blur. It has no system text library; fonts are loaded by the caller. Sources: https://github.com/linebender/resvg, https://github.com/linebender/resvg/blob/main/docs/unsupported.md, https://raw.githubusercontent.com/linebender/resvg/main/docs/svg2-changelog.md, https://api.github.com/repos/linebender/resvg
- resvg-py 0.5.0 (2026-08-24), MIT, Python >=3.10. Wheels for macOS arm64/x86_64, Linux (many arches), Windows, and abi3 (`cp310-abi3`), so Python 3.14 works from the abi3 wheel. API: `resvg_py.svg_to_bytes(svg_string=...)`. Repo last push 2026-12-04. No system library needed. Sources: https://pypi.org/pypi/resvg-py/json, https://github.com/baseplate-admin/resvg-py
- svg.py 1.10.0 (2025-12-28), MIT, "100% type safe" element builder, pure Python, no runtime dependencies. Documentation of filters, patterns and arcs not found in the README. Source: https://github.com/orsinium-labs/svg.py, https://pypi.org/pypi/svg.py/json
- vsketch 1.2.0 (2025-08-06), MIT, requires Python >=3.11,<3.14 (so no 3.14). Built for pen plotters; the README example uses outlines only. Not a fit. Sources: https://pypi.org/pypi/vsketch/json, https://github.com/abey79/vsketch
- PyX 0.18 (2026-10-18), GPL v2 or later, outputs PS/PDF/SVG, TeX integration, fill patterns. The GPL licence is a reason to avoid it. Sources: https://pypi.org/pypi/pyx/json, https://pyx-project.org/
- gizeh 0.1.12 (2025-11-18), MIT, built on cairocffi, needs system Cairo; has `ColorGradient` and `ImagePattern`; README documents PNG and numpy output, not SVG. Sources: https://pypi.org/pypi/gizeh/json, https://github.com/Zulko/gizeh

## Getting diagrams into the Android app

How the app shows pictures today ([`Pictures.java`](../app/src/main/java/be/hershalpandya/appforkids/Pictures.java), [`MainActivity.java`](../app/src/main/java/be/hershalpandya/appforkids/MainActivity.java)): a question's `picture` names a WebP under `app/src/main/assets/art/`, decoded once with `BitmapFactory.decodeStream` and shown in an `ImageView` with `FIT_CENTER`, 230 dp high (170 dp with enlarged text). `cakeDiagrams` are different: [`CakeDiagramView`](../app/src/main/java/be/hershalpandya/appforkids/CakeDiagramView.java) draws them at run time with `Canvas.drawPath` and `arcTo`, from `shape`, `parts` and `highlighted`. The app has no SVG view. Options:

### Route A: rasterise to PNG or WebP at build time (resvg or Skia)

- Draw in Python (drawsvg to SVG, then resvg-py to PNG; or skia-python straight to PNG), commit the image like the existing bundled assets, and show it as a normal bitmap.
- Keeps everything that a bitmap can hold: patterns, textures, blur, soft shadows, embedded fonts (resvg loads fonts given to it), Perlin noise.
- Trade-offs: fixed resolution (render at the largest tablet size, 2x), larger APK than a few paths, no recolouring at runtime.
- resvg licence Apache-2.0 or MIT; resvg-py MIT; skia-python BSD-3-Clause. All are permissive and ship wheels, so no native install. cairosvg and librsvg are LGPL and need native Cairo/system libraries; they are build-time tools only, so the licence does not reach the app (not a legal opinion).
- Sources: https://github.com/linebender/resvg, https://pypi.org/pypi/resvg-py/json, https://pypi.org/pypi/skia-python/json, https://pypi.org/pypi/cairosvg/json

### Route B: convert SVG to Android VectorDrawable

- VectorDrawable is "a set of points, lines, and curves along with its associated color information", a tree of `path` and `group` objects, first officially supported in API 21; `VectorDrawableCompat` backports it. Source: https://developer.android.com/develop/ui/views/graphics/vector-drawable-resources
- `fillColor`, `fillType` and `strokeColor` features below API 24 need the compat library (same page); gradient fills are documented by Vector Asset Studio as supported for SVG import (linear, radial, angular). Source: https://developer.android.com/studio/write/vector-asset-studio
- Android Studio's SVG importer: `VectorDrawable` supports "all features from Tiny SVG 1.2 except for text"; one clipping mask per group; groups lack opacity; only centred strokes; no dashed paths; no blend modes. Not supported: filter effects (drop shadows, blurs, colour matrix), text ("conversion of text to shapes using other tools is recommended"), pattern fills. Source: https://developer.android.com/studio/write/vector-asset-studio
- Size advice: keep a vector image under 200 x 200 dp, "otherwise, it can take too long to draw". It also says vector drawables suit basic icons. Source: https://developer.android.com/studio/write/vector-asset-studio
- Fit: fraction cakes and angles (flat fills, strokes, wedges) convert well, but a textured Mars, soft shadows or labels would have to be baked into paths or dropped. Text must be converted to outlines before conversion (matplotlib `svg.fonttype=path` does this; other libraries need a separate step).

### Route C: render SVG on the device with AndroidSVG

- AndroidSVG: Apache-2.0; README says "almost complete support for the static visual elements of the SVG 1.1 and SVG 1.2 Tiny specifications (except for filters)". Source: https://github.com/BigBadaboom/androidsvg
- Maintenance is weak: latest GitHub release is 1.4 published 2019-05-28; last repo push 2025-06-01; 49 open issues at the time of reading. Source: https://api.github.com/repos/BigBadaboom/androidsvg and https://api.github.com/repos/BigBadaboom/androidsvg/releases/latest
- No blur or filters, so shadows and noise would still need baking. Whether patterns and text render was not stated in the README. This adds a runtime dependency to the app and renders at draw time (CPU cost on a family tablet).

### Route D: draw on the device in Java, like `CakeDiagramView`

- Exact and sharp at any size, no asset at all, and it already works for cakes. But every new kind of diagram needs new Java, a new game-format field, validation and screenshot tests, and a review in the app's release process. That defeats the issue's aim of a Python diagram maker that an agent drives from a written request. Keep it for the cakes that exist; don't grow it into a diagram engine.

### Summary of trade-offs

| Need                 | PNG/WebP (A)     | VectorDrawable (B)             | AndroidSVG (C)                                              |
| -------------------- | ---------------- | ------------------------------ | ----------------------------------------------------------- |
| Texture fills (Mars) | yes              | no (pattern fills unsupported) | not stated                                                  |
| Blur, soft shadow    | yes              | no (filters unsupported)       | no (no filters)                                             |
| Text labels          | yes (baked)      | no (convert to outlines first) | not stated                                                  |
| Gradients            | yes              | yes (API 24+ or compat)        | yes (SVG 1.1 gradients, per README: static visual elements) |
| Sharp at any size    | fixed resolution | yes                            | yes                                                         |
| New app dependency   | none             | none                           | yes, weakly maintained                                      |

## Benchmark prototypes

Scratch prototypes (not app code) drew the two benchmark pictures from exact values with the two leading candidates: drawsvg (SVG, rasterised by resvg-py) and skia-python (straight to PNG). No Gemini calls. The scripts are kept outside the repo; the outputs are in [`samples/diagram-library-research/`](samples/diagram-library-research/).

![Gemini pictures today beside the drawsvg and skia-python prototypes](samples/diagram-library-research/benchmark-comparison.png)

- **P1 solar system.** The Sun in the middle, eight evenly spaced concentric orbits, one planet per orbit in order, sizes roughly in the right order. Textures are procedural: Mars has mottling and a polar cap, Jupiter bands and a red spot, Earth continents and a cloud, Mercury craters. Saturn's ring is a true annulus (two ellipses, even-odd fill), split so its back half is behind the ball and its front half over it.
- **P3 fraction cakes.** A round cake in 8 equal slices with 3 shaded (3/8), and a square cake cut on its diagonal with 1 of 2 shaded. The top is drawn as the flat diagram and then squashed by an affine transform for the slanted view; affine maps keep area ratios, so equal parts stay equal.
- **Clay look.** drawsvg uses SVG filters: `feTurbulence` noise lit by `feDiffuseLighting` and multiplied over each shape gives a matte, lumpy plasticine surface; `feGaussianBlur` gives soft shadows; a radial gradient gives each ball its highlight and darker rim. skia-python uses its Perlin-noise shader and a blur mask filter. Skia's noise is coloured rather than lit, so it reads as speckle, not relief.

Measured accuracy: each part's pixels counted on 1000 × 1000 renders, flat and squashed.

| Renderer                  | Round, 8 parts (ideal 0.125 each) | Square, 2 parts (ideal 0.5 each) |
| ------------------------- | --------------------------------- | -------------------------------- |
| drawsvg + resvg, flat     | 0.1250 for all 8                  | 0.5000 / 0.5000                  |
| drawsvg + resvg, squashed | 0.1247 to 0.1252                  | 0.4997 / 0.5003                  |
| skia-python, flat         | 0.1247 to 0.1253                  | 0.4994 / 0.5006                  |
| skia-python, squashed     | 0.1250 for all 8                  | 0.5000 / 0.5000                  |

The small spread is edge pixels, under 0.3%. Both are exact by construction.

Also checked: resvg-py renders an SVG `<pattern>` fill and `<text>` correctly, which the research flagged as the main risk. A 1200 × 1200 solar system is 51 KB as WebP (quality 85), and a cake is 26 KB. The bundled Gemini pictures are 33 to 36 KB.

Gaps the comparison shows, for the diagram-maker step:

- The Gemini pictures look more hand-made: plump forms, fingerprints, chunky sprinkles, a knife. The code-drawn ones are cleaner and flatter. More relief (stronger lighting, a thicker cake side with a rounded top edge, beaded sprinkles) would close part of the gap.
- The Gemini solar system is a wide strip (1327 × 378) of large planets. Concentric orbits need a square picture, so each planet is small. At 230 dp high on the tablet Mercury is only about 7 dp across. Larger planets, or orbits drawn as flattened ellipses on a wide picture, would read better.
- The Gemini cake has no exact shading at all: all eight slices are pink. The code-drawn cakes show the fraction the question asks about, which an image model can't guarantee.

## Recommendation

**Draw with drawsvg, rasterise with resvg-py to WebP at build time, and bundle the WebP under `assets/art` (Route A).**

Reasons:

1. **The app needs no change.** Questions already name a WebP in `assets/art`, and `Pictures` already shows it. A diagram becomes one more bundled picture with the same packaging, approval and digest path as the Gemini art.
2. **An agent can review it.** The SVG source is text with the exact numbers in it: arc endpoints, wedge angles, the ring's radii. The review step can check those numbers as well as look at the PNG. skia-python leaves only pixels.
3. **The most complete feature set for children's pictures.** It has exact arcs and paths, gradients, `<pattern>` texture fills, embedded bitmap textures (`dw.Image`), blur and lighting filters for the clay look, and text. The `Raw` element covers anything drawsvg doesn't wrap. Both candidates reached the same accuracy; drawsvg's lit-noise filter gave the more convincing plasticine.
4. **Pure Python, permissive and offline.** drawsvg is MIT and pure Python, actively released (2.5.1 on 2026-11-19). resvg-py is MIT with resvg Apache-2.0/MIT, ships wheels and needs no system Cairo. Both installed under the repo's Python 3.14 with `uv`. The pairing avoids cairo, which drawsvg's own rasteriser needs and which drops patterns.
5. **Vector output stays an option.** Flat diagrams such as angles and plain cakes can later go through Route B (VectorDrawable) if crisp scaling matters. Textured pictures stay WebP, since VectorDrawable has no filters, patterns or text.

Runner-up: **skia-python** (BSD-3, wheels for 3.14). It has the same geometry and draws with the same engine as Android's `Canvas`. Choose it instead only if SVG filters prove too limited for the clay look. Its SVG output is experimental, so its diagrams couldn't be reviewed as source.

Not chosen: svgwrite (archived), pycairo and gizeh (need system Cairo; no filters), matplotlib (no gradients or texture fills; chart-oriented), reportlab (PDF-first; its SVG backend lacks gradients), schemdraw (circuits only), PyX (GPL), vsketch (plotter lines; no 3.14).

Watch-outs for the build:

- Bundle the label font and pass it to resvg. Don't rely on system fonts, so builds are reproducible.
- Render at 2× the largest display size (about 460 dp tall at 240 dpi is about 920 px) and compress to WebP with Pillow, already a dev dependency.
- Keep drawsvg and resvg-py in the `dev` group like Pillow, since only the maintainer's diagram step uses them.
- Pin `seed` in every `feTurbulence` and every random layout, so a diagram re-renders identically.

## Sources

PyPI metadata (read through the JSON API):

- https://pypi.org/pypi/drawsvg/json
- https://pypi.org/pypi/svgwrite/json
- https://pypi.org/pypi/pycairo/json
- https://pypi.org/pypi/matplotlib/json
- https://pypi.org/pypi/skia-python/json
- https://pypi.org/pypi/reportlab/json
- https://pypi.org/pypi/schemdraw/json
- https://pypi.org/pypi/cairosvg/json
- https://pypi.org/pypi/resvg-py/json
- https://pypi.org/pypi/svg.py/json
- https://pypi.org/pypi/vsketch/json
- https://pypi.org/pypi/pyx/json
- https://pypi.org/pypi/gizeh/json

GitHub repos and API:

- https://github.com/cduck/drawsvg
- https://raw.githubusercontent.com/cduck/drawsvg/master/drawsvg/defs.py
- https://raw.githubusercontent.com/cduck/drawsvg/master/drawsvg/elements.py
- https://api.github.com/repos/cduck/drawsvg
- https://github.com/mozman/svgwrite
- https://api.github.com/repos/mozman/svgwrite
- https://api.github.com/repos/pygobject/pycairo
- https://github.com/skia-python/skia-python
- https://api.github.com/repos/skia-python/skia-python
- https://raw.githubusercontent.com/skia-python/skia-python/main/docs/tutorial/canvas.rst
- https://raw.githubusercontent.com/skia-python/skia-python/main/docs/tutorial/paint.rst
- https://github.com/cdelker/schemdraw
- https://github.com/abey79/vsketch
- https://github.com/Zulko/gizeh
- https://github.com/orsinium-labs/svg.py
- https://api.github.com/repos/Kozea/CairoSVG
- https://github.com/linebender/resvg
- https://github.com/linebender/resvg/blob/main/docs/unsupported.md
- https://raw.githubusercontent.com/linebender/resvg/main/docs/svg2-changelog.md
- https://api.github.com/repos/linebender/resvg
- https://github.com/baseplate-admin/resvg-py
- https://api.github.com/repos/baseplate-admin/resvg-py
- https://github.com/BigBadaboom/androidsvg
- https://api.github.com/repos/BigBadaboom/androidsvg
- https://api.github.com/repos/BigBadaboom/androidsvg/releases/latest

Official docs:

- https://cduck.github.io/drawsvg/
- https://svgwrite.readthedocs.io/en/latest/
- https://pycairo.readthedocs.io/en/latest/getting_started.html
- https://pycairo.readthedocs.io/en/latest/reference/context.html
- https://pycairo.readthedocs.io/en/latest/reference/patterns.html
- https://www.cairographics.org/manual/cairo-SVG-Surfaces.html
- https://matplotlib.org/stable/api/_as_gen/matplotlib.patches.Wedge.html
- https://matplotlib.org/stable/users/explain/text/fonts.html
- https://api.skia.org/classSkPath.html
- https://docs.reportlab.com/reportlab/userguide/ch11_graphics/
- https://docs.reportlab.com/reportlab/userguide/ch2_graphics/
- https://cairosvg.org/documentation/
- https://pyx-project.org/
- https://developer.android.com/develop/ui/views/graphics/vector-drawable-resources
- https://developer.android.com/studio/write/vector-asset-studio
