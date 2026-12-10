#!/usr/bin/env python3
"""Draw the app's pictures with Gemini for review, approve them into the APK, or check them.

The app's one look (ADR 0009) has a Pâte à modeler backdrop, guide character and counting star.
Game cards use the same clay style. The app never calls Gemini: it shows the approved WebP files bundled in the APK.
"""

import argparse
import base64
import hashlib
import io
import json
import os
import shutil
import sys
import time
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from gemini_credentials import api_key
from gemini_limits import LimitError, default_rpm, record_request, wait_for_slot
from jsonio import DataError, read_json

REPO = Path(__file__).resolve().parents[1]
ART = REPO / "app/src/main/assets/art"
MANIFEST = ART / "manifest.json"
MODEL = os.environ.get("GEMINI_IMAGE_MODEL", "gemini-3.1-flash-image")
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
RETRIES = 5
# Requests run at --rpm, or at 60% of the model's stored limit (gemini_limits.py), and count
# against its daily budget.
rpm_override: float | None = None
next_start = 0.0


def set_rpm(rpm: float) -> None:
    """Pace requests at rpm a minute instead of the stored default, retries counted."""
    global rpm_override
    if rpm <= 0:
        raise ArtError("--rpm must be a positive number of requests per minute")
    rpm_override = rpm


BACKDROP_SIZE = (2000, 1200)
SPRITE_SIZES = {
    "mascot": 640,
    "mascot-cheer": 640,
    "star": 256,
    "card": 560,
    "planet": 640,
    "diagram": 1600,
}

ON_WHITE = (
    " Full figure, centred, with generous margin, on a plain solid pure white background."
    " No ground shadow, no text, no letters, no frame."
)
CALM_CENTRE = (
    " Landscape 16:9. Keep the large central area and the upper middle calm and nearly empty:"
    " decoration only along the bottom edge and in the corners. No characters, no text, no letters."
)
# Shared by every look's counting star: simple, countable, without a face (Petersen & McNeil).
STAR = (
    "A single five-pointed star, a simple countable object for a counting game, bright sunny"
    " lemon-gold yellow (not brown, not orange) with a slightly darker golden outline and one"
    " small white highlight, no face, no sparkles, nothing around it."
)
CARD = (
    "A picture for a children's learning game card: {picture}. Soft 3D pâte à modeler"
    " illustration, handmade matte modelling clay with softly rounded forms and only a few subtle"
    " fingerprints, gentle studio light, warm pastel peach, mint, butter yellow and lavender."
    " Simple, clear shapes recognisable to a six-year-old. No dark outline, no printed marks,"
    " no text, no letters, no numerals, no motion lines."
)

# Solar-system pictures keep each body's real colours, so the games' facts hold (#96).
PLANET = (
    "A picture for a children's science game: {picture}. Soft 3D pâte à modeler illustration,"
    " handmade matte modelling clay with softly rounded forms and a few subtle fingerprints,"
    " gentle studio light. Keep the body's true colours so a six-year-old recognises it."
    " Simple, clear shapes. No face, no text, no letters, no numerals, no motion lines."
)
PLANET_PICTURES = {
    "soleil": "the Sun, a big glowing yellow-orange ball of clay with a few soft flame bumps",
    "mercure": "the planet Mercury, a small grey ball of clay covered with little round craters",
    "venus": "the planet Venus, a pale creamy yellow ball of clay wrapped in thick swirling clouds",
    "terre": (
        "the planet Earth, a ball of clay with blue oceans, green and brown continents and a"
        " few white clouds"
    ),
    "mars": "the planet Mars, a rusty red ball of clay with a few small craters",
    "jupiter": (
        "the planet Jupiter, a big ball of clay with cream, orange and brown stripes and one"
        " oval red spot"
    ),
    "saturne": (
        "the planet Saturn, a pale golden ball of clay with large flat rings around it, seen"
        " slightly from above, the whole ring visible and floating, nothing under it"
    ),
    "uranus": (
        "the planet Uranus, a smooth pale blue-green ball of clay with soft faint bands, no rings"
    ),
    "neptune": "the planet Neptune, a deep blue ball of clay with a few white streaks",
}
SOLAR_SYSTEM = (
    "the solar system in a row from left to right: on the far left a big glowing yellow Sun,"
    " then exactly eight planets in this order, each clearly separated: tiny grey Mercury with"
    " craters, small pale yellow cloudy Venus, small blue and green Earth with white clouds,"
    " small red Mars, then the largest planet Jupiter with orange and cream stripes and a red"
    " spot, then golden Saturn with large flat rings, then medium blue-green Uranus tipped on"
    " its side with thin vertical rings, then medium deep blue Neptune last. Jupiter is the"
    " biggest planet; Mercury is the smallest. Landscape 16:9"
)

LOOKS: dict[str, dict[str, str]] = {
    "argile": {
        "style": (
            "Soft 3D pâte à modeler illustration, matte modelling clay, softly rounded shapes,"
            " subtle fingerprints, gentle studio lighting, pastel peach, mint, butter yellow and"
            " lavender."
        ),
        "mascot": (
            "a cute snail made of modelling clay, a coral pink spiral shell and a mint green body,"
            " eyes on two little stalks, a gentle smile"
        ),
        "backdrop": (
            "A soft peach background with gentle pastel clay blobs: mint mounds and small pebbles"
            " along the bottom, a butter-yellow sun blob in the top right, a lavender blob at left."
        ),
    },
}
ASSETS = ("backdrop", "mascot", "mascot-cheer", "star")
GAME_CARD_PICTURES = {
    "compter-les-etoiles": "three friendly golden clay stars in a row, ready to be counted",
    "ecrire-et-decouper-les-fractions": (
        "child-safe scissors beside a square clay-coloured paper sheet divided into equal pieces"
    ),
    "l-atelier-des-fractions": (
        "a round clay birthday cake cut into eight equal slices with pink frosting, and a small"
        " rounded cake knife beside it"
    ),
    "les-fractions-autour-de-moi": (
        "a sandwich cut in half, a pizza cut into equal slices and an orange split into segments,"
        " on a small picnic cloth"
    ),
    "les-planetes": "a smiling clay rocket flying past a blue and green Earth and a red Mars",
    "les-syllabes-des-planetes": (
        "a ringed golden clay planet beside three rounded clay building blocks in a row,"
        " floating, with no table or ground under them"
    ),
    "qui-suis-je-dans-le-systeme-solaire": (
        "a child's clay magnifying glass held in front of a red planet and a ringed planet"
    ),
    "les-mots-de-meme-sens": (
        "two friendly round clay speech bubbles of the same shape, one mint and one peach,"
        " high-fiving like twins, with a small coral heart between them"
    ),
    "partager-et-comparer-les-parts": (
        "two happy children sharing chocolate broken into equal clay squares"
    ),
}


class ArtError(Exception):
    pass


def prompt_for(look: str, asset: str) -> str:
    spec = LOOKS[look]
    if asset == "backdrop":
        return f"{spec['style']} {spec['backdrop']}{CALM_CENTRE}"
    style = spec.get("sprite_style", spec["style"])
    if asset == "mascot":
        return f"{style} {spec['mascot']}, standing, calm and happy.{ON_WHITE}"
    if asset == "mascot-cheer":
        return f"{style} {spec['mascot']}, cheering with both arms up, delighted.{ON_WHITE}"
    if asset == "star":
        return f"{style} {STAR}{ON_WHITE}"
    raise ArtError(f"Unknown asset {asset!r}; choose from {', '.join(ASSETS)}")


def pace_request() -> None:
    """Keep image generation at its pace and daily budget, including after a slow response."""
    global next_start
    rpm = rpm_override if rpm_override is not None else default_rpm(MODEL)
    next_start = wait_for_slot(MODEL, 60 / rpm, next_start)
    record_request(MODEL)


def draw(prompt: str, key: str, aspect: str) -> bytes:
    """Return Gemini's image for the prompt."""
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": aspect},
        },
    }
    request = Request(
        ENDPOINT.format(model=MODEL),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    for attempt in range(RETRIES):
        pace_request()
        try:
            with urlopen(request, timeout=300) as response:
                result: dict[str, Any] = json.load(response)
            break
        except HTTPError as error:
            if error.code not in (429, 500, 503) or attempt == RETRIES - 1:
                raise ArtError(f"Gemini returned HTTP {error.code}") from error
            print("Gemini is busy: waiting a minute", file=sys.stderr, flush=True)
            time.sleep(65)
        except URLError as error:
            raise ArtError("Could not reach Gemini") from error
    try:
        return next(
            base64.b64decode(part["inlineData"]["data"])
            for part in result["candidates"][0]["content"]["parts"]
            if "inlineData" in part
        )
    except (StopIteration, KeyError, IndexError, TypeError, ValueError) as error:
        raise ArtError("Gemini did not return a picture; try again or reword it") from error


def backdrop(raw: bytes) -> bytes:
    """Cover the tablet screen: scale to fill 2000×1200, then crop the middle."""
    from PIL import Image  # Only for drawing; `check` runs on the build machine's python3.

    picture = Image.open(io.BytesIO(raw)).convert("RGB")
    width, height = BACKDROP_SIZE
    scale = max(width / picture.width, height / picture.height)
    picture = picture.resize(
        (round(picture.width * scale), round(picture.height * scale)), Image.Resampling.LANCZOS
    )
    left = (picture.width - width) // 2
    top = (picture.height - height) // 2
    picture = picture.crop((left, top, left + width, top + height))
    out = io.BytesIO()
    picture.save(out, "WEBP", quality=80, method=6)
    return out.getvalue()


def sprite(raw: bytes, size: int) -> bytes:
    """Cut the figure out of its white background, trim it and fit it in a size×size box."""
    from PIL import Image, ImageDraw, ImageFilter

    picture = Image.open(io.BytesIO(raw)).convert("RGB")
    marked = picture.copy()
    sentinel = (255, 0, 254)
    width, height = marked.size
    step = max(1, min(width, height) // 32)
    edge = [(x, y) for x in range(0, width, step) for y in (0, height - 1)]
    edge += [(x, y) for y in range(0, height, step) for x in (0, width - 1)]
    for point in edge:
        pixel = marked.getpixel(point)
        if isinstance(pixel, tuple) and pixel != sentinel and min(pixel[:3]) >= 225:
            ImageDraw.floodfill(marked, point, sentinel, thresh=40)
    alpha = Image.new("L", marked.size, 255)
    alpha.putdata([0 if pixel == sentinel else 255 for pixel in marked.get_flattened_data()])
    # Drop the pale fringe the cut leaves, then soften the edge slightly.
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(0.8))
    figure = picture.convert("RGBA")
    figure.putalpha(alpha)
    box = alpha.point(lambda value: 255 if value > 16 else 0).getbbox()
    if box is None:
        raise ArtError("The picture has no figure on a white background; draw it again")
    figure = figure.crop(box)
    figure.thumbnail((size, size), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    figure.save(out, "WEBP", quality=88, method=6)
    return out.getvalue()


def save_for_review(review: Path, path: str, picture: bytes, prompt: str) -> None:
    target = review / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(picture)
    log = review / "review.json"
    entries: dict[str, Any] = json.loads(log.read_text()) if log.exists() else {}
    entries[path] = {"prompt": prompt, "model": MODEL}
    log.write_text(json.dumps(entries, ensure_ascii=False, indent=2) + "\n")
    print(f"{target}\n  {prompt}")


def generate(look: str, assets: list[str], review: Path, key: str) -> None:
    if look not in LOOKS:
        raise ArtError(f"Unknown look {look!r}; choose from {', '.join(LOOKS)}")
    for asset in assets:
        prompt = prompt_for(look, asset)
        if asset == "backdrop":
            picture = backdrop(draw(prompt, key, "16:9"))
        else:
            picture = sprite(draw(prompt, key, "1:1"), SPRITE_SIZES[asset])
        save_for_review(review, f"argile/{asset}.webp", picture, prompt)


def card(game: str, picture: str, review: Path, key: str) -> None:
    prompt = CARD.format(picture=picture) + ON_WHITE
    image = sprite(draw(prompt, key, "1:1"), SPRITE_SIZES["card"])
    save_for_review(review, f"games/{game}.webp", image, prompt)


def generate_planets(review: Path, key: str, names: list[str]) -> None:
    """Draw the Sun, the eight planets and the solar system, in series."""
    for name in names:
        if name == "systeme-solaire":
            prompt = PLANET.format(picture=SOLAR_SYSTEM) + ON_WHITE
            image = sprite(draw(prompt, key, "16:9"), SPRITE_SIZES["diagram"])
        else:
            prompt = PLANET.format(picture=PLANET_PICTURES[name]) + ON_WHITE
            image = sprite(draw(prompt, key, "1:1"), SPRITE_SIZES["planet"])
        save_for_review(review, f"planets/{name}.webp", image, prompt)


def generate_cards(review: Path, key: str) -> None:
    """Draw all shared game cards in series, preserving the per-request Gemini delay."""
    for game, picture in GAME_CARD_PICTURES.items():
        card(game, picture, review, key)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_manifest(path: Path = MANIFEST) -> dict[str, Any]:
    if not path.exists():
        return {}
    entries: dict[str, Any] = json.loads(path.read_text())
    return entries


def approve(review: Path, paths: list[str]) -> None:
    """Copy the reviewed pictures into the APK's assets and record how each was drawn."""
    log: dict[str, Any] = read_json(review / "review.json")
    manifest = read_manifest(MANIFEST)
    for path in paths or sorted(log):
        if path not in log:
            raise ArtError(f"{path} was not drawn in {review}")
        program = log[path].get("program")
        if program is not None and digest(review / program) != log[path].get("programSha256"):
            raise ArtError(f"{path}: its program changed after it was drawn")
        target = ART / path
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(review / path, target)
        if program is not None:
            # A code-drawn picture is committed with the program that draws it.
            committed = programs_root(ART) / program
            committed.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(review / program, committed)
        manifest[path] = {**log[path], "sha256": digest(target)}
        print(f"Approved {path}")
    MANIFEST.write_text(
        json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=2) + "\n"
    )


def programs_root(art_dir: Path) -> Path:
    """Diagram programs sit in app/src/main/diagrams, outside the assets the APK packages."""
    return art_dir.parent.parent


def check(art_dir: Path = ART, programs: Path | None = None) -> None:
    """Every bundled picture is in the manifest with its exact contents, and nothing else is.
    Given the programs' root, each code-drawn picture's program is committed there with the hash
    it was drawn from. A release's staged copy of the art holds pictures only, so it passes none."""
    manifest = read_manifest(art_dir / "manifest.json")
    bundled = {
        path.relative_to(art_dir).as_posix() for path in art_dir.rglob("*.webp") if path.is_file()
    }
    problems = [f"Not approved: {path}" for path in sorted(bundled - set(manifest))]
    problems += [f"Missing: {path}" for path in sorted(set(manifest) - bundled)]
    problems += [
        f"Changed since approval: {path}"
        for path in sorted(set(manifest) & bundled)
        if digest(art_dir / path) != manifest[path]["sha256"]
    ]
    problems += [
        f"Missing: argile/{asset}.webp" for asset in ASSETS if f"argile/{asset}.webp" not in bundled
    ]
    if programs is not None:
        problems += program_problems(manifest, programs)
    if problems:
        raise ArtError("\n".join(problems))
    print(f"{len(manifest)} approved pictures match the manifest")


def program_problems(manifest: dict[str, Any], root: Path) -> list[str]:
    programs = {
        entry["program"]: entry.get("programSha256")
        for entry in manifest.values()
        if "program" in entry
    }
    committed = {path.relative_to(root).as_posix() for path in (root / "diagrams").glob("*.py")}
    problems = [f"Program not approved: {path}" for path in sorted(committed - set(programs))]
    problems += [f"Program missing: {path}" for path in sorted(set(programs) - committed)]
    problems += [
        f"Program changed since approval: {path}"
        for path in sorted(set(programs) & committed)
        if digest(root / path) != programs[path]
    ]
    return problems


RPM_HELP = "requests per minute; default: 60%% of the model's stored limit (gemini_limits.py)"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    looks = commands.add_parser("look", help="draw a look's pictures for review")
    looks.add_argument("look", choices=sorted(LOOKS))
    looks.add_argument("--asset", action="append", choices=ASSETS)
    looks.add_argument("--out", type=Path, required=True)
    looks.add_argument("--rpm", type=float, help=RPM_HELP)
    cards = commands.add_parser("card", help="draw a game's card picture for review")
    cards.add_argument("game", help="the game ID, such as compter-les-etoiles")
    cards.add_argument("picture", help="what the sticker shows, in English")
    cards.add_argument("--out", type=Path, required=True)
    cards.add_argument("--rpm", type=float, help=RPM_HELP)
    all_cards = commands.add_parser("cards", help="draw every shared game-card picture for review")
    all_cards.add_argument("--out", type=Path, required=True)
    all_cards.add_argument("--rpm", type=float, help=RPM_HELP)
    planets = commands.add_parser("planets", help="draw the solar-system pictures for review")
    planets.add_argument(
        "--only", action="append", choices=[*PLANET_PICTURES, "systeme-solaire"], default=None
    )
    planets.add_argument("--out", type=Path, required=True)
    planets.add_argument("--rpm", type=float, help=RPM_HELP)
    approving = commands.add_parser("approve", help="bundle reviewed pictures in the APK")
    approving.add_argument("review", type=Path)
    approving.add_argument("paths", nargs="*", help="only these, such as games/mon-jeu.webp")
    commands.add_parser("check", help="check the bundled pictures against the manifest")
    arguments = parser.parse_args()
    if getattr(arguments, "rpm", None) is not None:
        set_rpm(arguments.rpm)
    try:
        if arguments.command == "look":
            generate(arguments.look, arguments.asset or list(ASSETS), arguments.out, api_key())
        elif arguments.command == "card":
            card(arguments.game, arguments.picture, arguments.out, api_key())
        elif arguments.command == "planets":
            names = arguments.only or [*PLANET_PICTURES, "systeme-solaire"]
            generate_planets(arguments.out, api_key(), names)
        elif arguments.command == "cards":
            generate_cards(arguments.out, api_key())
        elif arguments.command == "approve":
            approve(arguments.review, arguments.paths)
        else:
            check(ART, programs_root(ART))
    except (ArtError, DataError, LimitError, OSError, json.JSONDecodeError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
