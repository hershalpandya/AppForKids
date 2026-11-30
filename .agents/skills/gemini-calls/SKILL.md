---
name: gemini-calls
description: Pace and price Gemini API calls. Use before running read_aloud.py generate or transcribe, game_art.py, or any script or curl of your own that calls Gemini.
---

Gemini's limits here are requests per minute and per day, set per project, never tokens per minute. Every call that is not needed is quota and money spent: make fewer calls, each carrying a bigger task.

## 1. Find the model's limits

No API publishes a project's limits (checked 30 November 2026). The family's project is on the paid Tier 1.

1. Open <https://aistudio.google.com/rate-limit> in the built-in browser, where the parent may already be signed in, and read the model's requests per minute (RPM) and per day (RPD). If the page asks for a sign-in, ask the parent to sign in there, or to read you the two numbers.
2. A 429 names the exhausted quota in its error details. A wait of hours means the daily quota is spent.

The step is done when you have the RPM and RPD of every model the job will call, and where each number came from.

## 2. Choose the model by price

Read the paid prices on <https://ai.google.dev/gemini-api/docs/pricing> for each model that can do the job. Estimate the job's cost: calls × tokens per call × price, plus audio output for TTS and per-image prices for pictures. Pick the cheapest model whose output passes the job's check, and move up a model only for the items that fail:

- Speech: Flash-Lite TTS first; Flash TTS for the clips whose transcript fails, such as a lone short word.
- Transcription and text checks: the cheapest Flash model that understands audio.
- Pictures: the image model at the smallest size the screen needs.

Before a run of more than about a hundred calls, tell the parent the model and the estimated cost.

## 3. Pace and batch

- Pass `--rpm` at 60% of the model's RPM, rounded down: a limit of 10 runs at 6. A script or `curl` of your own paces the same way, retries counted.
- Keep the day's calls well under the RPD: count them before the run.
- Batch: many texts in one TTS call, several clips in one transcription prompt, several questions in one review. Split a failed batch in halves rather than one call per item. A pause inside a text, such as after « Exemple : », can shift a TTS batch's cuts, so generate those texts alone.
- On a 429 asking for a wait of hours, stop the job and switch model or resume the next day.

## 4. Record

Put the model, its RPM and RPD with their source, the price per million tokens and the run's estimated cost in the issue or pull request.
