# Symbols on Petits Pas controls

The play loop's controls show an [OpenMoji](https://openmoji.org) symbol beside their French words ([#69](https://github.com/hershalpandya/AppForKids/issues/69), part of [#40](https://github.com/hershalpandya/AppForKids/issues/40)). The words always stay and are the control's accessible name. The symbol is decorative and sits on a white disc at the start of the button.

## Rules (R6)

- One meaning per symbol, used the same way on every screen. Before adding a control, reuse the symbol that already means its action. Pick a new one only for a new meaning, and add it to the table below.
- Symbols are literal and simple, and never appear among counting objects or answer tiles.
- A game card shows the symbol of its first subject (R9). A game in a subject with no symbol of its own, or a worksheet draft with no classification, shows the puzzle piece.
- The filter screens use the same symbols: `symbol_back` for « Retour aux filtres », `symbol_clear_filters`, and each subject's own picture for its choice ([#71](https://github.com/hershalpandya/AppForKids/issues/71)). Espace parents and the parent dialogs have no symbols yet; see the question on #71.

## Symbols in use

All symbols come from OpenMoji **17.0.0**, colour set (`color/svg/<code>.svg` in [hfg-gmuend/openmoji](https://github.com/hfg-gmuend/openmoji/tree/17.0.0/color/svg)), licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). The credit line is in Espace parents.

| Drawable               | Meaning                                 | OpenMoji               | Recolouring                                                                                |
| ---------------------- | --------------------------------------- | ---------------------- | ------------------------------------------------------------------------------------------ |
| `symbol_child`         | This child plays (chooser name buttons) | 1F9D2 child            | shirt → `illustration_green`                                                               |
| `symbol_change_child`  | « Changer d’enfant »                    | 1F465 two silhouettes  | silhouettes → `illustration_blue`                                                          |
| `symbol_play`          | « Jouer »                               | 25B6 play button       | triangle → `illustration_green`                                                            |
| `symbol_back`          | Go back (« Retour au catalogue »)       | 2B05 left arrow        | arrow → `primary`                                                                          |
| `symbol_next`          | « Suivant »                             | 27A1 right arrow       | arrow → `illustration_blue`                                                                |
| `symbol_replay`        | « Rejouer »                             | 1F501 repeat           | arrows → `primary`, strokes 2 → 4 to read small                                            |
| `symbol_finish`        | « Terminer »                            | 1F3C1 chequered flag   | outline only                                                                               |
| `symbol_mathematics`   | Mathematics game card                   | 1F522 numbers          | dark squares → `illustration_blue`                                                         |
| `symbol_language`      | The app's own language game card        | 1F4D6 open book        | cover → `primary`, top cover → `primary_light`                                             |
| `symbol_game`          | Game card in any other subject          | 1F9E9 puzzle piece     | pieces → `illustration_blue` and `illustration_green`                                      |
| `symbol_filters`       | « Filtres »                             | 1F50D magnifying glass | handle → `primary`, rim → `primary_light`, lens shine → `illustration_blue`                |
| `symbol_clear_filters` | « Effacer les filtres »                 | 1F9F9 broom            | handle → `star_ink`, band → `illustration_blue`                                            |
| `symbol_year`          | A year filter (« Année : … », P1 to P6) | 1F4C5 calendar         | header → `primary`, page curl → `primary_light`                                            |
| `symbol_subject`       | A subject filter (« Matière : … »)      | 1F4DA books            | covers → `primary`, `illustration_blue`, `illustration_green`; top cover → `primary_light` |
| `symbol_topic`         | A topic filter (« Sujet : … »)          | 1F3F7 label            | label → `star_ink`                                                                         |
| `symbol_listen`        | 🔊 beside a text or button (read it)    | 1F50A speaker          | body → `primary`, cone → `primary_light`, waves → `illustration_blue`, 2 → 4               |
| `symbol_point`         | One point on the points card (#125)     | 1F338 cherry blossom   | leaf → `illustration_green`; petals and centre keep OpenMoji's pink and yellow             |

In every symbol, black outlines and shapes become `text_primary` and white stays white. Skin, hair and the broom's bristles keep OpenMoji's yellows. The drawables refer to the palette in `colors.xml`, so a palette change recolours them.

## Adding a symbol

1. Download the colour SVG for the pinned OpenMoji version.
2. Change its colours as above: black to `text_primary`, OpenMoji accents to the nearest Petits Pas colour, and give unfilled shapes the `text_primary` fill they get by default.
3. Turn `<polygon>`, `<polyline>`, `<line>`, `<rect>`, `<circle>` and `<ellipse>` into `<path>` elements (apply any `transform` to the coordinates), then convert with [svg2vectordrawable](https://www.npmjs.com/package/svg2vectordrawable) 2.x (`s2v -i in.svg -o out.xml`). The converter silently drops polygons and lines, so compare the shape count with the SVG.
4. Replace palette hex colours with `@color/…` references, and start the file with a comment naming the OpenMoji code and version.
5. Add a row above, and re-record the screenshot goldens.
