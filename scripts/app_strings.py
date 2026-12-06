"""An app's own words, as Android shows them, for tools that check or drive the installed app.

`AppStrings.load(app)` reads `app/src/<flavor>/res/values/strings.xml`, and a build type's own
folder on top when given. `text(name, *args)` returns a string as it appears on screen:
Android's escapes resolved and `%1$s`/`%1$d` filled in.
The installed-app suites look up their labels here, so they follow the app's language instead of
repeating its French text.
"""

import re
from dataclasses import dataclass, field
from typing import Self
from xml.etree import ElementTree

from app_registry import AppProfile
from jsonio import DataError

_ESCAPES = {"n": "\n", "t": "\t", "'": "'", '"': '"', "\\": "\\", "@": "@", "?": "?"}


def unescaped(raw: str) -> str:
    """Android resource text as shown: outer quotes dropped, \\uXXXX and \\' resolved."""
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        raw = raw[1:-1]
    return re.sub(
        r"\\(u[0-9a-fA-F]{4}|.)",
        lambda match: (
            chr(int(match[1][1:], 16)) if match[1][0] == "u" else _ESCAPES.get(match[1], match[1])
        ),
        raw,
    )


def formatted(template: str, args: tuple[object, ...]) -> str:
    """Fill Android's positional `%1$s` and `%1$d` placeholders."""

    def fill(match: re.Match[str]) -> str:
        index = int(match[1]) - 1
        if index >= len(args):
            raise DataError(f"Missing argument {match[1]} for {template!r}")
        return str(args[index])

    return re.sub(r"%(\d+)\$[sd]", fill, template)


@dataclass(frozen=True)
class AppStrings:
    app: AppProfile
    strings: dict[str, str]
    plurals: dict[str, dict[str, str]] = field(default_factory=dict)

    @classmethod
    def load(cls, app: AppProfile, build_type: str | None = None) -> Self:
        """The app's strings; with a build type, its own strings win, as Android merges them."""
        folders = [app.folder]
        if build_type is not None:
            folders.append(app.folder.with_name(app.flavor + build_type.capitalize()))
        strings: dict[str, str] = {}
        plurals: dict[str, dict[str, str]] = {}
        for folder in folders:
            path = folder / "res/values/strings.xml"
            if folder != app.folder and not path.is_file():
                continue
            try:
                root = ElementTree.parse(path).getroot()
            except (OSError, ElementTree.ParseError) as error:
                raise DataError(f"{path}: invalid Android strings") from error
            for item in root.findall("string"):
                strings[item.get("name", "")] = unescaped(item.text or "")
            for plural in root.findall("plurals"):
                plurals[plural.get("name", "")] = {
                    item.get("quantity", ""): unescaped(item.text or "")
                    for item in plural.findall("item")
                }
        return cls(app, strings, plurals)

    def has(self, name: str) -> bool:
        return name in self.strings

    def text(self, name: str, *args: object) -> str:
        """The string called `name`, as shown on screen with these arguments."""
        try:
            return formatted(self.strings[name], args)
        except KeyError:
            raise DataError(f"{self.app.name} has no string {name!r}") from None

    def quantity(self, name: str, count: int, *args: object) -> str:
        """The plural called `name` for `count`, as shown on screen with these arguments.

        Only the quantities the apps' small counts need: French says « 0 point », as CLDR's
        `one`, while Dutch and English say « 0 punten » and « 0 points ».
        """
        try:
            items = self.plurals[name]
        except KeyError:
            raise DataError(f"{self.app.name} has no plural {name!r}") from None
        one = count == 1 or (count == 0 and self.app.language == "fr")
        return formatted(items["one" if one else "other"], args)

    def pattern(self, name: str, *groups: str) -> re.Pattern[str]:
        """A regex for the string called `name`, with each placeholder replaced by its group."""
        try:
            template = self.strings[name]
        except KeyError:
            raise DataError(f"{self.app.name} has no string {name!r}") from None
        parts = re.split(r"%(\d+)\$[sd]", template)
        pattern = re.escape(parts[0])
        for index, literal in zip(parts[1::2], parts[2::2], strict=True):
            pattern += groups[int(index) - 1] + re.escape(literal)
        return re.compile(pattern)
