# Add an app

An app is one registry entry plus one flavor folder. The shared engine, clay art, symbols, looks
and game mechanics come for free. See [ADR 0008](adr/0008-one-flavor-per-app.md) for why.

## 1. Register it

Add an entry to [`config/apps.json`](../config/apps.json) with a lower-case hyphenated `id`, a
display `name`, an `applicationId` no other app uses, its `locale` (`ll-CC`), `schoolSystem`,
`grades` and `draftGrades` (a subset of `grades`; empty until drafting is ready). Add an enabled
route for the app's own language. Check it:

```sh
uv run --locked python scripts/app_registry.py get my-app flavor
```

That prints the flavor name: the app ID in camelCase (`my-app` → `myApp`).

## 2. Create the flavor folder

Gradle builds an app only once `app/src/<flavor>/` exists:

```text
app/src/myApp/
├── res/values/strings.xml        # every string Petits Pas defines, translated
├── assets/games/catalogue.json   # the games to bundle (may start empty: {"games": []})
├── assets/audio/manifest.json    # read-aloud clips; with none: {"required": {}, "clips": {}}
└── assets/classification-v1.json # the subject/topic vocabulary
app/src/myAppDebug/
└── res/values/strings.xml        # app_name only: the preview's name, e.g. "My App · Preview"
```

`strings.xml` must define every name in
[`app/src/petitsPas/res/values/strings.xml`](../app/src/petitsPas/res/values/strings.xml),
including the plurals: the shared engine has no fallback text, and
`tests/test_app_registry.py` fails if a name is missing or if text is put in a shared folder
(`main`, `debug`, `release`, `coverage`), where it would leak into every app. Keep the language's own typography
(spaces before punctuation, quotation marks, elision) in the strings, not in Java.

## 3. Build and test

```sh
./gradlew :app:assembleMyAppDebug :app:lintMyAppDebug
```

The JVM unit and screenshot tests run only for the apps in `jvmTestedApps` in `app/build.gradle`:
they drive the Petits Pas screens in French. Add the app there once it has its own tests and
goldens.

## 4. Take worksheet drafts

An app accepts drafts for the grades in its `draftGrades`. Before listing any, give its language
what drafting and review need ([Kleine Stapjes](../app/src/kleineStapjes/) is the worked example):

- `vocabulary-digests.json` in the flavor folder, with the SHA-256 of each
  `classification-v<n>.json`. Name the app's own language subject `language`, with the language's
  name as its label.
- The language's entry in `scripts/languages.py`: the names a parent may give it, its typography
  check if it has rules a reader cannot see, and, before recording read-aloud clips, a
  `SpeechLanguage` adapter from `scripts/speech_language.py` for the app's locale.
- A language review skill and level guidance, and a row for the app in the
  [worksheet skill](../.agents/skills/worksheet-to-game/SKILL.md)'s table.

## What is still Petits Pas-only

These tools read the Petits Pas profile today and refuse or ignore other apps. Each has an issue:

| Tool                           | Limitation                                                               | Issues     |
| ------------------------------ | ------------------------------------------------------------------------ | ---------- |
| `scripts/preview-worksheet.sh` | Drafts for an app without a typography check skip that check             | #148, #152 |
| `scripts/release.py`           | Only Petits Pas ships release configuration and approved starters so far | #147, #150 |
| `scripts/read_aloud.py`        | Speaks French and Flemish Dutch; an app needs a `SpeechLanguage` adapter | #148       |
| Language review skill          | Belgian French and Flemish Dutch                                         | #148, #149 |
| Coverage gate                  | Measured on Petits Pas                                                   | —          |
| JVM unit and screenshot tests  | Drive the Petits Pas screens in French, with one set of goldens          | —          |

Until those land, a new app can be built, tested and installed as a preview, but not released
through `release.py`. Its build bundles its games and vocabularies as checked in, without the
approval checks; once the app has a starter catalogue, starter approvals and a `vocabulary-digests.json` in its flavor folder, add its ID to `releasePackagedApps` in
`app/build.gradle`. CI builds and tests only Petits Pas's APKs and runs `verifyRoborazzi*` for the
apps in `jvmTestedApps`; `lint*` covers every flavor.
