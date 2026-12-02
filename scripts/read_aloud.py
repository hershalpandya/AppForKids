#!/usr/bin/env python3
"""Generate Gemini TTS clips for review, or check the clips going into the APK."""

import argparse
import base64
import contextlib
import datetime
import hashlib
import io
import itertools
import json
import os
import re
import subprocess
import sys
import time
import wave
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from release import ReleaseError, fields, nonempty, read_json

REPO = Path(__file__).resolve().parents[1]
AUDIO = REPO / "app/src/main/assets/audio"
GEMINI = "https://generativelanguage.googleapis.com/v1beta/interactions"
# The macOS Keychain item holding the API key; the key itself never enters the repo.
KEYCHAIN_ITEM = os.environ.get("GEMINI_KEYCHAIN_ITEM", "GEMINI API KEY")
# The family chose Kore by ear; good French pronunciation matters, not the accent.
STYLE = "Parle doucement et distinctement, en bon français, à un enfant de six ans."
DEFAULT_MODEL = "gemini-3.8-flash-lite-tts"
FLASH_MODEL = "gemini-3.8-flash-tts"
SETTINGS = {
    "model": DEFAULT_MODEL,
    "voice": "Kore",
    "style": STYLE,
    "audioformat": "mp3",
    "audiobitrate": "48",
}
# Texts read in one call, cut apart at the long pauses between them. Billing is per token, so
# batching saves calls (and rate limit), not money; a short batch keeps the cuts reliable.
BATCH_CHARACTERS = 600
PAUSE = " <long pause> "
SILENCE = 400  # 16-bit amplitude below which a sample counts as silent
MIN_GAP_SECONDS = 0.35
EDGE_SECONDS = 0.15
RETRIES = 5
# Limits read from Google AI Studio's rate-limit page (<https://aistudio.google.com/rate-limit>)
# on this date, for the family's paid Tier 1 project: (requests a minute, tokens a minute,
# requests a day). Update the table and the date together when the page is read again. Past
# LIMITS_MAX_AGE_DAYS the table is stale: the script then asks for --rpm, or a fresh reading.
LIMITS_READ_ON = datetime.date(2026, 12, 1)
LIMITS_MAX_AGE_DAYS = 7
GEMINI_LIMITS = {
    "gemini-3.8-flash": (1_000, 2_000_000, 10_000),
    "gemini-3.8-flash-lite-tts": (10, 10_000, 100),
    "gemini-3.8-flash-tts": (10, 10_000, 100),
}
# Run at this share of the per-minute limit, so retries and other callers have room. A batch of
# clips is about 1,400 tokens, so 6 requests a minute stays under the 10,000-token TTS limit.
PACING_SHARE = 0.6
# Seconds between requests, set from the model's stored limit or --rpm (see the gemini-calls skill).
request_interval_seconds = 0.0
next_request_start = 0.0
# One run starts the next request no sooner than the last run's slot: set per model by main().
pace_file: Path | None = None


def default_rpm(model: str, today: datetime.date | None = None) -> int:
    """The requests a minute to run `model` at, from the stored limits."""
    today = today or datetime.date.today()
    if model not in GEMINI_LIMITS:
        raise ReleaseError(
            f"No stored rate limit for {model}. Read its row on "
            "https://aistudio.google.com/rate-limit and add it to GEMINI_LIMITS, or pass --rpm."
        )
    age = (today - LIMITS_READ_ON).days
    if age > LIMITS_MAX_AGE_DAYS:
        raise ReleaseError(
            f"The stored rate limits are {age} days old (read on {LIMITS_READ_ON}). Read "
            "https://aistudio.google.com/rate-limit again and update GEMINI_LIMITS and "
            "LIMITS_READ_ON, or pass --rpm."
        )
    return max(1, int(GEMINI_LIMITS[model][0] * PACING_SHARE))


def set_rpm(rpm: float) -> None:
    """Pace requests at rpm a minute, retries counted."""
    global request_interval_seconds
    if rpm <= 0:
        raise ReleaseError("--rpm must be a positive number of requests per minute")
    request_interval_seconds = 60 / rpm


def set_pace_file(model: str) -> None:
    """Share the pace of `model` between runs, so many short runs cannot burst past the limit."""
    global pace_file
    pace_file = Path.home() / ".cache" / "appforkids" / f"gemini-pace-{model}"


def audio_digest(audio: bytes, location: Path) -> str:
    # Skip an optional ID3v2 tag, then require a complete MPEG Layer III frame.
    offset = 0
    if audio.startswith(b"ID3") and len(audio) >= 10 and all(b < 128 for b in audio[6:10]):
        offset = 10 + sum(byte << (7 * (3 - index)) for index, byte in enumerate(audio[6:10]))
        if audio[5] & 0x10:
            offset += 10
    header = int.from_bytes(audio[offset : offset + 4], "big")
    version = (header >> 19) & 3
    bitrate_index = (header >> 12) & 15
    sample_rate_index = (header >> 10) & 3
    if (
        header >> 21 != 0x7FF
        or version == 1
        or (header >> 17) & 3 != 1
        or bitrate_index in (0, 15)
        or sample_rate_index == 3
    ):
        raise ReleaseError(f"{location}: expected an MP3 with an audio frame")
    bitrates = (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
    if version != 3:
        bitrates = (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
    sample_rate = (44100, 48000, 32000)[sample_rate_index] // {0: 4, 2: 2, 3: 1}[version]
    frame_size = (144000 if version == 3 else 72000) * bitrates[bitrate_index - 1] // sample_rate
    frame_size += (header >> 9) & 1
    if offset + frame_size > len(audio):
        raise ReleaseError(f"{location}: truncated MP3 audio")
    return hashlib.sha256(audio).hexdigest()


def check(audio_dir: Path) -> None:
    manifest = read_json(audio_dir / "manifest.json")
    fields(manifest, {"required", "clips"}, set(), "audio manifest")
    required, clips = manifest["required"], manifest["clips"]
    if not isinstance(required, dict) or not isinstance(clips, dict):
        raise ReleaseError("audio manifest: required and clips must be objects")

    expected = {"manifest.json"}
    for key, clip in clips.items():
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise ReleaseError(f"{key!r}: invalid clip key")
        filename = f"{key}.mp3"
        expected.add(filename)
        fields(clip, {"text", "settings", "approval"}, set(), key)
        nonempty(clip["text"], key)
        if clip["settings"] not in (SETTINGS, {**SETTINGS, "model": FLASH_MODEL}):
            raise ReleaseError(f"{key}: unsupported voice settings")
        approval = clip["approval"]
        fields(approval, {"text", "settings", "by", "date", "sha256"}, set(), key)
        nonempty(approval["by"], key)
        nonempty(approval["date"], key)
        try:
            date = datetime.date.fromisoformat(approval["date"])
        except ValueError as error:
            raise ReleaseError(f"{key}: expected an approval date in YYYY-MM-DD form") from error
        if date.isoformat() != approval["date"]:
            raise ReleaseError(f"{key}: expected an approval date in YYYY-MM-DD form")
        path = audio_dir / filename
        if (
            approval["text"] != clip["text"]
            or approval["settings"] != clip["settings"]
            or approval["sha256"] != audio_digest(path.read_bytes(), path)
        ):
            raise ReleaseError(f"{key}: approval does not match the text, settings and audio")

    for key, text in required.items():
        nonempty(text, key)
        if key not in clips or clips[key]["text"] != text:
            raise ReleaseError(f"{key}: required text has no approved clip")

    unexpected = {path.name for path in audio_dir.iterdir()} - expected
    if unexpected:
        raise ReleaseError(f"Unapproved files in {audio_dir}: {', '.join(sorted(unexpected))}")


def api_key() -> str:
    try:
        found = subprocess.run(
            ["security", "find-generic-password", "-s", KEYCHAIN_ITEM, "-w"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise ReleaseError(
            f"No Keychain item {KEYCHAIN_ITEM!r}; set GEMINI_KEYCHAIN_ITEM to its name"
        ) from error
    return found.stdout.strip()


def pace_request() -> None:
    """Wait for this model's next slot, shared with other runs through `pace_file`."""
    global next_request_start
    delay = next_request_start - time.monotonic()
    if pace_file is not None and pace_file.exists():
        with contextlib.suppress(ValueError):
            delay = max(delay, float(pace_file.read_text()) - time.time())
    if delay > 0:
        time.sleep(delay)
    next_request_start = time.monotonic() + request_interval_seconds
    if pace_file is not None:
        pace_file.parent.mkdir(parents=True, exist_ok=True)
        pace_file.write_text(str(time.time() + request_interval_seconds))


# A longer wait is a spent daily limit: stop rather than sleep until the reset.
MAX_RETRY_WAIT_SECONDS = 600


def wait_to_retry(delay: float) -> None:
    if delay > MAX_RETRY_WAIT_SECONDS:
        raise ReleaseError(
            f"Gemini asks for a {delay / 3600:.1f} h wait: the daily request limit is spent."
            " Resume after the reset or use another model (see the gemini-calls skill)."
        )
    print(f"Gemini rate limit: waiting {delay:.0f} seconds", file=sys.stderr, flush=True)
    time.sleep(delay)


def retry_delay(error: HTTPError) -> float:
    delay = 65.0
    retry_after = error.headers.get("Retry-After", "")
    if retry_after.isascii() and retry_after.isdecimal():
        delay = max(delay, int(retry_after) + 2)
    try:
        response = json.load(error)
        details = response["error"]["details"]
    except (OSError, ValueError, KeyError, TypeError) as _error:
        return delay
    if isinstance(details, list):
        for detail in details:
            if isinstance(detail, dict):
                hint = re.fullmatch(r"([0-9]+(?:\.[0-9]+)?)s", str(detail.get("retryDelay", "")))
                if hint:
                    delay = max(delay, float(hint[1]) + 2)
    return delay


def synthesize(text: str, key: str, model: str = DEFAULT_MODEL) -> bytes:
    """Return Gemini's WAV for the text."""
    body = {
        "model": model,
        "input": [
            {
                "type": "user_input",
                "content": [
                    {
                        "type": "text",
                        "text": text,
                        "annotations": [{"type": "speech_metadata", "style": SETTINGS["style"]}],
                    }
                ],
            }
        ],
        "response_format": {"type": "audio"},
        "generation_config": {"speech_config": [{"voice": SETTINGS["voice"]}]},
    }
    request = Request(
        GEMINI,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        for attempt in range(RETRIES):
            pace_request()
            try:
                with urlopen(request, timeout=300) as response:
                    result = json.load(response)
                break
            except HTTPError as error:
                # The free tier allows a few calls a minute; wait for the next minute.
                if error.code != 429 or attempt == RETRIES - 1:
                    raise
                with error:
                    delay = retry_delay(error)
                wait_to_retry(delay)
        audio = next(
            part["data"]
            for step in result["steps"]
            for part in step.get("content", [])
            if "data" in part
        )
        return base64.b64decode(audio)
    except HTTPError as error:
        raise ReleaseError(f"Gemini returned HTTP {error.code}") from error
    except URLError as error:
        raise ReleaseError("Could not reach Gemini") from error
    except (StopIteration, KeyError, TypeError, ValueError) as error:
        raise ReleaseError("Gemini did not return audio; try again later") from error


def has_inner_pause(text: str) -> bool:
    """A « … » blank or a worked example's colon makes a pause the batch cut can mistake for a gap."""
    return "…" in text or "..." in text or text.startswith("Exemple")


def batches(texts: list[str]) -> list[list[str]]:
    """Group texts up to BATCH_CHARACTERS; a text with an inner pause is always alone."""
    groups: list[list[str]] = []
    for text in texts:
        if (
            groups
            and not has_inner_pause(text)
            and not has_inner_pause(groups[-1][0])
            and sum(map(len, groups[-1])) + len(text) <= BATCH_CHARACTERS
        ):
            groups[-1].append(text)
        else:
            groups.append([text])
    return groups


def synthesize_group(group: list[str], key: str, model: str) -> list[bytes]:
    """One call for the group; if it can't be cut cleanly, split it in halves, never per text."""
    if len(group) == 1:
        return [synthesize(group[0], key, model)]
    heard = synthesize(PAUSE.join(group), key, model)
    try:
        pieces = split_speech(heard, group)
        print(f"One call for {len(group)} texts", file=sys.stderr, flush=True)
        return pieces
    except ReleaseError as error:
        print(f"{error}: splitting {len(group)} texts in halves", file=sys.stderr, flush=True)
        middle = len(group) // 2
        return synthesize_group(group[:middle], key, model) + synthesize_group(
            group[middle:], key, model
        )


def split_speech(audio: bytes, texts: list[str]) -> list[bytes]:
    """Cut one WAV reading of the texts into one WAV per text, at the longest silences.

    Fails if a cut falls in a short pause or a piece's length doesn't fit its text, so a bad cut
    is caught here instead of by ear.
    """
    with wave.open(io.BytesIO(audio)) as source:
        params = source.getparams()
        frames = source.readframes(source.getnframes())
    if params.sampwidth != 2 or params.nchannels != 1:
        raise ReleaseError("Expected 16-bit mono WAV audio")
    samples = memoryview(frames).cast("h")
    rate = params.framerate
    loud = [index for index, value in enumerate(samples) if abs(value) >= SILENCE]
    if not loud:
        raise ReleaseError("Gemini returned silence")
    gaps = [
        (after - before, before, after)
        for before, after in itertools.pairwise(loud)
        if after - before >= MIN_GAP_SECONDS * rate
    ]
    cuts = sorted(gaps, reverse=True)[: len(texts) - 1]
    if len(cuts) != len(texts) - 1:
        raise ReleaseError("Could not find a pause between every text")
    bounds = (
        [loud[0]]
        + [i for _, before, after in sorted(cuts, key=lambda gap: gap[1]) for i in (before, after)]
        + [loud[-1]]
    )
    edge = int(EDGE_SECONDS * rate)
    pieces = []
    for start, end in zip(bounds[::2], bounds[1::2], strict=True):
        start, end = max(0, start - edge), min(len(samples), end + edge)
        output = io.BytesIO()
        with wave.open(output, "wb") as piece:
            piece.setnchannels(1)
            piece.setsampwidth(2)
            piece.setframerate(rate)
            piece.writeframes(samples[start:end].tobytes())
        pieces.append((end - start, output.getvalue()))
    per_character = sorted(
        length / len(text) for (length, _), text in zip(pieces, texts, strict=True)
    )
    median = per_character[len(per_character) // 2]
    if any(not median / 3 <= value <= median * 3 for value in per_character):
        raise ReleaseError("A cut piece does not match the length of its text")
    return [piece for _, piece in pieces]


def mp3_encoder() -> Any:
    """The encoder class: a fresh encoder per clip, since one keeps state until flushed."""
    try:
        import lameenc  # type: ignore[import-not-found]  # Only generation needs the encoder.
    except ImportError as error:
        raise ReleaseError("Run generation with `uv run --with lameenc`") from error
    return lameenc.Encoder


def encode_mp3(encoder: Any, audio: bytes) -> bytes:
    try:
        with wave.open(io.BytesIO(audio)) as source:
            channels, width, rate = (
                source.getnchannels(),
                source.getsampwidth(),
                source.getframerate(),
            )
            frames = source.readframes(source.getnframes())
    except (EOFError, wave.Error) as error:
        raise ReleaseError("Gemini did not return WAV audio") from error
    if width != 2:
        raise ReleaseError("Expected 16-bit WAV audio from Gemini")
    encoder.set_bit_rate(int(SETTINGS["audiobitrate"]))
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(frames) + encoder.flush())


def generate(texts: dict[str, str], output: Path, model: str = DEFAULT_MODEL) -> None:
    """Write <key>.mp3 for each text into a new review folder and print what to approve."""
    for key, text in texts.items():
        nonempty(text, key)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise ReleaseError(f"{key!r}: invalid clip key")
    if output.resolve().is_relative_to(AUDIO):
        raise ReleaseError("Write the review clips outside the app's audio assets")
    if output.exists():
        raise ReleaseError(f"{output}: choose a new review folder")
    if model not in (DEFAULT_MODEL, FLASH_MODEL):
        raise ReleaseError(f"Unsupported speech model: {model}")
    settings = {**SETTINGS, "model": model}
    encoder_factory = mp3_encoder()
    key = api_key()
    keys = list(texts)
    output.mkdir(parents=True)
    review: dict[str, Any] = {}
    done = 0
    try:
        for group in batches([texts[k] for k in keys]):
            group_keys = keys[done : done + len(group)]
            pieces = synthesize_group(group, key, model)
            for clip_key, piece in zip(group_keys, pieces, strict=True):
                mp3 = encode_mp3(encoder_factory(), piece)
                path = output / f"{clip_key}.mp3"
                path.write_bytes(mp3)
                review[clip_key] = {
                    "text": texts[clip_key],
                    "settings": settings,
                    "sha256": audio_digest(mp3, path),
                }
            done += len(group)
    finally:
        # Kept beside the clips even when a later call fails: a spent daily limit loses no clip.
        (output / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(review, ensure_ascii=False, indent=2))


TRANSCRIBE_MODEL = "gemini-3.8-flash"
TRANSCRIBE_PROMPT = (
    "Transcris mot pour mot ce que dit la voix, en français. Écris les nombres en chiffres."
    " Réponds seulement avec la transcription. Si tu entends du bruit, de la musique ou une voix"
    " coupée, ajoute à la fin [PROBLÈME: …]."
)


def comparable(text: str) -> str:
    """Lowercase words only, so « Sur » and « sur. » compare equal."""
    return " ".join(re.findall(r"[\w]+", text.lower()))


def transcribe(review: Path, model: str = TRANSCRIBE_MODEL) -> list[str]:
    """Transcribe each reviewed clip with Gemini and return the keys whose words differ.

    A transcript is a check for the parent who delegated listening, not a substitute for their
    ear when they review: read every flagged clip's transcript and regenerate the bad ones.
    """
    expected = read_json(review / "review.json")
    key = api_key()
    heard: dict[str, str] = {}
    flagged = []
    for clip_key, entry in expected.items():
        audio = (review / f"{clip_key}.mp3").read_bytes()
        body = {
            "contents": [
                {
                    "parts": [
                        {
                            "inline_data": {
                                "mime_type": "audio/mpeg",
                                "data": base64.b64encode(audio).decode(),
                            }
                        },
                        {"text": TRANSCRIBE_PROMPT},
                    ]
                }
            ]
        }
        request = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        for attempt in range(RETRIES):
            pace_request()
            try:
                with urlopen(request, timeout=120) as response:
                    result = json.load(response)
                break
            except HTTPError as error:
                if error.code not in (429, 500, 503) or attempt == RETRIES - 1:
                    raise ReleaseError(
                        f"{clip_key}: transcription failed ({error.code})"
                    ) from error
                wait_to_retry(retry_delay(error))
        parts = result["candidates"][0]["content"]["parts"]
        heard[clip_key] = "".join(part.get("text", "") for part in parts).strip()
        same = comparable(heard[clip_key]) == comparable(entry["text"])
        if not same or "PROBLÈME" in heard[clip_key]:
            flagged.append(clip_key)
        mark = "  " if same else "≠ "
        print(f"{mark}{clip_key}: {entry['text']!r} → {heard[clip_key]!r}", flush=True)
    (review / "transcripts.json").write_text(json.dumps(heard, ensure_ascii=False, indent=2) + "\n")
    return flagged


RPM_HELP = (
    "requests per minute; default: 60%% of the stored limit for the model "
    "(GEMINI_LIMITS, read on LIMITS_READ_ON)"
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("check")
    validation.add_argument("--audio-dir", type=Path, default=AUDIO)
    generation = commands.add_parser(
        "generate", help="read a JSON object of clip key to exact text; write a review folder"
    )
    generation.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    generation.add_argument("output", type=Path, help="new folder outside the app's assets")
    generation.add_argument("--model", choices=(DEFAULT_MODEL, FLASH_MODEL), default=DEFAULT_MODEL)
    generation.add_argument("--rpm", type=float, help=RPM_HELP)
    transcription = commands.add_parser(
        "transcribe", help="transcribe a review folder's clips and flag the ones that differ"
    )
    transcription.add_argument("review", type=Path, help="a folder written by generate")
    transcription.add_argument("--model", default=TRANSCRIBE_MODEL, help="a Gemini audio model")
    transcription.add_argument("--rpm", type=float, help=RPM_HELP)
    args = parser.parse_args()
    try:
        if args.command == "check":
            check(args.audio_dir)
        elif args.command == "transcribe":
            set_rpm(args.rpm if args.rpm is not None else default_rpm(args.model))
            set_pace_file(args.model)
            flagged = transcribe(args.review, args.model)
            if flagged:
                print(f"Regenerate or review: {', '.join(flagged)}", file=sys.stderr)
                return 1
        else:
            texts = read_json(args.texts)
            if not isinstance(texts, dict) or not all(
                isinstance(text, str) for text in texts.values()
            ):
                raise ReleaseError(f"{args.texts}: expected an object of clip key to text")
            set_rpm(args.rpm if args.rpm is not None else default_rpm(args.model))
            set_pace_file(args.model)
            generate(texts, args.output, args.model)
    except (OSError, ReleaseError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
