#!/usr/bin/env python3
"""Generate Gemini TTS clips for review, or check the clips going into the APK."""

import argparse
import base64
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
import uuid
import wave
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import gemini_batch
from app_registry import PETITS_PAS, registry
from gemini_limits import (
    LimitError,
    default_rpm,
    mark_spent,
    record_request,
    remaining_today,
    wait_for_slot,
)
from release import ReleaseError, fields, nonempty, read_json

REPO = Path(__file__).resolve().parents[1]


def audio_dir(app_id: str = PETITS_PAS) -> Path:
    """An app's approved clips: app/src/<flavor>/assets/audio."""
    return registry().app(app_id).assets / "audio"


def in_app_audio(path: Path) -> bool:
    """Whether path is inside any app's approved clips, which only review may change."""
    return any(path.resolve().is_relative_to(audio_dir(app.id)) for app in registry().apps)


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
# Batch rows carry no style: generateContent has no style annotation (see speech_request).
BATCH_SETTINGS = {**SETTINGS, "style": ""}
VOICE_SETTINGS = [
    {**base, "model": model}
    for base in (SETTINGS, BATCH_SETTINGS)
    for model in (DEFAULT_MODEL, FLASH_MODEL)
]
# Texts read in one call, cut apart at the long pauses between them. Billing is per token, so
# batching saves calls (and rate limit), not money; a short batch keeps the cuts reliable.
BATCH_CHARACTERS = 600
PAUSE = " <long pause> "
SILENCE = 400  # 16-bit amplitude below which a sample counts as silent
MIN_GAP_SECONDS = 0.35
EDGE_SECONDS = 0.15
RETRIES = 5
# The Gemini limits, the daily request budget and the shared pace live in gemini_limits.py.
# A run paces each model at its --rpm, or at 60% of the model's stored requests a minute.
TTS_CHAIN = (
    DEFAULT_MODEL,
    FLASH_MODEL,
)  # cheapest first; the next one takes over when a budget is used
rpm_override: float | None = None
next_start: dict[str, float] = {}


def set_rpm(rpm: float) -> None:
    """Pace every request at rpm a minute instead of the stored default, retries counted."""
    global rpm_override
    if rpm <= 0:
        raise ReleaseError("--rpm must be a positive number of requests per minute")
    rpm_override = rpm


def pace_request(model: str) -> None:
    """Wait for the model's next slot, then count the request against its daily budget."""
    rpm = rpm_override if rpm_override is not None else default_rpm(model)
    next_start[model] = wait_for_slot(model, 60 / rpm, next_start.get(model, 0.0))
    record_request(model)


def pick_model(chain: tuple[str, ...]) -> str:
    """The first model of the chain with requests left today."""
    for model in chain:
        if remaining_today(model) > 0:
            return model
    raise LimitError(
        "No speech request is left today on " + ", ".join(chain) + ". The daily limit resets at "
        "midnight Pacific time (9:00 in Belgium); `read_aloud.py plan` shows the budget."
    )


def mp3_frame(audio: bytes, offset: int, location: Path) -> tuple[int, float]:
    """The size in bytes and length in seconds of the MPEG Layer III frame at offset."""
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
    return frame_size, (1152 if version == 3 else 576) / sample_rate


def mp3_start(audio: bytes) -> int:
    """Skip an optional ID3v2 tag."""
    offset = 0
    if audio.startswith(b"ID3") and len(audio) >= 10 and all(b < 128 for b in audio[6:10]):
        offset = 10 + sum(byte << (7 * (3 - index)) for index, byte in enumerate(audio[6:10]))
        if audio[5] & 0x10:
            offset += 10
    return offset


def audio_digest(audio: bytes, location: Path) -> str:
    """Require a complete MPEG Layer III frame, then return the audio's SHA-256."""
    mp3_frame(audio, mp3_start(audio), location)
    return hashlib.sha256(audio).hexdigest()


def mp3_seconds(audio: bytes, location: Path) -> float:
    """The length of the MP3's audio, summed over its frames."""
    offset, seconds = mp3_start(audio), 0.0
    while offset + 4 <= len(audio):
        try:
            size, length = mp3_frame(audio, offset, location)
        except ReleaseError:
            if seconds:
                break  # trailing bytes after the last frame
            raise
        offset, seconds = offset + size, seconds + length
    return seconds


# Kore reads about 0.1 s per letter, plus a short lead-in. A clip longer than that by more than
# EXTRA_SECONDS says something its text doesn't: in issue #137, 29 clips spoke their style line
# (« Parle doucement… à un enfant de six ans ») 7 to 13 s too long, and 7 held a sentence from
# another clip. Transcripts missed all of them; legitimate slow clips stay under 5 s extra.
SECONDS_PER_LETTER = 0.103
LEAD_SECONDS = 0.5
EXTRA_SECONDS = 6.0


# TTS reads every word it is sent, instructions included (#137): a text must be only what the
# child hears.
VOICE_INSTRUCTION = re.compile(
    r"\b(?:parle|lis|lit|dis|prononce)\b[^.!?]*\b(?:doucement|distinctement|lentement|seulement"
    r"|clairement|voix)\b|enfant de (?:six|6) ans|\bstyle\b",
    re.IGNORECASE,
)


def wav_seconds(audio: bytes) -> float:
    with wave.open(io.BytesIO(audio)) as source:
        return float(source.getnframes() / source.getframerate())


def too_long(text: str, seconds: float) -> bool:
    """Whether a clip is too long to be a reading of its text alone."""
    letters = len(re.findall(r"\w", text))
    return seconds > LEAD_SECONDS + SECONDS_PER_LETTER * letters + EXTRA_SECONDS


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
        if clip["settings"] not in VOICE_SETTINGS:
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
        seconds = mp3_seconds(path.read_bytes(), path)
        if too_long(clip["text"], seconds):
            raise ReleaseError(
                f"{key}: {seconds:.1f} s is too long for its text; it may speak a style line or"
                " another clip's words. Listen to it, then regenerate it."
            )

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


# A longer wait is a spent daily limit: stop rather than sleep until the reset.
MAX_RETRY_WAIT_SECONDS = 600


def wait_to_retry(delay: float, model: str | None = None) -> None:
    if delay > MAX_RETRY_WAIT_SECONDS:
        if model:
            mark_spent(model)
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
            pace_request(model)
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
                wait_to_retry(delay, model)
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
    """A « … » blank, or a worked example (« Exemple : … »), has a pause the batch cut mistakes for a gap."""
    return "…" in text or "..." in text or text.startswith("Exemple")


def batches(texts: list[str], characters: int = BATCH_CHARACTERS) -> list[list[str]]:
    """Group texts up to BATCH_CHARACTERS; a text with an inner pause is always alone."""
    groups: list[list[str]] = []
    for text in texts:
        if (
            groups
            and not has_inner_pause(text)
            and not has_inner_pause(groups[-1][0])
            and sum(map(len, groups[-1])) + len(text) <= characters
        ):
            groups[-1].append(text)
        else:
            groups.append([text])
    return groups


def synthesize_group(group: list[str], key: str, chain: tuple[str, ...]) -> list[tuple[bytes, str]]:
    """One call for the group; if it can't be cut cleanly, split it in halves (a pair goes alone).

    Returns each text's audio with the model that spoke it. Each call goes to the first model of
    the chain with requests left, so a spent daily budget moves on instead of stopping the run.
    """
    model = pick_model(chain)
    if len(group) == 1:
        for _attempt in range(2):
            audio = synthesize(group[0], key, model)
            if not too_long(group[0], wav_seconds(audio)):
                return [(audio, model)]
            print(f"Too long for its text, once more: {group[0]!r}", file=sys.stderr, flush=True)
            model = pick_model(chain)
        raise ReleaseError(f"Gemini read more than the text twice: {group[0]!r}")
    heard = synthesize(PAUSE.join(group), key, model)
    try:
        pieces = split_speech(heard, group)
        if any(
            too_long(text, wav_seconds(piece)) for text, piece in zip(group, pieces, strict=True)
        ):
            raise ReleaseError("A cut piece is too long for its text")
        print(f"One call for {len(group)} texts", file=sys.stderr, flush=True)
        return [(piece, model) for piece in pieces]
    except ReleaseError as error:
        print(f"{error}: splitting {len(group)} texts", file=sys.stderr, flush=True)
        middle = 1 if len(group) == 2 else len(group) // 2
        return synthesize_group(group[:middle], key, chain) + synthesize_group(
            group[middle:], key, chain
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


def save_review(path: Path, review: dict[str, Any]) -> None:
    """Write workflow state whole or not at all."""
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n")
    temporary.replace(path)


def chain_for(model: str) -> tuple[str, ...]:
    if model == "auto":
        return TTS_CHAIN
    if model not in TTS_CHAIN:
        raise ReleaseError(f"Unsupported speech model: {model}")
    return (model,)


def validate_request(texts: dict[str, str], output: Path) -> None:
    for key, text in texts.items():
        nonempty(text, key)
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", key):
            raise ReleaseError(f"{key!r}: invalid clip key")
        if VOICE_INSTRUCTION.search(text):
            raise ReleaseError(
                f"{key}: the text holds an instruction to the voice, which TTS would read aloud."
                " Send only the words the child hears."
            )
    if in_app_audio(output):
        raise ReleaseError("Write the review clips outside the app's audio assets")


def generate(
    texts: dict[str, str],
    output: Path,
    model: str = "auto",
    characters: int = BATCH_CHARACTERS,
) -> None:
    """Write <key>.mp3 for each text into a review folder and print what to approve.

    `model` is one speech model, or "auto" for TTS_CHAIN: each request goes to the first model
    with requests left today. A review folder from an interrupted run is resumed: clips already in
    its review.json with the same text are kept, so no request is spent twice.
    """
    validate_request(texts, output)
    chain = chain_for(model)
    review: dict[str, Any] = {}
    review_path = output / "review.json"
    if output.exists():
        if not review_path.exists():
            raise ReleaseError(f"{output}: choose a new review folder")
        earlier = read_json(review_path)
        review = {
            k: v
            for k, v in earlier.items()
            if k in texts and v["text"] == texts[k] and (output / f"{k}.mp3").exists()
        }
    keys = [k for k in texts if k not in review]
    groups = batches([texts[k] for k in keys], characters)
    left = sum(remaining_today(m) for m in chain)
    if len(groups) > left:
        raise LimitError(
            f"This run needs at least {len(groups)} requests and {left} are left today on "
            f"{', '.join(chain)}. Run `read_aloud.py plan` for the budget, or wait for the reset."
        )
    encoder_factory = mp3_encoder()
    api = api_key()
    output.mkdir(parents=True, exist_ok=True)
    done = 0
    for group in groups:
        group_keys = keys[done : done + len(group)]
        for clip_key, (piece, used) in zip(
            group_keys, synthesize_group(group, api, chain), strict=True
        ):
            mp3 = encode_mp3(encoder_factory(), piece)
            path = output / f"{clip_key}.mp3"
            path.write_bytes(mp3)
            review[clip_key] = {
                "text": texts[clip_key],
                "settings": {**SETTINGS, "model": used},
                "sha256": audio_digest(mp3, path),
            }
            save_review(review_path, review)  # after each clip: a spent limit loses nothing
        done += len(group)
    print(json.dumps(review, ensure_ascii=False, indent=2))


def speech_request(text: str) -> dict[str, Any]:
    """One Batch row: the bare text only.

    generateContent has no speech_metadata style annotation. Flash-Lite TTS reads a style line
    put before the text aloud (435 of 464 clips on 4 December 2026), and rejects a
    systemInstruction as an invalid argument, so the batch voice carries no style hint.
    """
    return {
        "contents": [{"parts": [{"text": text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": SETTINGS["voice"]}}
            },
        },
    }


def batch_submit(texts: dict[str, str], output: Path, model: str) -> None:
    validate_request(texts, output)
    if not texts:
        raise ReleaseError("Provide at least one clip to generate")
    output.mkdir(parents=True, exist_ok=True)
    state_path = output / "batch.json"
    if state_path.exists():
        saved = read_json(state_path)
        raise ReleaseError(
            f"{output}: existing batch {saved.get('job') or saved['display']}; use batch-collect"
        )
    if (output / "review.json").exists():
        raise ReleaseError(f"{output}: choose a new folder for the batch review")

    lead_by_text: dict[str, str] = {}
    aliases = {key: lead_by_text.setdefault(text, key) for key, text in texts.items()}
    api = api_key()
    display = f"appforkids-read-aloud-{uuid.uuid4().hex[:12]}"
    state: dict[str, Any] = {"display": display, "model": model, "texts": texts, "aliases": aliases}
    print(
        f"Submitting {len(lead_by_text)} distinct phrases for {len(texts)} clip keys as {display}",
        flush=True,
    )
    # Reserve the directory before paying for a job. Keep the display name if creating the job
    # loses its network response, so the operator can recover it without submitting twice.
    with state_path.open("x", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    try:
        source = gemini_batch.upload(
            api,
            display,
            ({"key": key, "request": speech_request(text)} for text, key in lead_by_text.items()),
        )
    except (OSError, ReleaseError) as error:
        del error
        state_path.unlink()
        raise
    state["job"] = gemini_batch.submit(api, model, display, source)
    save_review(state_path, state)
    print(f"{state['job']} queued. Use batch-collect {output} to check or collect it.")


def batch_wav(row: dict[str, Any]) -> bytes:
    parts = (
        part
        for candidate in row["response"]["candidates"]
        for part in candidate.get("content", {}).get("parts", [])
    )
    inline = next(part["inlineData"] for part in parts if "inlineData" in part)
    data = base64.b64decode(inline["data"], validate=True)
    if data.startswith(b"RIFF"):
        return data
    if not inline["mimeType"].lower().startswith(("audio/l16", "audio/pcm")) or len(data) % 2:
        raise ReleaseError("Unexpected Gemini Batch audio format")
    rate = re.search(r"rate=(\d+)", inline["mimeType"])
    output = io.BytesIO()
    with wave.open(output, "wb") as target:
        target.setparams((1, 2, int(rate[1]) if rate else 24000, 0, "NONE", "not compressed"))
        target.writeframes(data)
    return output.getvalue()


def batch_collect(output: Path, job: str | None = None) -> None:
    state_path = output / "batch.json"
    state = read_json(state_path)
    if in_app_audio(output):
        raise ReleaseError("Write the review clips outside the app's audio assets")
    name = state.get("job") or job
    if not name or (job and job != name):
        raise ReleaseError(f"Find the job named {state['display']} and pass its name with --job")
    api = api_key()
    status = gemini_batch.status(api, name)
    if status.get("metadata", {}).get("displayName") != state["display"]:
        raise ReleaseError(f"{name} does not match the saved Batch display name")
    if "job" not in state:
        state["job"] = name
        save_review(state_path, state)
    print(f"{name}: {status.get('metadata', {}).get('state', 'unknown')}", flush=True)
    if not status.get("done"):
        return
    if status.get("error"):
        raise ReleaseError(f"{name}: {status['error'].get('message', 'batch failed')}")

    review_path = output / "review.json"
    review = read_json(review_path) if review_path.exists() else {}
    remaining: dict[str, list[str]] = {}
    for clip, source in state["aliases"].items():
        if clip not in review or not (output / f"{clip}.mp3").is_file():
            remaining.setdefault(source, []).append(clip)
    if not remaining:
        print(f"{len(review)} clips are ready for review.")
        return
    encoder = mp3_encoder()
    for row in gemini_batch.results(api, status):
        source = row.get("key")
        if source not in remaining or "error" in row:
            continue
        try:
            mp3 = encode_mp3(encoder(), batch_wav(row))
            sha = audio_digest(mp3, output / f"{source}.mp3")
            seconds = mp3_seconds(mp3, output / f"{source}.mp3")
            if too_long(state["texts"][source], seconds):
                raise ReleaseError(f"{seconds:.1f} s is too long for its text; resubmit it")
        except (KeyError, StopIteration, ValueError, ReleaseError) as error:
            print(f"{source}: {error or 'no audio returned'}", file=sys.stderr)
            continue
        for clip in remaining.pop(source):
            (output / f"{clip}.mp3").write_bytes(mp3)
            review[clip] = {
                "text": state["texts"][clip],
                "settings": {**BATCH_SETTINGS, "model": state["model"]},
                "sha256": sha,
            }
        save_review(review_path, review)
    print(f"{len(review)} clips are ready for review.")
    if remaining:
        failed = (clip for clips in remaining.values() for clip in clips)
        raise ReleaseError(f"No usable Batch audio for: {', '.join(failed)}")


def plan(texts: dict[str, str], model: str, characters: int) -> None:
    """Print how many requests a generate run needs, and what each model has left today."""
    chain = chain_for(model)
    groups = batches(list(texts.values()), characters)
    singles = sum(1 for group in groups if len(group) == 1)
    print(
        f"{len(texts)} clips, {sum(map(len, texts.values()))} characters, batches of up to {characters}"
    )
    print(f"At least {len(groups)} requests ({singles} alone: blanks and worked examples)")
    for name in chain:
        print(f"{name}: {remaining_today(name)} requests left today")


TRANSCRIBE_MODEL = "gemini-3.8-flash"
TRANSCRIBE_GROUP = 8
TRANSCRIBE_PROMPT = (
    "Transcris mot pour mot chaque extrait audio français, séparément et dans l'ordre."
    " Écris les petits nombres en lettres. Si un extrait a du bruit, de la musique, une voix"
    " coupée ou deux phrases sans lien, ajoute à la fin de sa transcription [PROBLÈME: …]."
)


NUMBER_WORDS = {
    "zéro": "0",
    "un": "1",
    "deux": "2",
    "trois": "3",
    "quatre": "4",
    "cinq": "5",
    "six": "6",
    "sept": "7",
    "huit": "8",
    "neuf": "9",
    "dix": "10",
    "onze": "11",
    "douze": "12",
    "treize": "13",
    "quatorze": "14",
    "quinze": "15",
    "seize": "16",
    "vingt": "20",
    "une": "1",
}


FRACTION_WORDS = {"2": "demi", "3": "tiers", "4": "quart", "8": "huitième"}
SINGULAR = {
    "demis": "demi",
    "quarts": "quart",
    "huitièmes": "huitième",
    "moitiés": "moitié",
    "ses": "ces",
}


def comparable(text: str) -> str:
    """Lowercase words, small numbers as digits, « 3/4 » as « 3 quart » and silent endings
    dropped, so a transcript matches any spelling that sounds the same: « trois quarts » matches
    « 3/4 », « elle » matches « elles ». A different word, a filled-in « … » blank or a cut still
    differs.

    « un » is also the article; a transcript that reads « 1 » for it matches too, which is safe.
    """
    text = re.sub(
        r"(\d+)\s*/\s*([2348])\b",
        lambda match: f"{match[1]} {FRACTION_WORDS[match[2]]}",
        text.lower().replace("’", "'"),
    )
    text = text.replace("+", " plus ").replace("î", "i").replace("û", "u")
    words = (NUMBER_WORDS.get(word, word) for word in re.findall(r"[\w]+", text))
    # Spaces dropped too: « bleu-vert » and « bleu vert » read alike.
    return "".join(sound(SINGULAR.get(word, word)) for word in words)


def sound(word: str) -> str:
    """Drop the silent endings a transcript cannot hear: « elles » and « elle », « mangent » and
    « mange », « devrons » and « devront », « joué » and « jouer » sound the same."""
    for _ in range(2):  # « restent » and « reste » both become « rest »
        word = re.sub(r"(?<=\w\w)(ent|s|x|t|d|e)$", "", word)
    return re.sub(r"(er|ez|é)$", "é", word)


def transcribe_group(review: Path, keys: list[str], model: str, api: str) -> list[str]:
    """Transcribe up to TRANSCRIBE_GROUP clips in one request; one transcript per clip, in order."""
    parts: list[dict[str, Any]] = [{"text": TRANSCRIBE_PROMPT}]
    for number, clip_key in enumerate(keys, 1):
        audio = base64.b64encode((review / f"{clip_key}.mp3").read_bytes()).decode()
        parts += [
            {"text": f"Extrait {number} :"},
            {"inline_data": {"mime_type": "audio/mpeg", "data": audio}},
        ]
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "thinkingConfig": {"thinkingBudget": 0},
            "responseMimeType": "application/json",
            "responseSchema": {
                "type": "ARRAY",
                "items": {"type": "STRING"},
                "minItems": len(keys),
                "maxItems": len(keys),
            },
        },
    }
    request = Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": api},
    )
    for attempt in range(RETRIES):
        pace_request(model)
        try:
            with urlopen(request, timeout=120) as response:
                result = json.load(response)
            text = "".join(
                part.get("text", "")
                for part in result["candidates"][0]["content"]["parts"]
                if not part.get("thought")
            )
            heard = json.loads(text)
            if not isinstance(heard, list) or len(heard) != len(keys):
                raise ValueError("a transcript count that differs from the clip count")
            return [str(item).strip() for item in heard]
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == RETRIES - 1:
                raise ReleaseError(f"{keys[0]}…: transcription failed ({error.code})") from error
            wait_to_retry(retry_delay(error), model)
        except (URLError, TimeoutError, ValueError, KeyError, IndexError) as error:
            if attempt == RETRIES - 1:
                raise ReleaseError(f"{keys[0]}…: transcription failed ({error})") from error
            print(f"Transcription retry: {type(error).__name__}", file=sys.stderr, flush=True)
    raise AssertionError("unreachable")


def transcribe(review: Path, model: str = TRANSCRIBE_MODEL) -> list[str]:
    """Transcribe each reviewed clip with Gemini and return the keys whose words differ.

    Sends TRANSCRIBE_GROUP clips per request and saves transcripts.json after each one, so a
    stopped run resumes where it left off. A transcript is a check for the parent who delegated
    listening, not a substitute for their ear: read every flagged transcript before regenerating.
    """
    expected = read_json(review / "review.json")
    path = review / "transcripts.json"
    heard: dict[str, str] = read_json(path) if path.exists() else {}
    todo = [key for key in expected if key not in heard]
    api = api_key() if todo else ""
    for start in range(0, len(todo), TRANSCRIBE_GROUP):
        group = todo[start : start + TRANSCRIBE_GROUP]
        heard.update(zip(group, transcribe_group(review, group, model, api), strict=True))
        save_review(path, heard)
        print(f"{len(heard)}/{len(expected)} transcribed", flush=True)
    flagged = []
    for clip_key, entry in expected.items():
        same = comparable(heard[clip_key]) == comparable(entry["text"])
        clip = review / f"{clip_key}.mp3"
        # A transcript can leave out extra speech, such as a spoken style line (#137).
        seconds = mp3_seconds(clip.read_bytes(), clip)
        if too_long(entry["text"], seconds):
            flagged.append(clip_key)
            print(f"⏱ {clip_key}: {seconds:.1f} s is too long for {entry['text']!r}", flush=True)
        elif not same or "PROBLÈME" in heard[clip_key].upper():
            flagged.append(clip_key)
            print(f"≠ {clip_key}: {entry['text']!r} → {heard[clip_key]!r}", flush=True)
    print(f"{len(expected) - len(flagged)} of {len(expected)} clips match their text")
    return flagged


RPM_HELP = (
    "requests per minute; default: 60%% of the stored limit for the model "
    "(GEMINI_LIMITS, read on LIMITS_READ_ON)"
)


def read_texts(path: Path) -> dict[str, str]:
    texts = read_json(path)
    if not isinstance(texts, dict) or not all(isinstance(text, str) for text in texts.values()):
        raise ReleaseError(f"{path}: expected an object of clip key to text")
    return texts


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("check")
    validation.add_argument("--app", default=PETITS_PAS, help="registered app ID")
    validation.add_argument("--audio-dir", type=Path, help="default: the app's own clips")
    generation = commands.add_parser(
        "generate", help="read a JSON object of clip key to exact text; write a review folder"
    )
    generation.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    generation.add_argument("output", type=Path, help="new folder outside the app's assets")
    generation.add_argument(
        "--model",
        choices=("auto", *TTS_CHAIN),
        default="auto",
        help="auto: the cheapest model with requests left today, then the next",
    )
    generation.add_argument("--rpm", type=float, help=RPM_HELP)
    generation.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)
    planning = commands.add_parser("plan", help="count the requests a generate run needs")
    planning.add_argument("texts", type=Path)
    planning.add_argument("--model", choices=("auto", *TTS_CHAIN), default="auto")
    planning.add_argument("--batch-characters", type=int, default=BATCH_CHARACTERS)
    transcription = commands.add_parser(
        "transcribe", help="transcribe a review folder's clips and flag the ones that differ"
    )
    transcription.add_argument("review", type=Path, help="a folder written by generate")
    transcription.add_argument("--model", default=TRANSCRIBE_MODEL, help="a Gemini audio model")
    transcription.add_argument("--rpm", type=float, help=RPM_HELP)
    submission = commands.add_parser(
        "batch-submit",
        help="queue one Gemini Batch job, one request per distinct text, half the live price",
    )
    submission.add_argument("texts", type=Path, help='JSON file: {"<key>": "<text>"}')
    submission.add_argument("output", type=Path, help="new folder outside the app's assets")
    submission.add_argument("--model", choices=TTS_CHAIN, default=TTS_CHAIN[0])
    collection = commands.add_parser(
        "batch-collect", help="check a queued Batch job; once done, write its clips for review"
    )
    collection.add_argument("output", type=Path, help="the folder given to batch-submit")
    collection.add_argument("--job", help="batches/… name, if batch-submit lost the response")
    args = parser.parse_args()
    try:
        if args.command == "check":
            check(args.audio_dir or audio_dir(args.app))
        elif args.command == "batch-collect":
            batch_collect(args.output, args.job)
        elif args.command == "batch-submit":
            batch_submit(read_texts(args.texts), args.output, args.model)
        elif args.command == "transcribe":
            if args.rpm is not None:
                set_rpm(args.rpm)
            flagged = transcribe(args.review, args.model)
            if flagged:
                print(f"Regenerate or review: {', '.join(flagged)}", file=sys.stderr)
                return 1
        else:
            texts = read_texts(args.texts)
            if args.command == "plan":
                plan(texts, args.model, args.batch_characters)
            else:
                if args.rpm is not None:
                    set_rpm(args.rpm)
                generate(texts, args.output, args.model, args.batch_characters)
    except (OSError, ReleaseError, LimitError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
