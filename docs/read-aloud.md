# Offline read-aloud clips

Read-aloud clips use Google's Gemini text-to-speech (`gemini-3.8-flash-tts`) with the **Kore**
voice, which the family chose by ear on 29 November 2026 ([#70](https://github.com/hershalpandya/AppForKids/issues/70)).
Good French pronunciation matters, not a Belgian accent. `scripts/read_aloud.py` runs on the
maintainer's Mac and sends only the child-facing French text, never names or profiles. The app
itself never calls Gemini: it plays the approved MP3s bundled in the APK, offline. The maintainer
read Gemini's API terms as allowing this, since an adult uses the API on their own computer and
only the finished audio ships.

The API key stays in the macOS Keychain. The script reads the item named `GEMINI API KEY`, or the
name in `GEMINI_KEYCHAIN_ITEM`, each time it runs.

## Generate and approve

1. Put the clips' keys and exact texts in a JSON file, such as `{"play": "Jouer"}`, and choose a new
   review folder outside the app's asset directory. The tool reads up to 600 characters of text in
   one call, with long pauses between texts, then cuts the audio at those pauses. If a cut doesn't
   match its text, it falls back to one call per text. Gemini bills by token, not by call, so
   batching saves calls against the free tier's per-minute limit, not money; on a 429 the tool
   waits a minute and tries again. It writes `<key>.mp3` (48 kbps mono, about 6 KB per second) for
   each text and prints the exact text, settings and file hash to approve.

   ```sh
   uv run --with lameenc python scripts/read_aloud.py generate texts.json "$TMPDIR/review"
   ```

2. Have the parent listen to the entire file and confirm the text, pronunciation and absence of
   noise or music. Put the approved bytes in `app/src/main/assets/audio/<key>.mp3` and add the
   entry under `clips` in `app/src/main/assets/audio/manifest.json`. Use a lowercase,
   hyphen-separated key. Set the entry's `text` and `settings` from the tool's output, and add
   `approval` with the same `text` and `settings`, the output's `sha256`, the approving parent's
   name in `by` and the approval `date` in YYYY-MM-DD form.
3. For each clip used by a screen, put its key and exact displayed text in `required` in the same
   manifest. Pass that same key and current text to `ReadAloudPlayer.Clip` when creating the
   sequence. Use `canPlay` to decide whether to show the read-aloud control. Any text, settings or
   audio change requires a new listen and approval.

Run `python3 scripts/read_aloud.py check` before committing. Gradle runs it for every app build.
The check detects missing approved clips, mismatched approvals and sources left in the asset
directory. The app reads the approved bundle entirely offline.

## One 🔊 per screen

Each play-loop screen (chooser, catalogue, instructions, round and end of game) has one « Écouter »
control beside the app's name ([#70](https://github.com/hershalpandya/AppForKids/issues/70)). It
reads the screen's instruction, then names each control in turn. While a button is named, a ring
is drawn around it; while text is read, it gets a light highlighter tint and an underline. The page
scrolls a control below the fold into view, but the layout and focus never move. Tapping
« Écouter » again starts over; any other tap, leaving the screen or turning the tablet stops it.

Every play-loop text in the table below is listed under `required` in the manifest, so the build
fails if one has no approved clip. A game's own text without a clip, such as a new worksheet's
title, is skipped, and a screen with no approved step shows no « Écouter ».

Child names are not read, because recording them would mean sending them to Gemini. Worked examples
(« ★ ★ ★ = 3 »), game prompts and individual answer choices are not read yet
([#71](https://github.com/hershalpandya/AppForKids/issues/71)).

| Screen       | Keys, in reading order                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Chooser      | `who-plays`, `ask-parent-to-add-child` (no child yet), `add-child`, `parents-area`                |
| Catalogue    | `games`, `no-games` (empty filter), `change-child`, `filters`, each game's title, `clear-filters` |
| Instructions | the game's title and instructions, `play`, `back-to-catalogue`                                    |
| Round (P1)   | `next` or `finish` once answered, `back-to-catalogue`                                             |
| Round (P3)   | `pick-left-word` while no word is chosen, `finish` when done, `back-to-catalogue`                 |
| End of game  | `game-over`, `replay`, `back-to-catalogue`                                                        |

A game's own clips are keyed `game-<id>-title` and `game-<id>-instructions`.

## Automatic instructions and feedback

Opening a game's instructions reads just the instructions once. Starting the round or moving to the
next question is silent. A correct answer plays « Bravo ! ». A wrong answer reads the displayed
correction if it has an approved clip. Matching plays feedback after the right-side choice.
The same player handles both automatic audio and 🔊, so clips replace one another. Leaving, turning
the tablet or tapping elsewhere stops playback.

« Lecture audio automatique » in Espace parents starts enabled and is saved on the device.
Turning it off leaves 🔊 available. The written feedback stays visible in either setting.
The starter games' corrections use `game-<id>-retry-<number>`, numbered from 1 in game order.
The player checks the exact text against the approved clip, so a new worksheet correction stays
silent until it has a matching recording.
