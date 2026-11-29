# Petits Pas: visual direction and design proposal

**Status: implemented and reviewed on the family tablet on 29 November 2026 ([#36](https://github.com/hershalpandya/AppForKids/issues/36)).** The family chose Petits Pas, direction C (blue, purple and green), illustrations throughout, and the separate preview label **Petits Pas · Aperçu** on 27 November 2026. On 29 November 2026 they agreed the design rules below after the [design research](kids-app-design-research.md) ([#42](https://github.com/hershalpandya/AppForKids/issues/42)). This document and the Android resources are the shared source for the family and preview builds. A preliminary web check on 2026-11-27 found an unrelated [Petits Pas Android app](https://play.google.com/store/apps/details?id=com.petitspas.app) and [Pathstone : Petits pas](https://apps.apple.com/fr/app/pathstone-petits-pas/id6804307935) for children. This is not a trademark search or clearance; assess naming before broader distribution.

## Design rules

Agreed by the family in [#42](https://github.com/hershalpandya/AppForKids/issues/42). Each rule names its research item.

- **Visible edges (R2).** Every button, answer tile and card shows its edge at 3:1 or more against the page. Secondary buttons and tiles have a 2dp `primary` outline (8.2:1 on the page), main buttons are filled with `primary`, and cards have a 2dp `control_edge` outline (4.6:1 on the page, and at least 4.1:1 on the pale card colours). Keyboard focus adds a 4dp `text_primary` ring.
- **Selection is never colour alone.** The chosen P3 word is filled and starts with « ● », and « Mot choisi : … » names it. Matched words start with « ✓ ».
- **Space around answers (R5).** P1 answers are 24dp apart. « Retour au catalogue » sits 40dp below the answers, or in the other pane on a wide screen, and « Changer d’enfant » appears only on the game list, never during a game (C6).
- **Large text in landscape (R10).** On a wide screen (840dp or more) the game screens use two side-by-side panes: the task (objects to count, or the chosen word and feedback) on one side, the answers and main button on the other. At the tablet size, the answers, tiles and main button are on the first screen with no scrolling at 100%, 130% and 200% text. The Android 12 screenshot checks enforce this ([ADR 0003](adr/0003-jvm-screenshot-tests.md)). Words in matching tiles never break mid-word: the tiles shrink together, to no less than 16sp.
- **Calm play area (C4, R11).** Illustrations and celebrations stay outside the question and answer area. Celebrations are short and never flash.
- **Results are information only (C5).** The child sees their own ★ and best result after play. There are no rankings or comparisons between siblings, and no prizes announced in advance.
- **No pressure (R7).** No streaks, timers, countdowns, unlockables, collectible currencies, random rewards, autoplay to the next game, characters that pressure the child, or notifications.
- **Font (R13, declined).** Keep Android's standard sans-serif. The family declined a school-style single-storey « a »/« g » font: there is no evidence of a reading benefit.
- **Filters (C3).** One « Filtres » button above the games, so the games come first. It opens full-size buttons for Année, Matière and Sujet rather than list rows. [#35](https://github.com/hershalpandya/AppForKids/issues/35) owns the catalogue layout.

## Name and feeling

On 2026-11-27, the family chose **Petits Pas** as the app name and asked for a **brighter, more colorful** style. The family also chose to show all games with optional year, subject and topic filters; the catalogue layout remains open. These are user choices, not yet an implemented redesign. Check possible name conflicts before adoption; this is not a clearance claim. The separate preview is labelled **Petits Pas · Aperçu**.

Explore a cheerful, colorful workspace using multiple distinct accents, clear light surfaces and recognizable shapes. Color should support the activity without obscuring the worksheet task or implying an answer. Use flat, rounded decorative illustrations throughout, separate from instructional text and answer cues. Counting objects must remain distinct and countable; avoid decorative motion that distracts from play.

## Shared design source and candidate tokens

This document is the human-readable source of intent. Both builds consume the same `app/src/main/res/values/colors.xml`, theme, illustration and activity components; only the preview app name is overridden in debug resources. Game definitions remain content, not an additional theme. Review changes here and in executable resources together.

| Role                          | Example direction to explore                           | Intended use                                           |
| ----------------------------- | ------------------------------------------------------ | ------------------------------------------------------ |
| `surface` and `surfaceRaised` | Light neutral surfaces, with room for colorful accents | Backgrounds, cards and interaction areas               |
| `textPrimary`                 | Dark readable ink                                      | Main text on light surfaces                            |
| `primary` and `onPrimary`     | Saturated action color with contrasting text           | Primary actions, links and selection outline           |
| `accent`                      | Additional distinct bright colors                      | Navigation and decoration without encoding correctness |
| `success` and `attention`     | Distinguishable colors with contrasting text           | Feedback paired with words or a symbol                 |

Current text combinations have calculated contrast ratios: primary purple on white 8.89:1 and on pale purple 7.38:1; ink on the page 13.99:1 and on the green instruction surface 12.97:1; star ink on green 7.28:1. These are digital calculations, not a substitute for physical-tablet review.

Check actual foreground/background combinations for at least 4.5:1 normal text contrast and 3:1 for large text and meaningful control boundaries; adjust candidates where necessary. Never convey correctness or selection by color alone. Use the platform sans-serif for readable French accents, with candidate sizes of 20sp body, 24sp instruction/section title and 30sp screen title, adapted for available width and user font scaling. Avoid fixed-height text containers; wrap long labels without clipping. Use at least 48 × 48dp interactive targets with space between them (the current buttons already set a 64dp minimum height); keep target bounds visible and independently tappable. Provide text labels, accessible names and clear focus and selected states. Do not rely on icons or sound alone.

Reusable components should include a screen heading and back/return action, game cards, optional year/subject/topic filter controls, primary and secondary buttons, instruction panel, progress indicator, answer or matching tile, feedback panel and completion panel. Each needs default, pressed, focused, disabled and, where relevant, selected/correct/retry states. Wording and layout should remain understandable without decoration. Confirm with the accessibility tree, large text and target tablet review before calling the design accessible.

## Application across the experience

| Surface           | Proposed treatment                                                                                                                                                                | Preserve and review                                                                                                           |
| ----------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------- |
| Year filter       | An optional, clearly labeled control for narrowing the catalogue by year; its layout remains open.                                                                                | P1 and P3 remain discoverable, and a child can see all games without selecting a year.                                        |
| Catalogue         | Show all games initially, with optional year, subject and topic filters and consistent game cards with readable titles and descriptions. The filter and card layout remains open. | Both existing games remain discoverable; provide a clear way to remove filters and recover from no matches.                   |
| Game instructions | One instruction panel, example where supplied, prominent start and a secondary return action.                                                                                     | Show the authored instructions and examples without obscuring them.                                                           |
| P1 counting       | Spacious, countable objects and large answer buttons; feedback in words plus a visual cue.                                                                                        | Wrong answer hint, correct feedback, question progress and retry remain clear.                                                |
| P3 matching       | Two clearly separated columns in French reading order, large word tiles and a visible selection cue.                                                                              | Selection, matched state, retry hint, progress and completion remain understandable; do not reorder pairs unexpectedly.       |
| Completion        | Colorful celebration, a textual completion message and distinct replay and catalogue actions.                                                                                     | No animation required to understand completion or navigate away.                                                              |
| Worksheet preview | Same components and interaction states, with a persistent, legible preview identity that distinguishes the separate preview app; its exact label is open.                         | Drafts remain private; authored content and parent review stay intact. Preview must not appear to approve or release a draft. |

These are presentation proposals, not changes to game rules, worksheet answers, approval or release behavior. The preview is a separate package sharing parser and round rules with the family app; align presentation without merging the workflows.

## Proposed adoption and verification

1. Build and review examples of the brighter direction, including palette, illustration and preview label, on the target tablet. Record the family’s remaining choices here, then create small implementation issues with owners, dependencies and observable acceptance criteria. Agree how shared Android resources are consumed by both builds first.
2. Introduce shared resources and components, then migrate the catalogue and optional filters together so navigation is coherent. Coordinate with the classification plan and check both P1 and P3 games remain discoverable and open offline.
3. Migrate instructions and P1 counting, then P3 matching and completion. Verify behavior after each slice, including retry and return paths; preserve round recreation behavior.
4. Apply the same resources to worksheet previews and review a representative P1 and P3 draft. Keep preview identity and the private review/approval boundary. Update authoring guidance only after the design is agreed.
5. Review the integrated result on the family's target tablet before release; record findings and fix or explicitly accept them before shipping. Existing signed update and recovery checks remain applicable.

For each implementation slice, run the existing user-visible APK and worksheet preview smoke checks appropriate to it: both offline starters, preview fixtures, and the signed in-place update when release behavior is affected (see [Android APK testing](wiki/android-apk-testing.md) and the [preview guide](p1-worksheet-preview.md)). These checks exercise behavior rather than asserting exact colors. On the actual target tablet, record tablet model, Android version, APK/version and date; inspect the all-games catalogue and optional filters, instructions, both games, completion and both previews at normal and enlarged text settings. Check French labels and feedback for clipping, contrast and reading comfort, consistent components and states, 48dp minimum targets and spacing, and that children can tap intended controls without accidental neighboring taps. Try filtering and clearing filters, the no-matches state, selection, wrong/correct feedback, replay and return; check meaningful labels, focus and selected states in the accessibility tree (`uiautomator dump`). Capture issues or screenshots without private worksheet or child data, and record reviewer, outcome and follow-up owner. Automated emulator smoke results do not substitute for this physical review. The family decided on 29 November 2026 not to run TalkBack on the tablet: read-aloud will use pre-recorded, verified French audio bundled in the APK ([#40](https://github.com/hershalpandya/AppForKids/issues/40)), because TalkBack and device voices differ across Android devices.

## Decisions awaiting review

| Question                 | Proposed next step                                                                                                                                       |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Name conflicts           | Check the name for conflicts before wider distribution; the current choice is not a clearance claim.                                                     |
| Palette and illustration | Family reviews the implemented blue, purple and green direction and illustrations on the tablet; refine if needed.                                       |
| Tokens and accessibility | Done in #36: measured pairs are in the design rules above, and the tablet review is recorded there.                                                      |
| Catalogue layout         | Agreed in #42: one « Filtres » button, with games first. Delivered in #35.                                                                               |
| Scope and sequencing     | Maintainer turns agreed decisions into independently verifiable issues; coordinate catalogue changes with the separate classification and profile plans. |
| Tablet review            | Done on the family Galaxy Tab A7 on 29 November 2026 (#36). Repeat it for each change the child sees.                                                    |
