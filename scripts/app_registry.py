#!/usr/bin/env python3
"""Validate the shared app registry and generate an Android app profile."""

import argparse
import json
import re
from pathlib import Path
from typing import Any

REGISTRY = Path(__file__).resolve().parents[1] / "config/apps.json"


def load_registry(path: Path = REGISTRY) -> dict[str, Any]:
    def unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"Duplicate registry field: {key}")
            result[key] = value
        return result

    data: Any = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or set(data) != {"apps", "routes"}:
        raise ValueError("Registry must contain apps and routes")
    apps, routes = data["apps"], data["routes"]
    if not isinstance(apps, list) or not apps or not isinstance(routes, list):
        raise ValueError("Registry needs apps and routes lists")
    ids: set[str] = set()
    packages: set[str] = set()
    locales: dict[str, str] = {}
    for app in apps:
        if not isinstance(app, dict) or set(app) != {
            "id",
            "name",
            "applicationId",
            "locale",
            "schoolSystem",
            "grades",
            "draftGrades",
        }:
            raise ValueError("Invalid app profile fields")
        for key in ("id", "name", "applicationId", "locale", "schoolSystem"):
            if not isinstance(app[key], str) or not app[key].strip():
                raise ValueError(f"Invalid app {key}")
        app_id, package, locale = app["id"], app["applicationId"], app["locale"]
        if not re.fullmatch(r"[a-z]+(?:-[a-z]+)*", app_id):
            raise ValueError(f"Invalid app id: {app_id}")
        if not re.fullmatch(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+", package):
            raise ValueError(f"Invalid application ID: {package}")
        if not re.fullmatch(r"[a-z]{2}-[A-Z]{2}", locale):
            raise ValueError(f"Invalid locale: {locale}")
        grades = app["grades"]
        if (
            not isinstance(grades, list)
            or not grades
            or any(not isinstance(grade, str) or not grade.strip() for grade in grades)
            or len(set(grades)) != len(grades)
        ):
            raise ValueError(f"Invalid grades for {app_id}")
        draft_grades = app["draftGrades"]
        if (
            not isinstance(draft_grades, list)
            or any(not isinstance(grade, str) or grade not in grades for grade in draft_grades)
            or len(set(draft_grades)) != len(draft_grades)
        ):
            raise ValueError(f"Invalid draft grades for {app_id}")
        if app_id in ids or package in packages:
            raise ValueError("Duplicate app id or application ID")
        ids.add(app_id)
        packages.add(package)
        locales[app_id] = locale
    route_apps: set[str] = set()
    route_pairs: set[tuple[str, str]] = set()
    for route in routes:
        if not isinstance(route, dict) or set(route) != {
            "sourceLanguage",
            "app",
            "enabled",
            "requiresAdaptation",
            "reviewRequirements",
        }:
            raise ValueError("Invalid route fields")
        app_id, language = route["app"], route["sourceLanguage"]
        if not isinstance(app_id, str) or app_id not in locales:
            raise ValueError("Unknown route app")
        if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2}", language):
            raise ValueError("Invalid route language")
        if (app_id, language) in route_pairs:
            raise ValueError("Duplicate route")
        route_pairs.add((app_id, language))
        if not isinstance(route["enabled"], bool) or not isinstance(
            route["requiresAdaptation"], bool
        ):
            raise ValueError("Routes must explicitly set enabled and requiresAdaptation")
        requirements = route["reviewRequirements"]
        if (
            not isinstance(requirements, list)
            or not requirements
            or any(not isinstance(item, str) or not item.strip() for item in requirements)
            or len(set(requirements)) != len(requirements)
        ):
            raise ValueError("Invalid route review requirements")
        if language != locales[app_id][:2] and not route["requiresAdaptation"]:
            raise ValueError("Cross-language routes must require explicit adaptation")
        if language == locales[app_id][:2] and route["enabled"]:
            route_apps.add(app_id)
    if route_apps != ids:
        raise ValueError("Every app needs a route")
    french = next((app for app in apps if app["id"] == "petits-pas"), None)
    if french is None or any(
        french[key] != value
        for key, value in {
            "applicationId": "be.hershalpandya.appforkids",
            "locale": "fr-BE",
            "schoolSystem": "fwb",
        }.items()
    ):
        raise ValueError("Petits Pas must retain its application ID, locale and school system")
    return data


def generate(app_id: str, output: Path, registry: Path = REGISTRY) -> None:
    data = load_registry(registry)
    app = next((item for item in data["apps"] if item["id"] == app_id), None)
    if app is None:
        raise ValueError(f"Unknown app: {app_id}")

    # JSON string quoting is valid for Java string literals for these Unicode values.
    def quoted(value: str) -> str:
        return json.dumps(value, ensure_ascii=True)

    grades = ", ".join(quoted(grade) for grade in app["grades"])
    source = f"""package be.hershalpandya.appforkids;

/** Generated from the validated app registry. */
final class AppProfile {{
  static final String ID = {quoted(app["id"])};
  static final String APPLICATION_ID = {quoted(app["applicationId"])};
  static final String LOCALE = {quoted(app["locale"])};
  static final String SCHOOL_SYSTEM = {quoted(app["schoolSystem"])};
  static final String[] GRADES = {{{grades}}};

  private AppProfile() {{}}
}}
"""
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(source, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("app")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    generate(args.app, args.output)


if __name__ == "__main__":
    main()
