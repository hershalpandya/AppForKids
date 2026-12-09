# Offline read-aloud clips

New read-aloud clips default to Gemini 3.8 Flash-Lite TTS (`gemini-3.8-flash-lite-tts`) with the
**Kore** voice, which the family chose by ear on 29 November 2026 ([#70](https://github.com/hershalpandya/AppForKids/issues/70)).
Approved Gemini 3.8 Flash TTS recordings can share the bundle with Flash-Lite recordings.
Pass `--model gemini-3.8-flash-tts` to generate with Flash TTS for comparison.
Good French pronunciation matters, not a Belgian accent. `scripts/read_aloud.py` runs on the
maintainer's Mac and sends only the child-facing text, never names or profiles.

Every command takes `--app` (default `APPFORKIDS_APP`, else `petits-pas`) and works in that app's language and audio
folder. What the script knows about a language (the style line, the voice-instruction guard, the
transcription prompt and how a transcript is compared with its text) is one `SpeechLanguage` in
its language pack in `scripts/language_packs/`: Belgian French for Petits Pas, Flemish Dutch for
Kleine Stapjes, and Indian English for Little Steps. Both of those hold clips for the planet and fraction games; their app buttons have none yet.
`scripts/languages.py` picks it from the app's locale.
A clip's approved settings carry its language's style line, so a clip recorded for one app does
not pass another app's check. The app
itself never calls Gemini: it plays the approved MP3s bundled in the APK, offline. The maintainer
read Gemini's API terms as allowing this, since an adult uses the API on their own computer and
only the finished audio ships.

The script reads `GEMINI_API_KEY` from the terminal environment or uses the macOS
Keychain item named `GEMINI API KEY`. See [Gemini API key setup](customize-your-own-app.md#set-up-a-gemini-api-key)
for both systems and the Windows command options.

## Generate and approve

Set `app` to the registered app ID for the recording, such as `little-steps`. Use the same ID
and review folder through generation, collection and transcription.

1. Put the clips' keys and exact texts in a JSON file, such as `{"play": "Jouer"}`, and choose a
   durable review folder outside the app's asset directory. For bulk recordings that can wait,
   submit once with the Batch API and collect the same job later:

   ```sh
   uv run --with lameenc python scripts/read_aloud.py batch-submit --app "$app" texts.json "$review"
   uv run --with lameenc python scripts/read_aloud.py batch-collect --app "$app" "$review"
   ```

   Batch is the default for anything more than a screenful of texts: each text is its own
   request, so there are no cuts to go wrong, and it costs half the live price. On 4 December 2026
   two jobs of 464 and 435 clips each finished within about ten minutes. The default model is
   Flash-Lite TTS; pass `--model gemini-3.8-flash-tts` for the clips Flash-Lite garbles. The review
   folder keeps the job name and texts in `batch.json`: keep it until the clips are approved. Run
   `batch-collect` again while the job is pending; never submit the same folder twice. Exact
   duplicate texts are sent once and copied to each key.

   A Batch row carries the bare text and nothing else. `generateContent` has no style annotation:
   Flash-Lite TTS read a style line placed before the text aloud in 435 of 464 clips, and it
   rejects a `systemInstruction`. Batch clips are therefore recorded with `"style": ""` in their
   settings, in the same Kore voice. Always transcribe a batch before bundling it.

   [Google's Batch API documentation](https://ai.google.dev/gemini-api/docs/batch-api) gives a
   24-hour target, not a deadline, and a separate quota. Follow the `gemini-calls` skill before
   calling Gemini.

   For an immediate preview, use live generation instead:

   ```sh
   uv run --with lameenc python scripts/read_aloud.py generate --app "$app" texts.json "$review"
   ```

   Live generation combines up to 600 characters per call and cuts the pauses between texts.
   Failed cuts split in halves; a text with a « … » blank or worked example is sent alone. Do not
   raise the cap: a 1,468-character batch failed to cut and cost more requests than 600-character
   batches. `read_aloud.py plan --app "$app" texts.json` estimates requests; live runs use 60% of stored RPM and
   stop at 90% of RPD, including retries. `--rpm` overrides the pace. Resume a stopped live run
   with the same command and folder. Both paths write MP3s and `review.json` for approval.

2. Run `uv run python scripts/read_aloud.py transcribe --app "$app" "$review"`. It sends 8 clips per live
   request, saves `transcripts.json` after each, and resumes from it if stopped. It marks words
   that differ from the exact text with `≠` and exits 1 if any differ. Read each difference before
   regenerating: the transcript can flag homophones such as « ses » and « ces », or digits. For
   actual errors, regenerate alone or with `--model gemini-3.8-flash-tts`; Flash-Lite can garble a
   lone short word such as « un ». It also flags with `⏱` a clip more than 6 s longer than its
   text needs: a transcript can leave out extra speech. In
   [#137](https://github.com/hershalpandya/AppForKids/issues/137), 29 clips spoke a style line put
   before their text (« Parle doucement… à un enfant de six ans ») and 7 held a sentence from
   another clip, all with clean transcripts. The generator guards against both before review:
   `generate` and `batch-submit` refuse a text that holds an instruction to the voice (« parle
   doucement », « lis seulement… », « enfant de six ans »), live `generate` re-cuts or retries a
   clip that is too long and stops after a second long reading, and `batch-collect` keeps no
   too-long clip and names it for resubmission. When the parent has delegated listening (30 November 2026), a
   clean transcript is the approval: put `Claude (transcript check delegated by the parent)` in `by`.
   Otherwise have the parent listen to the entire file and confirm the text, pronunciation and absence of
   noise or music. Get the flavor with `python3 scripts/app_registry.py get "$app" flavor`.
   In its `app/src/<flavor>/assets/audio/` folder, save the approved bytes as `<key>.mp3` and
   add the entry under `clips` in `manifest.json`. Use a lowercase, hyphen-separated key. Set the entry's `text` and `settings` from the tool's output, and add
   `approval` with the same `text` and `settings`, the output's `sha256`, the approving parent's
   name in `by` and the approval `date` in YYYY-MM-DD form.
3. For each clip used by a screen, put its key and exact displayed text in `required` in the same
   manifest. Pass the text's view and that same key to `ReadAloudSpeakers.add`, which puts a 🔊
   beside it only while it shows the approved text. Any text, settings or audio change requires a
   new listen and approval.

Run `python3 scripts/read_aloud.py check --app <app-id>` before committing. Gradle runs it for every app build.
The check detects missing approved clips, mismatched approvals, clips too long for their text and
sources left in the asset directory. The app reads the approved bundle entirely offline.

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
and disabled for the first 15 seconds its text is shown, so the child tries to read first.
A thin ring around the dimmed 🔊 fills clockwise from the top while it waits; when it is full,
the ring goes and the 🔊 can be tapped. The ring has no numbers, and nothing plays when it fills
(#191). New feedback gets its own wait. These games read nothing by themselves, whatever the
parent’s automatic audio setting.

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

This section applies to P1 and P2 games; P3 and later games stay silent until the child taps
a 🔊 (#191).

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

Use a symbol from the app's set (`game`, `mathematics`, `language`, `finish` or `replay`) only
where it helps the child recognise the task or understand its state. For clips, use lowercase
hyphenated keys prefixed with `game-<id>-`, such as `game-<id>-prompt-1`. Keep each clip tied to
the precise displayed text. A 🔊 appears only when the bundled manifest and MP3 match that text.
Recheck any `choice-N` entries if the choice order changes.

Recordings are optional for a worksheet. After parent approval, bundle the MP3 and manifest entry
using [Generate and approve](#generate-and-approve), then rebuild the preview. Approved worksheet
feedback clips take precedence when automatic audio is enabled. Prompts, choices and completion audio
play on tap. On narrow matching boards the 🔊 sits below its tile to leave room for the word.

Game approval happens after the reviewed clips are in the preview APK. The [frozen preview
workflow](parent-handoff.md#validate-and-approve-the-exact-revision) binds the game to those exact
recordings. A replacement recording requires a fresh game preview and approval. Release packaging
uses the recordings saved with the selected approval.
