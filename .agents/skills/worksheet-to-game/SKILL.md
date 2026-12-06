---
name: worksheet-to-game
description: Turn worksheet images, a scanned PDF, a transcription or a researched topic into a playable AppForKids draft for Petits Pas P1–P6, Kleine Stapjes Leerjaar 1–6 or Little Steps Classes 1–5. Use for a new worksheet game, a game with no worksheet, or a parent's correction to an existing draft.
---

## Resolve a new request

Before creating a new draft, collect the source language, target app, school level and learning
goal. Reuse choices the parent supplied. Identify the source language from the material when
clear. Mark a choice unresolved when it is missing, uncertain or has more than one material
interpretation. Do not infer the target app from the worksheet language. For a correction, locate the existing app/game folder and reuse its saved intake. If lookup
has no unique match, ask the parent for the folder. A different target app starts an independent
draft and must pass intake for that app.

Write these choices as UTF-8 JSON in the private working folder, using `sourceLanguage`,
`targetApp`, `grade`, and `learningGoal`; use `null` for an unresolved value. Set
`adaptationRequested` to `true` only for an explicit adaptation request. Run
`python3 scripts/worksheet_intake.py < /path/to/intake.json`. The command returns JSON on stdout:
`ok: false` contains field-level `issues` and their valid `options`; `ok: true` contains the
resolved `intake`, `profile`, `grade`, `route`, and `reviewRequirements`. A nonzero exit means
the intake is not resolved.

Ask the parent only about unresolved choices, preserving the other values, then run the command
again. Explain an unsupported cross-language route using its returned message; never start a draft
for it. Once `ok` is true, use the resolved profile, grade and route for the draft, apply every
returned review requirement, and save the complete result in the private source review. Petits
Pas accepts P1 to P6, Kleine Stapjes Leerjaar 1 to 6 and Little Steps Classes 1 to 5.
The registry's `draftGrades` defines the supported grades.

Each app writes in its own language, with its own guidance. Wherever a step below says the app's
language review, level guidance, curriculum or typography checker, use the row of the target app:

| App            | Language review                  | Level guidance                                                                  | Curriculum                                                                                     | Typography checker                   |
| -------------- | -------------------------------- | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- | ------------------------------------ |
| Petits Pas     | `french-language-review`         | [French level guidance](../../../docs/french-level-guidance.md)                 | FWB référentiels (for example [mathematics](https://ifpc.cfwb.be/v5/documents/tc/refMATH.pdf)) | `scripts/check_french_typography.py` |
| Kleine Stapjes | `flemish-dutch-language-review`  | [Flemish level guidance](../../../docs/flemish-level-guidance.md)               | Flemish minimumdoelen and the school's own materials                                           | `scripts/check_dutch_typography.py`  |
| Little Steps   | `indian-english-language-review` | [Indian English level guidance](../../../docs/indian-english-level-guidance.md) | CBSE frameworks, NCERT class materials and the school's own materials                          | Shared draft check                   |

## Read the source

For a new draft, take the worksheet batch, intended year, learning goal and teaching constraints. Read each supplied JPG, PNG or PDF page with the available image or document tools. If a page is unreadable, ask for a page-labelled transcription, including the relevant diagram. Use the parent's prompt to select exercises. Record page and item references, what each item says or shows, and conflicts or missing information. Set uncertain exercises aside and use the readable ones. Ask specific questions for decisions that need the parent.

With no worksheet, research the topic instead: dispatch a subagent on a cheaper model to find year-level teaching sources in the app's language and curriculum (for Petits Pas: FWB references, CP fiches, ESA, NASA, CNES pages; for Kleine Stapjes: minimumdoelen, leerplannen, Flemish method pages; for Little Steps: CBSE circulars, NCERT frameworks and class materials) and report each fact with its URL. Mark every claim it could not source, and settle it before it reaches a question. Record the sources in the source review.

## Create or revise the draft

Read the [visual source](../../../docs/proposed-visual-direction.md) and [classification contract](../../../docs/classification-contract.md). Choose the year and every applicable reviewed subject and topic; surface uncertain or missing vocabulary to the parent instead of guessing. Author new classified drafts with schema 2 and show the resolved labels to the parent. Use the [P1 tap-to-choose format](../../../docs/p1-worksheet-preview.md) when the pupil picks one answer and the [P3 matching workflow](../../../docs/p3-worksheet-preview.md) when the pupil pairs items. Check the level and terminology against the worksheet and the app's curriculum. Take the reading load from the app's level guidance and the subject content from its curriculum for that subject and year; record the source page and the grade guidance used under `## Grade guidance` in the source review; the private draft command refuses a revision without it. For conjugation, follow [conjugation games](../../../docs/conjugation-games.md). Keep the game JSON, source review and answer key in the parent's private folder outside the checkout. Use a temporary private folder if the parent has provided attachments without an output path. Keep only game content in the JSON. Write every success feedback, retry hint and completion message to the [feedback wording rules](../../../docs/feedback-wording.md). Don't write the answer key by hand: the private draft command generates it for that exact revision, listing the displayed prompts and choices or matchable tiles, each solution, success feedback and retry hint.

Vary where the answer sits among the choices; release validation refuses a game whose answer is always the same choice. Set `questionOrder: "shuffled"` when each question stands alone. For pictures, draw approved clay art with `scripts/game_art.py` and use a `picture` whose description never names the answer ([game mechanics](../../../docs/game-mechanics.md)).

For a correction, reopen the latest saved game and source review. Apply the parent’s correction
under the same app and game ID, increment the revision by one, and update the source review.
Keep working copies until the revision has passed review. Save the new or corrected revision
using the [private draft workflow](../../../docs/worksheet-drafts.md), which preserves the intake
and revision history and generates the matching answer key. For an older unmanaged draft,
resolve its intake and save it into a private folder first.

## Review the draft

Dispatch one reviewer per lens the content needs, in parallel, on a cheaper model: subject accuracy with sources (science, mathematics), and phonetics and reading pedagogy when the game teaches syllables or sounds. Give each the draft paths and ask for numbered findings marked must-fix, optional or uncertain. The language lens is the app's language review, below. The step is done when every must-fix is applied, each optional one is applied or declined in the source review, and the uncertain ones are listed for the parent.

Before every preview, for a new draft and after each correction, call the Skill tool with the
app's language review on that revision. Record its language review section in the source review;
the private draft command copies it into the generated answer key and checks the app's
typography. The step is done when both files contain the review for that revision and the app's
typography checker exits 0 on the draft.

After the language review, follow [worksheet presentation guidance](../../../docs/parent-handoff.md#symbols-and-read-aloud-for-worksheet-drafts) to decide which prompts, choices and feedback need symbols or audio for this worksheet and year. Record the rationale, exact texts, keys and approval status in the private source review. Add the symbols and approved clip keys to the draft, then check them in the preview.

## Make it lively

Every new game gets its own card picture, so it looks as lively as the starters in all four looks. Follow [Draw a game's card picture](../../../docs/game-art.md#draw-a-games-card-picture): describe what the picture shows in a few English words, draw it with `scripts/game_art.py card` into the private folder, and redraw it until it shows the activity without letters, numbers or the answer. Record the prompt and file in the source review. For counting, write objects as rows of `★` in `visualRows` so each look shows its own star picture; choose another character only when the worksheet counts something else, and say so in the source review. Show the parent the picture with the draft, approve it into the APK, then rebuild the preview. A draft without an approved picture shows its subject symbol, so the preview never waits on art.

## Open the preview

Select an Android emulator using `adb devices` and `ANDROID_SERIAL` when needed. Start a tablet AVD with its window visible. If no AVD exists, use the [CI tablet setup](../../../.github/workflows/android-apk.yml) as a reference and select a system image that matches the host architecture. Save the reviewed revision with the private draft command and use the printed game path as
`draft_path`. Complete the private [review evidence](../../../docs/worksheet-drafts.md#review-before-each-preview) for that revision. From the checkout, include the app ID as `app` in the game JSON and run `bash scripts/preview-worksheet.sh --review "$review_path" --snapshot "$snapshot_path" --build "$draft_path"` with a private snapshot path to build, install and launch the preview app. After a correction, review the new revision and use its new evidence; omit `--build` only when the installed APK has the required assets.

Inspect the preview app (**Petits Pas · Aperçu**, **Kleine Stapjes · Proefversie**, **Little Steps · Preview**) for its draft banner (**Aperçu du brouillon**, **Voorbeeld van het ontwerp**, **Draft preview**) and resolve any draft error (**Impossible d’ouvrir le brouillon.**, **Het ontwerp kan niet geopend worden.**, **Couldn’t open the draft.**). In the all-games catalogue, check the draft’s year and resolved labels, exercise applicable year, subject and topic filters, clear filters and check no-match recovery. A same-ID draft replaces the bundled game and uses its own classification. Open the draft by title and play it against the answer key, including wrong answers, retry hints, correct feedback, completion, replay and return. Check legibility, countable objects, tile states and touch targets against the visual source. Relaunch the preview with `--look papier`, `--look cosmos` and `--look argile` (the default is `bonbon`) and check the card picture, the counting stars and the feedback cards in each look. For a correction, navigate to each changed part and verify the revised content is visible, even when the title is the same. Reopen the verified draft at its instructions screen before reporting it ready.

Give the parent the source review, answer key, preview title, app ID, game ID, revision, classification and fingerprint printed after opening. List any language findings marked **uncertain, for the parent**. If no emulator is available, open the separate debug preview on the family tablet using the [tablet instructions](../../../docs/agents/developing.md#the-family-tablet).

Ask for one approval in chat for the identified fingerprint. Record it and build from the saved snapshot using the [parent handoff](../../../docs/parent-handoff.md#validate-and-approve-the-exact-revision). Keep approved snapshots in the private workspace until the lead developer chooses to remove them.
