# Looks and game pictures

Petits Pas has four looks the parent chooses in « Espace parents » › « Apparence »: **Bonbon**
(the default), **Papier découpé**, **Cosmos** and **Pâte à modeler**. A look sets the colours, the
chunky button shape, a backdrop, a guide character in two moods, and the star children count. Every
game also has its own card picture, shared by all looks. The [decision record](adr/0005-selectable-looks-with-generated-pictures.md)
explains why, and the [design rules](proposed-visual-direction.md#design-rules) say where pictures
may go.

The pictures are drawn with Google's Gemini image model on the maintainer's Mac by
`scripts/game_art.py`, then reviewed by the parent and bundled in the APK as WebP files in
`app/src/main/assets/art`. The app itself never calls Gemini and works offline. The script sends
only an English description of the picture, never names, worksheets or profiles.

## Where each picture appears

| Picture                    | Where                                                        | Rule                                                      |
| -------------------------- | ------------------------------------------------------------ | --------------------------------------------------------- |
| `<look>/backdrop.webp`     | Behind every screen, fixed while the page scrolls            | Calm centre; decoration only at the edges and bottom      |
| `<look>/mascot.webp`       | Beside the app name, and on the instructions and retry hints | Outside the play area, decorative, hidden from TalkBack   |
| `<look>/mascot-cheer.webp` | With a right answer and at the end of a game                 | Brief and still: no animation, no prize announced         |
| `<look>/star.webp`         | In place of each `★` in a counting row                       | Simple, no face, the row's text stays its accessible name |
| `games/<game id>.webp`     | On the game's card, on its subject's colour                  | Shows the activity, never an answer                       |

A row in `visualRows` made only of `★` and spaces shows the look's star pictures. Any other row
keeps its characters as large text, so a draft can still count other objects without new art.
A game without a card picture shows its subject's symbol instead, so a new draft is playable
before its picture is approved.

## Draw a game's card picture

Run this for every new game, after the French language review. Describe the picture in English,
in a few words, as something a child would recognise. It must show the activity, not an answer:

```sh
export GEMINI_KEYCHAIN_ITEM="MemeTheSheep Gemini API"   # the Keychain item holding the key
uv run --locked scripts/game_art.py card les-fruits-a-compter \
  "a basket of red apples and yellow pears, ready to be counted" --out "$review"
```

`$review` is a private folder outside the checkout. The script writes `games/<game id>.webp` and
`review.json`, which records the exact prompt and model. Open the WebP, then:

- Redraw it if it contains letters or numbers, shows the answer, has a white halo or a background
  left behind, or would be hard to recognise at the card's size (176 dp on the tablet).
- Show it to the parent with the draft. Their approval covers the picture as well as the game.
- Approve it into the APK with `uv run --locked scripts/game_art.py approve "$review" games/<game id>.webp`.
  This copies the file and records its prompt, model and SHA-256 in `assets/art/manifest.json`.

Worksheet previews read `app/src/main/assets` directly, so rebuild the preview and check the card
before reporting the draft ready.

## Draw or change a look

`uv run --locked scripts/game_art.py look <look> --out "$review"` draws the four pictures of a
look; add `--asset star` (or `backdrop`, `mascot`, `mascot-cheer`) to redraw one. The look's style
and guide are described in `LOOKS` in the script, and its colours in `Look.java`. `LookTest` fails
the build if a colour pair falls below the agreed contrast, and the screenshot tests in
`LookScreenshotTest` record each look on the tablet at 100% and 200% text.

## Checks

`scripts/game_art.py check` runs in every Android build. It fails if a bundled picture is missing
from the manifest, differs from what was approved, or if a look lacks one of its four pictures.
Release and coverage builds bundle only the checked pictures.
