---
status: accepted
---

# One Android project, one flavor per app

AppForKids is meant to build several apps (Petits Pas, Kleine Stapjes, Little Steps and apps
other people make) that share one engine. Each app has its own language, grades, games and
read-aloud clips.

Keep one Android project. Build each app as a product flavor generated from the registry, named
after its app ID in camelCase. Put everything specific to an app in its flavor folder,
`app/src/<flavor>/`: all on-screen text in `res/values/strings.xml`, and its games, audio,
classification vocabularies and starter approvals. `app/src/main/` keeps the shared code, layouts,
clay art ([ADR 0006](0006-shared-clay-art.md)) and symbols, and no text a child or parent reads.
Gradle builds an app only when its folder exists. Scripts read an app's application ID, flavor
and folder from `scripts/app_registry.py`, not from constants.

Rejected: one project per app (the engine would fork), and runtime language switching in one APK
(each app has its own identity, grades and catalogue, and a family installs only one).

## Consequences

- Adding an app is a registry entry and a folder, with no Java change. Gradle packages approved
  releases only for apps listed in `releasePackagedApps`, which `release.py` supports. See
  [Add an app](../add-an-app.md).
- Every app must translate every string; a missing one fails the tests rather than showing French.
- Petits Pas keeps its application ID, so family tablets update in place.
- Release, preview and read-aloud tooling still assume Petits Pas until issues #144–#152 extend
  them.
