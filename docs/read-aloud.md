# Offline read-aloud clips

New read-aloud clips default to Gemini 3.8 Flash-Lite TTS (`gemini-3.8-flash-lite-tts`) with the
**Kore** voice, which the family chose by ear on 29 November 2026 ([#70](https://github.com/hershalpandya/AppForKids/issues/70)).
Approved Gemini 3.8 Flash TTS recordings can share the bundle with Flash-Lite recordings.
Pass `--model gemini-3.8-flash-tts` to generate with Flash TTS for comparison.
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
   one call (tested on 3 December 2026: one 30-text, 1,468-character batch did not cut, and its halves cost about 13 requests against 3 at 600 characters, so do not raise the cap), with long pauses between texts, then cuts the audio at those pauses. If a cut doesn't
   match its text, it splits the batch in halves, and a text with a « … » blank or a worked
   example is always sent alone. Gemini bills by token, but its daily limit counts requests, so
   batching saves requests. Speech goes to the cheapest model with requests left today
   (Flash-Lite TTS, then Flash TTS). The tool starts requests at 60% of the model's stored limit
   and counts each one against 90% of its daily limit (`scripts/gemini_limits.py`, with the date
   the limits were read; `--rpm` overrides the pace), retries included. It refuses a run that
   needs more requests than are left today. `read_aloud.py plan texts.json` shows the count first.
   On a 429, it waits at least a minute and honors any longer retry delay from Gemini. It writes `<key>.mp3` (48 kbps mono, about 6 KB per second) for
   each text, and `review.json` with the exact text, settings and file hash to approve, after each
   clip. If a run stops, run the same command on the same folder to resume it.

   ```sh
   uv run --with lameenc python scripts/read_aloud.py generate texts.json "$review"
   ```

2. Run `uv run python scripts/read_aloud.py transcribe "$review"`. It transcribes each
   clip with Gemini, marks the ones whose words differ from the text with `≠` and exits 1 if any
   do. Regenerate those, alone or with `--model gemini-3.8-flash-tts`: Flash-Lite garbles a lone
   short word such as « un », and the transcript catches it. The transcript also flags words that
   only sound alike, such as « ses » and « ces », and numbers written as digits: read each `≠`
   before regenerating it. When the parent has delegated
   listening (30 November 2026), a clean transcript is the approval: put
   `Claude (transcript check delegated by the parent)` in `by`.
   Otherwise have the parent listen to the entire file and confirm the text, pronunciation and absence of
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
the button, 8 dp away, and has a 48 dp touch target. Its icon uses the look's muted edge colour
without a raised circle, so it stays easy to find among many labels without dominating the page.
Its accessible name is « Écouter : » followed by what it reads, such as « Écouter : Jouer ».
On the instructions, round and end screens of P3 and later games, each 🔊 stays dimmed
and disabled for the first 30 seconds its text is shown. New feedback gets its own wait.
The parent’s automatic audio setting applies separately.

While a clip plays, a ring is drawn around its button, or plain text gets a light highlighter tint
and an underline. Only one clip plays at a time: any tap, on another 🔊 or anywhere else, stops it,
and so do leaving the screen and turning the tablet. Tapping the same 🔊 again starts it over.
Apart from the automatic instructions and feedback below, nothing plays by itself.

Every bundled app text in the table below is listed under `required` in the manifest, so the build
fails if one has no approved clip. Worked examples use `game-<id>-worked-example` and get a 🔊 when
that exact clip is approved. A game's own text without a clip, such as a new worksheet's title, gets
no 🔊. So does a text whose words change away from its clip, such as the P3 board's
« Touche un mot à gauche. » once a word is chosen.

Child names stay on the device. A worksheet can opt in to symbols and approved clips for its game
text through the [worksheet presentation fields](#worksheet-presentation).

| Screen         | Keys                                                                                                                                               |
| -------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Chooser        | `who-plays`, `ask-parent-to-add-child` (no child yet), `add-child`, `parents-area`                                                                 |
| Catalogue      | `games`, `no-games` (empty filter), `change-child`, `filters`, each game's title, `clear-filters`                                                  |
| Filters        | `filters`, `filter-year-<value>`, `filter-subject-<value>`, `filter-topic-<value>` (`all` when none), `clear-filters`, `back-to-catalogue`         |
| Filter choices | `year`, `subject` or `topic`; `all-years`, `all-subjects` or `all-topics`; `year-<value>`, `subject-<value>` or `topic-<value>`; `back-to-filters` |
| Game card      | `game-done`, `game-previous-done` or `results-unreadable`, after the title; `best-score` and `in-progress` lines, read in parts (below)            |
| Instructions   | the game's title, instructions and worked example, `play`, `back-to-catalogue`                                                                     |
| Round (P1)     | `next` or `finish` once answered, `back-to-catalogue`                                                                                              |
| Round (P3)     | `pick-left-word` while no word is chosen, `finish` when done, `back-to-catalogue`                                                                  |
| End of game    | `game-over`, `replay`, `back-to-catalogue`                                                                                                         |

A score line is read in parts: « Meilleur score » or « En cours », the number, « sur », then the
total, from `best-score`, `in-progress`, `number-0` to `number-40` and `out-of`. « En cours » reads
only the answered count, never the points, at the parent's request (#92). A line whose numbers have
no clip gets no 🔊. The number clips were checked by Gemini transcript rather than by ear, at the
parent's request; `number-1` uses Flash TTS because Flash-Lite garbles a lone « un ».

A game's own clips are keyed `game-<id>-title`, `game-<id>-instructions` and
`game-<id>-worked-example`.

A filter value is keyed by its lowercase ID (`p1`, `mathematics`). A topic uses its subject and
ID (`mathematics-counting`). A new filter value gets a 🔊 once its clip is recorded and approved.

## Automatic instructions and feedback

Opening a game's instructions reads just the instructions once. Starting the round or moving to the
next question is silent. A correct answer is silent too, at the parent's request on 29 November 2026:
its words stay on screen and its 🔊 reads them. A wrong answer reads the displayed correction if it
has an approved clip. Matching plays a wrong pairing's feedback after the right-side choice.
The same player handles both automatic audio and 🔊, so clips replace one another. Leaving, turning
the tablet or tapping elsewhere stops playback.

« Lecture audio automatique » in Espace parents starts enabled and is saved on the device.
Turning it off leaves 🔊 available. The written feedback stays visible in either setting.
The starter games' corrections use `game-<id>-retry-<number>`, numbered from 1 in game order.
The player checks the exact text against the approved clip, so a new worksheet correction stays
silent until it has a matching recording.

## Worksheet presentation

A schema 2 game can add an optional `presentation` object to its root, questions or pairs. Each
entry adds a symbol, a clip, or both to the text named by its role. The French text stays visible
and accessible. Existing definitions work without these fields.

| Where       | Roles                                                                                         |
| ----------- | --------------------------------------------------------------------------------------------- |
| Game        | `workedExample`, `completionMessage`                                                          |
| P1 question | `prompt`, `choice-1`, `choice-2`, and so on in JSON order, `correctFeedback`, `retryFeedback` |
| P3 pair     | `left`, `right`, `correctFeedback`, `retryFeedback`                                           |

For example, put this on a question of a game with ID `compter-les-etoiles`.

```json
{
  "presentation": {
    "prompt": { "symbol": "mathematics" },
    "retryFeedback": { "clip": "game-compter-les-etoiles-retry-1" }
  }
}
```

Use a symbol from the app's set (`game`, `mathematics`, `french`, `finish` or `replay`) only
where it helps the child recognise the task or understand its state. For clips, use lowercase
hyphenated keys prefixed with `game-<id>-`, such as `game-<id>-prompt-1`. Keep each clip tied to
the precise displayed text. A 🔊 appears only when the bundled manifest and MP3 match that text.
Recheck any `choice-N` entries if the choice order changes.

Recordings are optional for a worksheet. After parent approval, bundle the MP3 and manifest entry
using [Generate and approve](#generate-and-approve), then rebuild the preview. Approved worksheet
feedback clips take precedence when automatic audio is enabled. Prompts, choices and completion audio
play on tap. On narrow matching boards the 🔊 sits below its tile to leave room for the word.
