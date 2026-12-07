---
status: superseded by ADR-0009
---

# Selectable looks with generated pictures

On 29 November 2026 the parent found the app "very basic and very 1990s" and asked for a bright,
colourful look, with pictures drawn by Gemini, offered as several themes to choose from. Only the
look changes: game rules, scoring, French text and the [design rules](../proposed-visual-direction.md#design-rules)
stay.

The per-look picture variation recorded here is superseded by [ADR 0006](0006-shared-clay-art.md).
[ADR 0009](0009-retire-selectable-looks.md) retires the selectable palettes and button shapes.

We give the app four looks the parent switches in « Espace parents ». Each is a set of colours in
`Look.java`, a chunky "press-down" button shape, and four pictures: a backdrop, a guide in two
moods and a counting star. Every game also gets one card picture. The pictures are drawn with
Gemini by `scripts/game_art.py`, approved by the parent and bundled, like the [read-aloud
clips](../read-aloud.md). The worksheet-to-game workflow draws a card picture for each new game,
so new games arrive as lively as the starters.

The choice of looks follows a review of the current app by three agents and published studies:
children prefer bright, moderately saturated colour and curved shapes, while decoration around
the task harms young children's attention (Fisher, Godwin & Seltman 2014). So pictures sit in the
frame, beside the task: the play area stays a plain panel, and counting objects are simple stars
without faces.

## Considered options

- **One fixed new look.** Simpler, but the parent asked to choose, and children's tastes differ
  between P1 and P3.
- **Hand-drawn vector art only.** Small and crisp, but far less characterful than the generated
  pictures, and slow to extend per game.
- **A rounded display font.** Declined again: the family chose Android's standard font (R13).

## Consequences

- The APK grows by about 0.7 MB for the pictures.
- [ADR 0004](0004-keep-current-play-loop-symbols.md) still holds: the OpenMoji symbols stay on the
  buttons, now alongside the new pictures.
- `LookTest` checks every look's colour pairs against the contrast rules, and
  `LookScreenshotTest` records each look on the tablet at 100% and 200% text.
