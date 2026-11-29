# Offline read-aloud clips

Use the Belgian French ReadSpeaker Roxane voice. ReadSpeaker adds music to its public demo for
evaluation. The production speech audio is voice-only. The
[speechCloud production API](https://www.readspeaker.com/solutions/speech-production/readspeaker-speechcloud-api/)
allows generated files to be stored for reuse and distribution. ReadSpeaker specifies a separate
production pricing arrangement for audio files in its
[product compatibility notes](https://www.readspeaker.com/languages-voices/). Use a production
entitlement that covers Roxane, offline APK distribution and storage in this repository. The
[public demo](https://www.readspeaker.com/fr/demo/) is for evaluation. See ReadSpeaker’s
[description of demo music](https://www.readspeaker.com/fr/solutions/speech-production/readspeaker-speechmaker/).

## Generate and approve

1. Set `READSPEAKER_API_KEY` in your local environment using the production account. Use an output
   path outside the app's asset directory. The tool requests a 48 kbps MP3, approximately 6 KB per
   second, and prints the exact text, settings and file hash for review.

   ```sh
   python3 scripts/read_aloud.py generate 'Écoute le petit hibou.' /tmp/hibou-review.mp3
   ```

2. Have the parent listen to the entire file and confirm the text, pronunciation and absence of
   background music. Put the approved bytes in `app/src/main/assets/audio/<key>.mp3` and add the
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
