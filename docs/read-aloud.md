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
   manifest. Pass the text's view and that same key to `ReadAloudSpeakers.add`, which puts a 🔊
   beside it only while it shows the approved text. Any text, settings or audio change requires a
   new listen and approval.

Run `python3 scripts/read_aloud.py check` before committing. Gradle runs it for every app build.
The check detects missing approved clips, mismatched approvals and sources left in the asset
directory. The app reads the approved bundle entirely offline.

## A 🔊 beside each text and button

On the play-loop screens (chooser, catalogue, instructions, round and end of game), each text and
button with an approved clip has its own small 🔊 just after it on the same row
([#75](https://github.com/hershalpandya/AppForKids/issues/75)). It replaced the single « Écouter »
per screen from [#70](https://github.com/hershalpandya/AppForKids/issues/70), after the P1 child
couldn't tell which button was being read. Tapping a 🔊 reads only its own text. The 🔊 sits outside
the button, 16 dp away, and is 64 dp square like the buttons, so tapping it never presses the
button. Its accessible name is « Écouter : » followed by what it reads, such as « Écouter : Jouer ».

While a clip plays, a ring is drawn around its button, or plain text gets a light highlighter tint
and an underline. Only one clip plays at a time: any tap, on another 🔊 or anywhere else, stops it,
and so do leaving the screen and turning the tablet. Tapping the same 🔊 again starts it over.
Apart from the automatic instructions and feedback below, nothing plays by itself.

Every play-loop text in the table below is listed under `required` in the manifest, so the build
fails if one has no approved clip. A game's own text without a clip, such as a new worksheet's
title, gets no 🔊. So does a text whose words change away from its clip, such as the P3 board's
« Touche un mot à gauche. » once a word is chosen.

Child names are not read, because recording them would mean sending them to Gemini. Worked examples
(« ★ ★ ★ = 3 »), game prompts and individual answer choices are not read yet
([#71](https://github.com/hershalpandya/AppForKids/issues/71)).

| Screen       | Keys                                                                                              |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Chooser      | `who-plays`, `ask-parent-to-add-child` (no child yet), `add-child`, `parents-area`                |
| Catalogue    | `games`, `no-games` (empty filter), `change-child`, `filters`, each game's title, `clear-filters` |
| Instructions | the game's title and instructions, `play`, `back-to-catalogue`                                    |
| Round (P1)   | `next` or `finish` once answered, `back-to-catalogue`                                             |
| Round (P3)   | `pick-left-word` while no word is chosen, `finish` when done, `back-to-catalogue`                 |
| End of game  | `game-over`, `replay`, `back-to-catalogue`                                                        |

A game's own clips are keyed `game-<id>-title` and `game-<id>-instructions`.

The filter and game-card clips ([#71](https://github.com/hershalpandya/AppForKids/issues/71)) are
wired in but not yet recorded, so those texts show no 🔊 until the parent approves their clips. A
filter value is keyed by its lowercase id (`p1`, `mathematics`), and a topic by its subject and
id (`mathematics-counting`), so a new worksheet's
year, subject or topic stays silent until it is recorded. Once approved, their keys join `required` and move to the table above.

| Screen    | Keys                                                                                                                                               |
| --------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Filters   | `filters`, `filter-year-<value>`, `filter-subject-<value>`, `filter-topic-<value>` (`all` when none), `clear-filters`, `back-to-catalogue`         |
| A filter  | `year`, `subject` or `topic`; `all-years`, `all-subjects` or `all-topics`; `year-<value>`, `subject-<value>` or `topic-<value>`; `back-to-filters` |
| Game card | `game-done`, `game-previous-done` or `results-unreadable`, after the title                                                                         |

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
