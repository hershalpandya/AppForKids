---
status: accepted
---

# Retire selectable looks

AppForKids will use one fixed look for now: the current default Pâte à modeler look.
Retire the other palettes and button shapes and remove the look picker from parent settings.
One look simplifies the settings and reduces the number of colour combinations and screen
layouts we maintain and test.

This supersedes the selectable looks in [ADR 0005](0005-selectable-looks-with-generated-pictures.md)
and the palette and button-shape choice retained in [ADR 0006](0006-shared-clay-art.md).
The apps continue to share the clay artwork.

## Consequences

- After an update, families who selected another look see Pâte à modeler. An old look preference
  has no effect, and profiles and game progress are preserved.
- Once the look picker and extra looks are removed, visual checks cover the retained look.
