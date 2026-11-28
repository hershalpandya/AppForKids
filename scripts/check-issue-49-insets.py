"""One-off issue #49 evidence: catalogue layout around the system bars.

Runs on a disposable emulator with the preview (debug) APK installed. For each text size it
records the catalogue at rest, scrolled to the end, and after re-entering from a game:
every clickable control's bounds, whether its centre lies under a system bar, and whether a
game is reachable without scrolling. Compare two APKs by running it once for each.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

PACKAGE = "be.hershalpandya.appforkids.preview"
ACTIVITY = f"{PACKAGE}/be.hershalpandya.appforkids.MainActivity"
FILTER_END = "Effacer les filtres"
DUMP = "/sdcard/issue-49-window.xml"


def adb(*args: str) -> str:
    return subprocess.run(
        ["adb", *args], check=True, capture_output=True, text=True, timeout=60
    ).stdout


def bounds(node: ET.Element) -> list[int]:
    return [int(value) for value in re.findall(r"-?\d+", node.attrib["bounds"])]


def screen_size() -> tuple[int, int]:
    sizes = re.findall(r"(\d+)x(\d+)", adb("shell", "wm", "size"))
    width, height = map(int, sizes[-1])
    rotation = adb("shell", "dumpsys", "input")
    if re.search(r"SurfaceOrientation: [13]", rotation):
        width, height = height, width
    return width, height


def bars(reports: Path, label: str) -> list[dict[str, Any]]:
    """System bar frames from the window manager, in screen coordinates."""
    window = adb("shell", "dumpsys", "window")
    (reports / f"{label}-window.txt").write_text(window, encoding="utf-8")
    found = []
    # Android 11+ lists inset sources; the type names changed in Android 13.
    for kind, *frame in re.findall(
        r"(?:type=|ITYPE_)(statusBars|navigationBars|STATUS_BAR|NAVIGATION_BAR)"
        r"[^\n]*?frame=\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\][^\n]*?visible=true",
        window,
    ):
        found.append({"type": kind, "frame": [int(value) for value in frame]})
    if not found:
        # Android 6-10: the bar windows' own frames.
        for kind, *frame in re.findall(
            r"Window\{[^}]*\b(StatusBar|NavigationBar)\}:.*?mFrame=\[(-?\d+),(-?\d+)\]"
            r"\[(-?\d+),(-?\d+)\]",
            window,
            flags=re.S,
        ):
            found.append({"type": kind, "frame": [int(value) for value in frame]})
    unique = {json.dumps(item, sort_keys=True): item for item in found}
    return [bar for bar in unique.values() if bar["frame"][2] > bar["frame"][0]]


def snapshot(label: str, reports: Path) -> dict[str, Any]:
    time.sleep(1.5)
    adb("shell", "uiautomator", "dump", DUMP)
    xml = adb("exec-out", "cat", DUMP)
    (reports / f"{label}.xml").write_text(xml, encoding="utf-8")
    png = subprocess.run(
        ["adb", "exec-out", "screencap", "-p"], check=True, capture_output=True, timeout=60
    ).stdout
    (reports / f"{label}.png").write_bytes(png)
    hierarchy = ET.fromstring(xml)
    system_bars = bars(reports, label)
    width, height = screen_size()
    controls = []
    for node in hierarchy.iter("node"):
        if node.get("package") != PACKAGE or node.get("clickable") != "true":
            continue
        box = bounds(node)
        x, y = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
        under = [
            bar["type"]
            for bar in system_bars
            if bar["frame"][0] <= x < bar["frame"][2] and bar["frame"][1] <= y < bar["frame"][3]
        ]
        controls.append(
            {
                "text": node.get("text") or node.get("content-desc") or "",
                "bounds": box,
                "on_screen": box[3] > box[1] and box[1] < height and box[3] > 0,
                "under_bar": under,
            }
        )
    texts = [control["text"] for control in controls]
    games = controls[texts.index(FILTER_END) + 1 :] if FILTER_END in texts else []
    identity = next(
        (
            bounds(node)
            for node in hierarchy.iter("node")
            if (node.get("text") or "").startswith("Petits Pas")
        ),
        None,
    )
    return {
        "screen": [width, height],
        "bars": system_bars,
        "identity": identity,
        "controls": controls,
        "under_bar": [control["text"] for control in controls if control["under_bar"]],
        "first_game_visible": bool(games) and games[0]["on_screen"],
    }


def tap(text: str, reports: Path) -> None:
    for _ in range(8):
        adb("shell", "uiautomator", "dump", DUMP)
        hierarchy = ET.fromstring(adb("exec-out", "cat", DUMP))
        width, height = screen_size()
        for node in hierarchy.iter("node"):
            if node.get("text") == text and node.get("package") == PACKAGE:
                box = bounds(node)
                y = (box[1] + box[3]) // 2
                if height // 8 < y < height * 7 // 8:
                    adb("shell", "input", "tap", str((box[0] + box[2]) // 2), str(y))
                    time.sleep(1.5)
                    return
        swipe(width, height, up=True)
    raise AssertionError(f"Could not reach {text!r}")


def find_first_game(width: int, height: int) -> str:
    """The first game button below the filters, scrolling down to it if needed."""
    for _ in range(10):
        adb("shell", "uiautomator", "dump", DUMP)
        hierarchy = ET.fromstring(adb("exec-out", "cat", DUMP))
        texts = [
            node.get("text") or ""
            for node in hierarchy.iter("node")
            if node.get("package") == PACKAGE and node.get("clickable") == "true"
        ]
        if FILTER_END in texts and texts.index(FILTER_END) + 1 < len(texts):
            return texts[texts.index(FILTER_END) + 1]
        adb(
            "shell",
            "input",
            "swipe",
            str(width // 2),
            str(height * 3 // 4),
            str(width // 2),
            str(height // 2),
            "400",
        )
        time.sleep(0.5)
    raise AssertionError("No game button found below the filters")


def swipe(width: int, height: int, *, up: bool) -> None:
    start, end = (height * 3 // 4, height // 4) if up else (height // 4, height * 3 // 4)
    adb("shell", "input", "swipe", str(width // 2), str(start), str(width // 2), str(end), "400")
    time.sleep(0.5)


def main() -> None:
    label, reports_dir = sys.argv[1], Path(sys.argv[2])
    reports = reports_dir / label
    reports.mkdir(parents=True, exist_ok=True)
    results: dict[str, Any] = {"api": adb("shell", "getprop", "ro.build.version.sdk").strip()}
    for scale in ("1.0", "2.0"):
        adb("shell", "settings", "put", "system", "font_scale", scale)
        adb("shell", "am", "force-stop", PACKAGE)
        adb("shell", "am", "start", "-W", "-n", ACTIVITY)
        top = snapshot(f"text-{scale}-top", reports)
        width, height = top["screen"]
        for _ in range(12):
            swipe(width, height, up=True)
        bottom = snapshot(f"text-{scale}-bottom", reports)
        for _ in range(12):
            swipe(width, height, up=False)
        first_game = find_first_game(width, height)
        results.setdefault("first_game", first_game)
        tap(first_game, reports)
        tap("Jouer", reports)
        tap("Retour au catalogue", reports)
        reentry = snapshot(f"text-{scale}-reentry", reports)
        results[scale] = {"top": top, "bottom": bottom, "reentry": reentry}
    adb("shell", "settings", "put", "system", "font_scale", "1.0")
    (reports / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    for scale in ("1.0", "2.0"):
        for view in ("top", "bottom", "reentry"):
            item = results[scale][view]
            print(
                f"{label} API {results['api']} text {scale} {view}: "
                f"identity={item['identity']} under_bar={item['under_bar']} "
                f"first_game_visible={item['first_game_visible']}"
            )


if __name__ == "__main__":
    main()
