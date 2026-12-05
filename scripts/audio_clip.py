"""One recorded clip as bytes: MP3 frames, WAV lengths, and cutting one reading into clips.

Pure functions over audio bytes with no Gemini, settings or files. `read_aloud.py` records and
checks clips with them; `split_speech` cuts a reading of several texts at its longest silences.
"""

import hashlib
import io
import itertools
import re
import wave
from pathlib import Path

from jsonio import DataError

SILENCE = 400  # 16-bit amplitude below which a sample counts as silent
MIN_GAP_SECONDS = 0.35
EDGE_SECONDS = 0.15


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
        raise DataError(f"{location}: expected an MP3 with an audio frame")
    bitrates = (32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
    if version != 3:
        bitrates = (8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
    sample_rate = (44100, 48000, 32000)[sample_rate_index] // {0: 4, 2: 2, 3: 1}[version]
    frame_size = (144000 if version == 3 else 72000) * bitrates[bitrate_index - 1] // sample_rate
    frame_size += (header >> 9) & 1
    if offset + frame_size > len(audio):
        raise DataError(f"{location}: truncated MP3 audio")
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
        except DataError:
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


def wav_seconds(audio: bytes) -> float:
    with wave.open(io.BytesIO(audio)) as source:
        return float(source.getnframes() / source.getframerate())


def too_long(text: str, seconds: float) -> bool:
    """Whether a clip is too long to be a reading of its text alone."""
    letters = len(re.findall(r"\w", text))
    return seconds > LEAD_SECONDS + SECONDS_PER_LETTER * letters + EXTRA_SECONDS


def split_speech(audio: bytes, texts: list[str]) -> list[bytes]:
    """Cut one WAV reading of the texts into one WAV per text, at the longest silences.

    Fails if a cut falls in a short pause or a piece's length doesn't fit its text, so a bad cut
    is caught here instead of by ear.
    """
    with wave.open(io.BytesIO(audio)) as source:
        params = source.getparams()
        frames = source.readframes(source.getnframes())
    if params.sampwidth != 2 or params.nchannels != 1:
        raise DataError("Expected 16-bit mono WAV audio")
    samples = memoryview(frames).cast("h")
    rate = params.framerate
    loud = [index for index, value in enumerate(samples) if abs(value) >= SILENCE]
    if not loud:
        raise DataError("Gemini returned silence")
    gaps = [
        (after - before, before, after)
        for before, after in itertools.pairwise(loud)
        if after - before >= MIN_GAP_SECONDS * rate
    ]
    cuts = sorted(gaps, reverse=True)[: len(texts) - 1]
    if len(cuts) != len(texts) - 1:
        raise DataError("Could not find a pause between every text")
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
        raise DataError("A cut piece does not match the length of its text")
    return [piece for _, piece in pieces]
