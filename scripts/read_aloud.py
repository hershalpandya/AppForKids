#!/usr/bin/env python3
"""Generate a Qwen3-TTS clip for review, or check the clips going into the APK."""

import argparse
import datetime
import hashlib
import io
import itertools
import json
import re
import sys
import wave
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from release import ReleaseError, fields, nonempty, read_json

REPO = Path(__file__).resolve().parents[1]
AUDIO = REPO / "app/src/main/assets/audio"
# Qwen's official demo runs the same open model the family approved by ear.
QWEN = "https://qwen-qwen3-tts.hf.space"
VOICE = (
    "Une femme adulte francophone de Belgique, avec un accent naturel de Bruxelles. Elle parle "
    "doucement et distinctement à un enfant de six ans, avec une respiration naturelle, une légère "
    "pause entre les phrases et une intonation interrogative à la fin. Voix seule, sans bruit ni "
    "musique."
)
SETTINGS = {
    "model": "Qwen3-TTS-12Hz-1.7B-VoiceDesign",
    "language": "French",
    "voice_description": VOICE,
    "audioformat": "mp3",
    "audiobitrate": "48",
}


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
        if clip["settings"] != SETTINGS:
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


def synthesize(text: str) -> bytes:
    """Return Qwen's WAV for the text, read from the demo's Gradio queue."""
    endpoint = f"{QWEN}/gradio_api/call/generate_voice_design"
    data = [text, SETTINGS["language"], SETTINGS["voice_description"]]
    try:
        request = Request(
            endpoint,
            data=json.dumps({"data": data}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=30) as response:
            event = json.load(response)["event_id"]
        with urlopen(f"{endpoint}/{event}", timeout=300) as stream:
            lines = stream.read().decode("utf-8").splitlines()
        result = next(
            json.loads(line.removeprefix("data:"))
            for previous, line in itertools.pairwise(lines)
            if previous == "event: complete" and line.startswith("data:")
        )
        url = result[0]["url"]
        if urlparse(url).netloc != urlparse(QWEN).netloc:
            raise ReleaseError("Qwen returned audio from an unexpected host")
        with urlopen(url, timeout=60) as audio:
            return bytes(audio.read())
    except HTTPError as error:
        raise ReleaseError(f"Qwen returned HTTP {error.code}") from error
    except URLError as error:
        raise ReleaseError("Could not reach Qwen's demo") from error
    except (StopIteration, KeyError, IndexError, TypeError, ValueError) as error:
        raise ReleaseError("Qwen's demo did not return audio; try again later") from error


def mp3_encoder() -> Any:
    try:
        import lameenc  # type: ignore[import-not-found]  # Only generation needs the encoder.
    except ImportError as error:
        raise ReleaseError("Run generation with `uv run --with lameenc`") from error
    return lameenc.Encoder()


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
        raise ReleaseError("Qwen's demo did not return WAV audio") from error
    if width != 2:
        raise ReleaseError("Expected 16-bit WAV audio from Qwen")
    encoder.set_bit_rate(int(SETTINGS["audiobitrate"]))
    encoder.set_in_sample_rate(rate)
    encoder.set_channels(channels)
    encoder.set_quality(2)
    return bytes(encoder.encode(frames) + encoder.flush())


def generate(text: str, output: Path) -> None:
    nonempty(text, "text")
    if output.resolve().is_relative_to(AUDIO) or output.suffix != ".mp3":
        raise ReleaseError("Write the review MP3 outside the app's audio assets")
    if output.exists():
        raise ReleaseError(f"{output}: choose a new review file")
    encoder = mp3_encoder()
    audio = encode_mp3(encoder, synthesize(text))
    digest = audio_digest(audio, output)
    with output.open("xb") as stream:
        stream.write(audio)
    print(
        json.dumps(
            {"text": text, "settings": SETTINGS, "sha256": digest},
            ensure_ascii=False,
            indent=2,
        )
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    validation = commands.add_parser("check")
    validation.add_argument("--audio-dir", type=Path, default=AUDIO)
    generation = commands.add_parser("generate")
    generation.add_argument("text")
    generation.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "check":
            check(args.audio_dir)
        else:
            generate(args.text, args.output)
    except (OSError, ReleaseError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
