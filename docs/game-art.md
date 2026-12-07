# Shared pâte-à-modeler pictures

Petits Pas keeps four parent-selectable looks: **Bonbon**, **Papier découpé**, **Cosmos** and
**Pâte à modeler**. A look changes its colours and button shape. Every look uses the same
modelling-clay pictures: the backdrop, snail in two moods, counting star, and each game's card
picture. This keeps the app's picture style consistent across the catalogue and games.

The shared pictures live in `app/src/main/assets/art/argile`; game-card pictures live in
`app/src/main/assets/art/games`. They are drawn with Gemini by `scripts/game_art.py`, reviewed and
bundled in the APK as WebP files. The app never calls Gemini and works offline. The script sends
only a short English description of each picture, never names, worksheets or profiles.

## Where pictures appear

| Picture                    | Where                                             | Rule                                                 |
| -------------------------- | ------------------------------------------------- | ---------------------------------------------------- |
| `argile/backdrop.webp`     | Behind every screen, fixed while the page scrolls | Calm centre; decoration only at the edges and bottom |
| `argile/mascot.webp`       | Beside the app name, instructions and retry hints | Decorative and hidden from TalkBack                  |
| `argile/mascot-cheer.webp` | With a right answer and at the end of a game      | Brief and still; no animation or prize announcement  |
| `argile/star.webp`         | In place of each `★` in a counting row            | Simple, no face; the row keeps its accessible name   |
| `games/<game id>.webp`     | On the game's card, on its subject's colour       | Shows the activity, never an answer                  |

A `visualRows` entry that starts with `Verbe :` appears as plain text below the prompt.
A row made only of `★` and spaces shows the shared clay stars. Other rows show their characters
as large text for counting objects. A question with no rows, pictures or diagrams has no visual card.
A game without a card picture shows its subject's symbol until its picture is approved.

## Draw and approve pictures

Set up your [Gemini API key](customize-your-own-app.md#set-up-a-gemini-api-key).
Draw all game cards in a single sequential run, paced by the `--rpm` the `gemini-calls` skill sets:

```sh
uv run --locked scripts/game_art.py cards --rpm "$rpm" --out "$review"
```

The review folder stays outside the checkout. Open each WebP and check that it reads clearly at the
card's 176 dp tablet size, has no writing or answer, and uses the clay palette. Approve the reviewed
set into the APK with:

```sh
uv run --locked scripts/game_art.py approve "$review"
```

This copies the pictures and records their exact prompts, model and SHA-256 in
`assets/art/manifest.json`. To redraw a shared picture, run `game_art.py look argile --asset <name>`;
the approved output still uses the single `argile` directory for every look.

## Solar-system pictures

`game_art.py planets --rpm "$rpm" --out "$review"` draws the Sun, the eight planets and a solar-system diagram
into `planets/`. Unlike the pastel cards, they keep each body's true colours, because the games ask
children to recognise Mars by its red and Neptune by its deep blue. Uranus is drawn without rings so
it cannot be mistaken for Saturn. The diagram shows the order from the Sun and the relative sizes.

## Code-drawn diagrams

Pictures a question measures or counts from, such as equal parts, a clock, a ruler, blocks to
count or the planets in order, are drawn by a short program run by `scripts/diagram.py` instead of
Gemini. `game_art.py approve` bundles them into `diagrams/` and commits each program to
`app/src/main/diagrams/`. See [code-drawn diagrams](diagrams.md).

## Checks

`scripts/game_art.py check` runs in every Android build. It fails if a bundled picture is missing
from the manifest, differs from its approved bytes, or if any shared picture is missing, and if a
code-drawn picture's program is missing or differs from its approved hash. Release and
coverage builds bundle only checked pictures.
