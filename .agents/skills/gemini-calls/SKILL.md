---
name: gemini-calls
description: Pace and price Gemini API calls. Use before running read_aloud.py generate, batch-submit, batch-collect or transcribe, game_art.py, or any script or curl of your own that calls Gemini.
---

Gemini limits are per project and can include requests per minute, tokens per minute and requests per day. Batch has separate limits, including enqueued tokens; check the current project limits rather than assuming live quotas apply. Every call that is not needed is quota and money spent: make fewer calls, each carrying a bigger task.

## 1. Find the model's limits

No API lists a project's limits (checked 30 November 2026). The family's project is on the paid Tier 1.

1. Read `GEMINI_LIMITS` and `LIMITS_READ_ON` in `scripts/gemini_limits.py`. A model listed there, read within the last 7 days, needs no question: `read_aloud.py` and `game_art.py` run at 60% of its RPM by default and stop at 90% of its RPD, counted per model since the midnight-Pacific reset. After a run that other callers also spent from, set today's count from the dashboard with `gemini_limits.seed_usage`. Otherwise open <https://aistudio.google.com/rate-limit> in the built-in browser and read the model's requests per minute (RPM) and per day (RPD). If the page asks for a sign-in, ask the parent to sign in there, or to read you the numbers; then update the table and its date.
2. A 429's message states the limit it hit, such as « limit: 100 requests per day on Tier 1 … retry in 15h57m ». Read the message before retrying: a wait of hours is the daily limit, spent until the reset.
3. Probe with the script’s own endpoint. Live `read_aloud.py` calls `v1beta/interactions`; Batch uses `generateContent` and separate batch quotas, so a probe on another endpoint proves nothing. Check batch enqueued-token limits and any applicable daily limits in [AI Studio](https://aistudio.google.com/rate-limit); do not infer an unlimited daily budget from separate quotas.

Read on 1 December 2026: Gemini 3.8 Flash TTS and Flash-Lite TTS allow 10 requests a minute, 10,000 tokens a minute and 100 requests a day each on Tier 1, and Gemini 3.8 Flash allows 1,000, 2 million and 10,000. A day's speech is therefore a few hundred texts at most, and only when batched.

The step is done when you have the RPM and RPD of every model the job will call, and where each number came from.

## 2. Choose the model by price

Read the paid prices on <https://ai.google.dev/gemini-api/docs/pricing> for each model that can do the job. Estimate the job's cost: calls × tokens per call × price, plus audio output for TTS and per-image prices for pictures. Pick the cheapest model whose output passes the job's check, and move up a model only for the items that fail:

- Speech: Flash-Lite TTS first, then Flash TTS when its daily budget is used (`read_aloud.py generate` does this by default), or for a clip whose transcript fails, such as a lone short word. Prices on 2 December 2026: about $1.00 and $1.50 per 1,000 clips, doubling on 1 January 2027. The preview speech models (3.1 Flash TTS, 2.5 Flash and Pro TTS) are dearer or unproven for French and Kore: test one clip before using them.
- Transcription and text checks: the cheapest Flash model that understands audio.
- Pictures: the image model at the smallest size the screen needs.

Before a run of more than about a hundred calls, tell the parent the model and the estimated cost.

## 3. Choose batch or live, then pace

For more than a screenful of speech, use `read_aloud.py batch-submit` and `batch-collect` ([read-aloud](../../../docs/read-aloud.md#generate-and-approve)): one request per text in one queued job, half the live price, its own quota, no cuts. Submit once and collect the same folder later; never resubmit a pending job. Send the bare text only: a style line before it is read aloud, and TTS rejects a `systemInstruction`. Transcribe every batch before bundling; transcription is live, 8 clips per request.

For an immediate preview, use live generation:

- Run at 60% of the model's RPM, rounded down: a limit of 10 runs at 6. `read_aloud.py` does this by default from its stored limits; `--rpm` overrides it. A script or `curl` of your own paces the same way, retries counted. TTS also has a 10,000-token-a-minute limit: a batch is about 1,400 tokens, so 6 requests a minute fits.
- Keep the day's calls well under the RPD: `read_aloud.py plan` counts a speech run before it starts, and the scripts refuse a run that needs more requests than the budget has left.
- Combine many texts in one live TTS call, several clips in one transcription prompt, and several questions in one review. Split a failed batch in halves rather than one call per item. `read_aloud.py` does, and sends a text with a « … » blank or a worked example alone, because its inner pause breaks the cut. Keep batches at 600 characters: a 30-text batch of 1,468 characters failed to cut and its halves cost about 13 requests, against 3 at 600.
- On a 429 asking for a wait of hours, stop the job. Switch to another model with requests left, or resume after the reset; never sleep through the wait.

## 4. Record

Put the model, applicable live or batch limits with their source, the price per million tokens and the run’s estimated cost in the issue or pull request.
