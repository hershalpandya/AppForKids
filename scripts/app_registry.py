#!/usr/bin/env python3
"""Validate the shared app registry and generate an Android app profile.

`load_registry` is the only reader of `config/apps.json`. It returns a `Registry` whose
`AppProfile` and `Route` values are already validated, so callers ask it questions (which app
is this, which grades does it accept, which route serves this language) instead of walking the
JSON themselves.
"""

import argparse
import functools
import json
import os
import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
REGISTRY = REPO / "config/apps.json"
# Each app's own text and content live in its Android flavor folder, app/src/<flavor>/.
APP_SOURCES = REPO / "app/src"

# The shipped app. Its identity is fixed: changing it would break in-place family updates.
PETITS_PAS = "petits-pas"
PETITS_PAS_IDENTITY = {
    "applicationId": "be.hershalpandya.appforkids",
    "locale": "fr-BE",
    "schoolSystem": "fwb",
}

APP_FIELDS = (
    "id",
    "name",
    "applicationId",
    "locale",
    "schoolSystem",
    "grades",
    "draftGrades",
)
ROUTE_FIELDS = ("sourceLanguage", "app", "enabled", "requiresAdaptation", "reviewRequirements")


def strict_json(text: str, what: str = "registry") -> Any:
    """Parse JSON, refusing a repeated field rather than silently keeping the last one."""

    def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate {what} field: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_fields)


def name_key(text: str) -> str:
    """Compare app names ignoring case, spaces, hyphens and underscores."""
    return re.sub(r"[\s_-]+", "", text.casefold())


@dataclass(frozen=True)
class AppProfile:
    id: str
    name: str
    application_id: str
    locale: str
    school_system: str
    grades: tuple[str, ...]
    draft_grades: tuple[str, ...]

    @property
    def language(self) -> str:
        return self.locale[:2]

    @property
    def flavor(self) -> str:
        """The Android product flavor: the app ID in camelCase (petits-pas -> petitsPas)."""
        first, *rest = self.id.split("-")
        return first + "".join(part.capitalize() for part in rest)

    @property
    def gradle_name(self) -> str:
        """The flavor as Gradle task and variant names spell it (PetitsPas)."""
        return self.flavor[0].upper() + self.flavor[1:]

    def gradle_variant(self, build_type: str) -> str:
        """The variant name for a build type, as in :app:assemble<variant> (PetitsPasRelease)."""
        return self.gradle_name + build_type.capitalize()

    def apk(self, build_dir: Path, build_type: str) -> Path:
        """Where Gradle writes this app's APK for a build type under build_dir."""
        return (
            build_dir
            / "outputs/apk"
            / self.flavor
            / build_type
            / (f"app-{self.flavor}-{build_type}.apk")
        )

    @property
    def folder(self) -> Path:
        """The app's own source folder: strings, games, read-aloud clips and vocabulary."""
        return APP_SOURCES / self.flavor

    @property
    def assets(self) -> Path:
        return self.folder / "assets"

    @property
    def preview_application_id(self) -> str:
        return self.application_id + ".preview"

    @property
    def legacy_approvals(self) -> bool:
        """Petits Pas approved games before apps had identity: its untagged receipts sit at the
        root of the approval store, and its tests may swap in the starter fixtures."""
        return self.id == PETITS_PAS

    def is_named(self, text: str) -> bool:
        return name_key(text) in (name_key(self.id), name_key(self.name))

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "applicationId": self.application_id,
            "locale": self.locale,
            "schoolSystem": self.school_system,
            "grades": list(self.grades),
            "draftGrades": list(self.draft_grades),
        }


@dataclass(frozen=True)
class Route:
    source_language: str
    app: str
    enabled: bool
    requires_adaptation: bool
    review_requirements: tuple[str, ...]

    def to_json(self) -> dict[str, Any]:
        return {
            "sourceLanguage": self.source_language,
            "app": self.app,
            "enabled": self.enabled,
            "requiresAdaptation": self.requires_adaptation,
            "reviewRequirements": list(self.review_requirements),
        }


@dataclass(frozen=True)
class Registry:
    apps: tuple[AppProfile, ...]
    routes: tuple[Route, ...]

    def app(self, app_id: str) -> AppProfile:
        for app in self.apps:
            if app.id == app_id:
                return app
        raise ValueError(f"Unknown app: {app_id}")

    def find_apps(self, text: str) -> list[AppProfile]:
        return [app for app in self.apps if app.is_named(text)]

    def drafting_apps(self) -> list[AppProfile]:
        return [app for app in self.apps if app.draft_grades]

    def route(self, app_id: str, source_language: str) -> Route | None:
        for route in self.routes:
            if route.app == app_id and route.source_language == source_language:
                return route
        return None

    def enabled_routes(self, app_id: str | None = None) -> list[Route]:
        return [r for r in self.routes if r.enabled and app_id in (None, r.app)]


def _unique_texts(value: object, what: str, *, nonempty: bool) -> tuple[str, ...]:
    if (
        not isinstance(value, list)
        or (nonempty and not value)
        or any(not isinstance(item, str) or not item.strip() for item in value)
        or len(set(value)) != len(value)
    ):
        raise ValueError(f"Invalid {what}")
    return tuple(value)


def _exact_fields(value: object, names: Iterable[str], what: str) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != set(names):
        raise ValueError(f"Invalid {what} fields")
    return value


def _parse_app(value: object) -> AppProfile:
    raw = _exact_fields(value, APP_FIELDS, "app profile")
    for key in ("id", "name", "applicationId", "locale", "schoolSystem"):
        if not isinstance(raw[key], str) or not raw[key].strip():
            raise ValueError(f"Invalid app {key}")
    app_id, package, locale = raw["id"], raw["applicationId"], raw["locale"]
    if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", app_id):
        raise ValueError(f"Invalid app id: {app_id}")
    if not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+", package):
        raise ValueError(f"Invalid application ID: {package}")
    if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", locale):
        raise ValueError(f"Invalid locale: {locale}")
    grades = _unique_texts(raw["grades"], f"grades for {app_id}", nonempty=True)
    draft_grades = _unique_texts(raw["draftGrades"], f"draft grades for {app_id}", nonempty=False)
    if not set(draft_grades) <= set(grades):
        raise ValueError(f"Invalid draft grades for {app_id}")
    return AppProfile(
        app_id, raw["name"], package, locale, raw["schoolSystem"], grades, draft_grades
    )


def _parse_route(value: object, apps: dict[str, AppProfile]) -> Route:
    raw = _exact_fields(value, ROUTE_FIELDS, "route")
    app_id, language = raw["app"], raw["sourceLanguage"]
    if not isinstance(app_id, str) or app_id not in apps:
        raise ValueError("Unknown route app")
    if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2}", language):
        raise ValueError("Invalid route language")
    if not isinstance(raw["enabled"], bool) or not isinstance(raw["requiresAdaptation"], bool):
        raise ValueError("Routes must explicitly set enabled and requiresAdaptation")
    requirements = _unique_texts(
        raw["reviewRequirements"], "route review requirements", nonempty=True
    )
    route = Route(language, app_id, raw["enabled"], raw["requiresAdaptation"], requirements)
    if language != apps[app_id].language and not route.requires_adaptation:
        raise ValueError("Cross-language routes must require explicit adaptation")
    return route


def load_registry(path: Path = REGISTRY) -> Registry:
    data = strict_json(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or set(data) != {"apps", "routes"}:
        raise ValueError("Registry must contain apps and routes")
    if (
        not isinstance(data["apps"], list)
        or not data["apps"]
        or not isinstance(data["routes"], list)
    ):
        raise ValueError("Registry needs apps and routes lists")
    apps: dict[str, AppProfile] = {}
    for app in map(_parse_app, data["apps"]):
        if app.id in apps or any(a.application_id == app.application_id for a in apps.values()):
            raise ValueError("Duplicate app id or application ID")
        apps[app.id] = app
    routes: list[Route] = []
    for route in (_parse_route(item, apps) for item in data["routes"]):
        if any((r.app, r.source_language) == (route.app, route.source_language) for r in routes):
            raise ValueError("Duplicate route")
        routes.append(route)
    native = {r.app for r in routes if r.enabled and r.source_language == apps[r.app].language}
    if native != set(apps):
        raise ValueError("Every app needs a route")
    petits_pas = apps.get(PETITS_PAS)
    if petits_pas is None or any(
        petits_pas.to_json()[key] != value for key, value in PETITS_PAS_IDENTITY.items()
    ):
        raise ValueError("Petits Pas must retain its application ID, locale and school system")
    return Registry(tuple(apps.values()), tuple(routes))


@functools.cache
def registry() -> Registry:
    """The checked-in registry, read once per process."""
    return load_registry()


def app_of(data: Any) -> str:
    """The app that games, receipts and selections belong to. Data written before apps had
    identity, with no "app" field, belongs to Petits Pas."""
    return data.get("app", PETITS_PAS) if isinstance(data, dict) else PETITS_PAS


def default_app_id() -> str:
    """The app a tool works on when no --app is given: APPFORKIDS_APP, else Petits Pas."""
    return os.environ.get("APPFORKIDS_APP", PETITS_PAS)


def java_profile(app: AppProfile) -> str:
    # JSON string quoting is valid for Java string literals for these Unicode values.
    def quoted(value: str) -> str:
        return json.dumps(value, ensure_ascii=True)

    grades = ", ".join(quoted(grade) for grade in app.grades)
    return f"""package be.hershalpandya.appforkids;

import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Generated from the validated app registry. */
final class AppProfile {{
  static final String ID = {quoted(app.id)};
  static final String APPLICATION_ID = {quoted(app.application_id)};
  static final String LOCALE = {quoted(app.locale)};
  static final String SCHOOL_SYSTEM = {quoted(app.school_system)};

  /** The school system's grades, in catalogue order. */
  static final List<String> GRADES = Collections.unmodifiableList(Arrays.asList({grades}));

  private AppProfile() {{}}
}}
"""


def generate(app_id: str, output: Path, registry_path: Path = REGISTRY) -> None:
    source = java_profile(load_registry(registry_path).app(app_id))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(source, encoding="utf-8")


FIELDS: dict[str, Callable[[AppProfile], str]] = {
    "applicationId": lambda app: app.application_id,
    "previewApplicationId": lambda app: app.preview_application_id,
    "flavor": lambda app: app.flavor,
    "gradleName": lambda app: app.gradle_name,
    "folder": lambda app: str(app.folder),
    "locale": lambda app: app.locale,
    "name": lambda app: app.name,
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate_command = commands.add_parser("generate", help="write the app's AppProfile.java")
    generate_command.add_argument("app")
    generate_command.add_argument("output", type=Path)
    get = commands.add_parser("get", help="print one field of an app's profile")
    get.add_argument("app")
    get.add_argument("field", choices=sorted(FIELDS))
    args = parser.parse_args()
    if args.command == "generate":
        generate(args.app, args.output)
    else:
        print(FIELDS[args.field](registry().app(args.app)))


if __name__ == "__main__":
    main()
