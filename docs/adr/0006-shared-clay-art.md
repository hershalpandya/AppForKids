---
status: accepted
---

# Share pâte-à-modeler pictures across every look

On 30 November 2026 the parent asked for every illustration to use the Pâte à modeler style, with
the same pictures across all selectable looks. Keep the four looks' colours and button shapes, but
use one shared backdrop, snail, cheerful snail and counting star for every look. Give game cards the
same clay style.

`Look` resolves every picture to `art/argile`, regardless of its selected colour look. The bundled
art manifest requires only that shared set plus the shared game-card pictures. `scripts/game_art.py`
generates and approves those assets, and the app continues to work offline after packaging.

This supersedes the per-look illustration arrangement in [ADR 0005](0005-selectable-looks-with-generated-pictures.md).
It left the four colour palettes and button shapes selectable.
[ADR 0009](0009-retire-selectable-looks.md) retires that choice and retains the shared clay art.

## Consequences

- The catalogue and every game keep one consistent illustration style when a parent changes looks.
- The APK no longer includes duplicate mascot, backdrop or star images for the other looks.
- `LookScreenshotTest` still checks all colour palettes and confirms each look renders with the
  shared pictures.
