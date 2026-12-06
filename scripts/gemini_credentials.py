"""Read a local Gemini credential for the media authoring tools."""

import os
import subprocess
import sys

from jsonio import DataError


def api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    if sys.platform != "darwin":
        raise DataError("Set GEMINI_API_KEY in your terminal; see the Gemini setup in the README")

    item = os.environ.get("GEMINI_KEYCHAIN_ITEM", "GEMINI API KEY")
    try:
        found = subprocess.run(
            ["security", "find-generic-password", "-s", item, "-w"],
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise DataError(
            f"No Keychain item {item!r}; set GEMINI_KEYCHAIN_ITEM to its name"
        ) from error
    return found.stdout.strip()
