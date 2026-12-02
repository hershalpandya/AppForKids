---
name: gemini-calls
description: Pace and price Gemini API calls. Use before running read_aloud.py generate or transcribe, game_art.py, or any script or curl of your own that calls Gemini.
---

Gemini's limits here are requests per minute and per day, set per project, never tokens per minute. Every call that is not needed is quota and money spent: make fewer calls, each carrying a bigger task.

## 1. Find the model's limits

No API lists a project's limits (checked 30 November 2026). The family's project is on the paid Tier 1.

1. Read `GEMINI_LIMITS` and `LIMITS_READ_ON` in `scripts/read_aloud.py`. A model listed there, read within the last 7 days, needs no question: `read_aloud.py` runs at 60% of its RPM by default. Otherwise open <https://aistudio.google.com/rate-limit> in the built-in browser and read the model's requests per minute (RPM) and per day (RPD). If the page asks for a sign-in, ask the parent to sign in there, or to read you the numbers; then update the table and its date.
2. A 429's message states the limit it hit, such as « limit: 100 requests per day on Tier 1 … retry in 15h57m ». Read the message before retrying: a wait of hours is the daily limit, spent until the reset.
3. Probe with the script's own endpoint. `read_aloud.py` calls `v1beta/interactions`, whose quota differs from `generateContent`'s, so a probe on another endpoint proves nothing.

Read on 1 December 2026: Gemini 3.8 Flash TTS and Flash-Lite TTS allow 10 requests a minute, 10,000 tokens a minute and 100 requests a day each on Tier 1, and Gemini 3.8 Flash allows 1,000, 2 million and 10,000. A day's speech is therefore a few hundred texts at most, and only when batched.

The step is done when you have the RPM and RPD of every model the job will call, and where each number came from.

## 2. Choose the model by price

Read the paid prices on <https://ai.google.dev/gemini-api/docs/pricing> for each model that can do the job. Estimate the job's cost: calls × tokens per call × price, plus audio output for TTS and per-image prices for pictures. Pick the cheapest model whose output passes the job's check, and move up a model only for the items that fail:

- Speech: Flash-Lite TTS first; Flash TTS for the clips whose transcript fails, such as a lone short word.
- Transcription and text checks: the cheapest Flash model that understands audio.
- Pictures: the image model at the smallest size the screen needs.

Before a run of more than about a hundred calls, tell the parent the model and the estimated cost.

## 3. Pace and batch

- Run at 60% of the model's RPM, rounded down: a limit of 10 runs at 6. `read_aloud.py` does this by default from its stored limits; `--rpm` overrides it. A script or `curl` of your own paces the same way, retries counted. TTS also has a 10,000-token-a-minute limit: a batch is about 1,400 tokens, so 6 requests a minute fits.
- Keep the day's calls well under the RPD: count them before the run, fallback calls and retries included. A batch that falls back to one call per text can spend a whole day's TTS requests.
- Batch: many texts in one TTS call, several clips in one transcription prompt, several questions in one review. Split a failed batch in halves rather than one call per item: `read_aloud.py` does, and sends a text with a « … » blank or a worked example alone, because its inner pause breaks the cut. One bad batch fell back to one call per text on 2 December 2026 and spent a day's 100 requests; estimate the calls with `read_aloud.batches()` before a run. A pause inside a text, such as after « Exemple : », can shift a TTS batch's cuts, so generate those texts alone.
- On a 429 asking for a wait of hours, stop the job. Switch to another model with requests left, or resume after the reset; never sleep through the wait.

## 4. Record

Put the model, its RPM and RPD with their source, the price per million tokens and the run's estimated cost in the issue or pull request.
