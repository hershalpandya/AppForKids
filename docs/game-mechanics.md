# Extend the game mechanics

Choose the interaction that preserves what a pupil does on the worksheet. Use `tap-to-choose` for one answer among choices and `matching` for pairs spread across two columns. Add a game definition when these interactions fit the task. Add a mechanic through a reviewed code change when the pupil needs a different interaction.

## Portable game definitions

A definition is UTF-8 JSON. Its top-level fields identify the game and provide the French text shared by the Android preview and family APK.

| Field                           | Value                                                                                     |
| ------------------------------- | ----------------------------------------------------------------------------------------- |
| `schemaVersion`                 | Integer `1`.                                                                              |
| `id`                            | Stable lowercase letters or digits separated by hyphens, such as `les-mots-de-meme-sens`. |
| `revision`                      | Positive integer. Start at `1` and increase it for a changed definition.                  |
| `year`                          | `P1` or `P3`.                                                                             |
| `type`                          | `tap-to-choose` or `matching`.                                                            |
| `title`, `objective`            | Short French catalogue title and learning goal.                                           |
| `instructions`, `workedExample` | French directions and a worked example before play.                                       |
| `completionMessage`             | Optional French end-of-round message.                                                     |

Use the [P1 definition and field reference](p1-worksheet-preview.md#write-a-game-definition) for the `questions` array of `tap-to-choose`.

For `matching`, add a `pairs` array with at least two objects. Each object gives the correct pairing through its `left` and `right` text, plus `correctFeedback` and `retryFeedback`. Use distinct labels within each column. Validation trims whitespace and normalizes Unicode when checking duplicates. Left entries appear in array order and the runtime offsets the right column. The pupil taps a left entry, then a right entry, and matching retires both tiles. A wrong attempt leaves the left entry selected for retry. Use short labels and a small set of pairs that fits comfortably on the tablet. [Complete P3 working example](../app/src/petitsPas/assets/games/les-mots-de-meme-sens.json)

When Android recreates the activity, a matching round for the same game revision restores matched pairs, the selected left tile, and the last hint or success message. A changed revision or mechanic starts at the instructions. On completion, **Rejouer** starts with every pair unmatched, with no selection or feedback.

Keep source scans and review references in private authoring files. The portable definition contains game content and uses text, symbols or built-in diagrams for visual cues.

Schema 2 tap-to-choose games may set `questionOrder` to `shuffled` to ask the questions in a new random order each round; the default is `fixed`. The order is saved with the child's progress, so a resumed round asks the same questions in the same order ([#96](https://github.com/hershalpandya/AppForKids/issues/96)). Shuffle only games whose questions stand alone, not a progression from easy to hard.

A schema 2 tap-to-choose question may have `variations`: one or two other forms of the same question, written with the same fields as a question (no `variations` of their own). Forms may share a `prompt` when the visible task differs, such as a different picture, diagram, visual row or set of choices. Validation ignores choice order, surrounding whitespace, Unicode composition, spacing between counting stars, accessibility descriptions, feedback, recordings and the answer when comparing forms; changing only those does not make a new task. For games with at least three questions, no answer position may be available in every question: release validation refuses a game where some choice position can be the answer in every question of a round. A form has no `presentation` unless you add one. Recordings stay optional, as in [read-aloud](read-aloud.md): reuse an approved clip where the text matches exactly, and record new clips for a form's text only for pupils who need to hear it, above all P1 prompts and any instruction that says to listen (« Écoute… »), before releasing that revision. When a round starts it asks one of the question and its variations at random, per question, so replaying a game rarely shows the same questions. The chosen forms are saved with the child's progress, so a resumed round asks the same ones. Scoring still counts one question per slot: the maximum stays 2 points per question ([#126](https://github.com/hershalpandya/AppForKids/issues/126)). Give each question three forms (itself plus two variations) to reach the 3× target.

A schema 2 matching game may have `pairVariations`: one or two other sets of pairs, each with exactly as many pairs as `pairs` and the same pair fields, using different words of the same level (other common verbs for a conjugation game, other synonyms for a synonyms game). Each set must differ from the others as a set of pairings, ignoring order, surrounding whitespace and Unicode composition. A round plays one of the game's pairs and these sets at random; draws are independent, so the same set can come up twice in a row. The chosen set is saved with the child's progress, so a resumed round shows the same words. The score stays out of the same number of pairs ([#126](https://github.com/hershalpandya/AppForKids/issues/126)).

A schema 2 game may have a `picture` for its instructions screen, and a tap-to-choose question may have one above its choices. A picture is `{"art": "folder/name", "description": "…"}`. `art` names approved clay art bundled at `assets/art/<folder>/<name>.webp` (see [game art](game-art.md)), or a [code-drawn diagram](diagrams.md) under `diagrams/`, and `description` is what TalkBack reads, so it must not name the answer. Release validation rejects art that is not in the approved art manifest.

Schema 2 tap-to-choose questions may include `cakeDiagrams` with one to three diagrams. Each diagram has a `shape` of `round` or `square`, a `parts` count of 2, 4 or 8, a `highlighted` count from 0 to `parts`, and a French `description` for accessibility. The renderer draws equal-area parts. Keep `visualRows` as an empty array when the diagram is the only visual.

## Add a different interaction

1. Define the pupil’s actions, valid and invalid responses, progress, completion and retry. Specify how the game restores state and what replay resets.
2. Describe the new `type` and its game data in this guide. Follow [GameDefinition](../app/src/main/java/be/hershalpandya/appforkids/GameDefinition.java) and [game format validation](../scripts/game_format.py) to add the corresponding parser and checks. Require information needed to play and reject incomplete or inconsistent answers with a field-level diagnostic. If the mechanic requires packaged assets, validate those paths and include only the approved assets during packaging.
3. Add the round rules and render the controls in [MainActivity](../app/src/main/java/be/hershalpandya/appforkids/MainActivity.java). Use the same parser, rules and UI in preview and release. Follow [MatchingRound](../app/src/main/java/be/hershalpandya/appforkids/MatchingRound.java) for matching selection, retry and progress. Keep instructions, feedback and controls readable in French, with text or symbols for feedback and large touch targets.
4. Add a small synthetic working definition. Run `python3 scripts/release.py validate /path/to/example.json`, open it with `scripts/preview-worksheet.sh`, and review each answer and hint. Add coverage through the approval CLI and installed APK controls for the new interaction, plus a check that existing games still open. [P3 example workflow](p3-worksheet-preview.md)
5. Submit the runtime, validation, tests and working example for code review. After reviewing the exact draft in the preview, use the [approval and signed release commands](parent-handoff.md#validate-and-approve-the-exact-revision) to include it. For a bundled starter, include its catalogue entry and record the digest of its approved definition in [the starter approvals](../app/src/petitsPas/starter-approvals.json).
