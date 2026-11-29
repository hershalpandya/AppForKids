# Offline read-aloud clips

Read-aloud clips use the open-source [Qwen3-TTS](https://github.com/QwenLM/Qwen3-TTS) VoiceDesign
model with the Belgian French voice description the family approved by ear. The model is released
under Apache 2.0, so the generated clips can be stored in this repository and bundled in the APK.
`scripts/read_aloud.py` calls [Qwen's official demo](https://huggingface.co/spaces/Qwen/Qwen3-TTS),
which runs the same model, because the maintainer's Intel Mac has neither the disk space nor the GPU
to run it locally. Only the child-facing French text is sent, never names or profiles.

## Generate and approve

1. Use an output path outside the app's asset directory. The tool encodes Qwen's audio as a 48 kbps
   mono MP3, approximately 6 KB per second, and prints the exact text, settings and file hash for
   review. The free demo can queue or refuse requests when busy; try again later.

   ```sh
   uv run --with lameenc python scripts/read_aloud.py generate 'Écoute le petit hibou.' "$TMPDIR/hibou-review.mp3"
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
reads the screen's instruction, then names each control in turn while a ring is drawn over it.
Tapping it again starts over; any other tap, leaving the screen or turning the tablet stops it.
Nothing plays by itself.

A step whose text has no approved clip is skipped, and a screen with no approved step shows no
« Écouter ». Child names, game prompts, answers and feedback are not read yet.

| Screen       | Keys, in reading order                                                                            |
| ------------ | ------------------------------------------------------------------------------------------------- |
| Chooser      | `who-plays`, `ask-parent-to-add-child` (no child yet), `add-child`, `parents-area`                |
| Catalogue    | `games`, `no-games` (empty filter), `change-child`, `filters`, each game's title, `clear-filters` |
| Instructions | the game's title and instructions, `play`, `back-to-catalogue`                                    |
| Round (P1)   | `next` or `finish` once answered, `back-to-catalogue`                                             |
| Round (P3)   | `pick-left-word` while no word is chosen, `finish` when done, `back-to-catalogue`                 |
| End of game  | `game-over`, `replay`, `back-to-catalogue`                                                        |

A game's own clips are keyed `game-<id>-title` and `game-<id>-instructions`.
