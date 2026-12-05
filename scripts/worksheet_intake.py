#!/usr/bin/env python3
"""Resolve a new worksheet request against the validated app and route registry."""

import json
import re
import sys
from pathlib import Path
from typing import Any

from app_registry import REGISTRY, AppProfile, Route, load_registry, strict_json

# Source language, rather than the regional locale used by the target app.
LANGUAGE_NAMES = {
    "fr": "fr",
    "french": "fr",
    "français": "fr",
    "francais": "fr",
    "nl": "nl",
    "dutch": "nl",
    "nederlands": "nl",
    "néerlandais": "nl",
    "neerlandais": "nl",
    "vlaams": "nl",
    "flemish": "nl",
    "en": "en",
    "english": "en",
    "anglais": "en",
}
FIELDS = {"sourceLanguage", "targetApp", "grade", "learningGoal", "adaptationRequested"}
CROSS_LANGUAGE_MESSAGE = (
    "This source language cannot be used for this app. A worksheet or lesson brief in "
    "the target app's language can start an independent game."
)


def resolve_intake(request: object, registry: Path = REGISTRY) -> dict[str, Any]:
    """Return a resolved route or field-level issues; no draft is created here."""
    apps = load_registry(registry)
    issues: list[dict[str, Any]] = []

    def issue(field: str, code: str, message: str, options: list[str] | None = None) -> None:
        issues.append({"field": field, "code": code, "message": message, "options": options or []})

    if not isinstance(request, dict):
        issue("intake", "invalid", "Provide an intake object.")
        return {"ok": False, "issues": issues}
    unknown = {str(key) for key in request if key not in FIELDS}
    if unknown:
        issue(
            "intake", "unknown_fields", "Unrecognized intake fields: " + ", ".join(sorted(unknown))
        )

    def field(name: str, options: list[str]) -> str | None:
        value = request.get(name)
        if value is None or (isinstance(value, str) and not value.strip()):
            issue(name, "missing", f"Provide {name}.", options)
            return None
        if not isinstance(value, str):
            issue(name, "invalid", f"Provide one clear {name}.", options)
            return None
        return value.strip()

    available_apps = [app.name for app in apps.drafting_apps()]
    target_text = field("targetApp", available_apps)
    app: AppProfile | None = None
    if target_text is not None:
        matches = apps.find_apps(target_text)
        if len(matches) != 1:
            issue("targetApp", "invalid_or_ambiguous", "Select one registered app.", available_apps)
        else:
            app = matches[0]
            if not app.draft_grades:
                issue(
                    "targetApp",
                    "unavailable",
                    "Drafts are not yet available for this app.",
                    available_apps,
                )

    source_options = sorted({route.source_language for route in apps.enabled_routes()})
    source_text = field("sourceLanguage", source_options)
    source = None if source_text is None else source_language(source_text)
    if source_text is not None and source is None:
        issue(
            "sourceLanguage",
            "invalid_or_ambiguous",
            "Select one source language.",
            source_options,
        )

    grade_options = (
        list(app.draft_grades)
        if app is not None
        else sorted({grade for item in apps.apps for grade in item.draft_grades})
    )
    grade_text = field("grade", grade_options)
    grade = None
    if grade_text is not None and (app is None or app.draft_grades):
        same = [value for value in grade_options if value.casefold() == grade_text.casefold()]
        if len(same) != 1:
            issue(
                "grade",
                "invalid_or_ambiguous",
                "Select an available grade for this app.",
                grade_options,
            )
        else:
            grade = same[0]

    goal = field("learningGoal", [])
    adaptation = request.get("adaptationRequested", False)
    if not isinstance(adaptation, bool):
        issue(
            "adaptationRequested",
            "invalid",
            "Specify whether an adaptation was explicitly requested.",
        )
        adaptation = False

    route: Route | None = None
    if app is not None and source is not None:
        route = apps.route(app.id, source)
        if route is None or not route.enabled:
            issue(
                "sourceLanguage",
                "unsupported_route",
                CROSS_LANGUAGE_MESSAGE,
                [r.source_language for r in apps.enabled_routes(app.id)],
            )
        elif route.requires_adaptation and not adaptation:
            issue(
                "adaptationRequested",
                "required",
                "This route requires an explicit adaptation request.",
            )

    if issues:
        return {"ok": False, "issues": issues}
    if app is None or route is None or grade is None or goal is None or source is None:
        raise RuntimeError("Intake validation did not resolve every field")
    return {
        "ok": True,
        "intake": {
            "sourceLanguage": source,
            "targetApp": app.id,
            "grade": grade,
            "learningGoal": goal,
            "adaptationRequested": adaptation,
        },
        "profile": app.to_json(),
        "grade": grade,
        "route": route.to_json(),
        "reviewRequirements": list(route.review_requirements),
    }


def source_language(text: str) -> str | None:
    """A two-letter source language from a name, code or regional locale, if unambiguous."""
    key = text.casefold().replace("_", "-")
    if key in LANGUAGE_NAMES:
        return LANGUAGE_NAMES[key]
    if re.fullmatch(r"[a-z]{2}(?:-[a-z]{2})?", key):
        return key[:2]
    return None


def main() -> int:
    try:
        request = strict_json(sys.stdin.read(), "intake")
        result = resolve_intake(request)
    except (ValueError, OSError) as error:
        result = {
            "ok": False,
            "issues": [
                {"field": "intake", "code": "invalid_input", "message": str(error), "options": []}
            ],
        }
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
