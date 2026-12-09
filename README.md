# WorksheetPlay

<p align="center">
  <img src="docs/images/worksheetplay-logo.png" alt="WorksheetPlay logo: a clay snail crawling over the word WorksheetPlay" width="600">
</p>

WorksheetPlay (formerly AppForKids) is a framework for making small, offline learning apps for young children from their
school worksheets. One Android project holds the shared game engine (mechanics, looks, clay art,
symbols, scoring and parent screens) and builds one app per entry in the
[app registry](config/apps.json). Each app brings its own language, school grades, text, games and
read-aloud clips.

WorksheetPlay is free to use, modify and share under the [MIT License](LICENSE), with
[separate terms for some bundled assets](docs/third-party-notices.md). Use it as-is and
at your own risk. You are responsible for the builds you make and distribute. Support
is optional. The license's warranty disclaimer and limits on maintainer liability
apply to the extent permitted by law.

## Start here

Open `docs/setup-wizard.html` in your browser from a downloaded or cloned copy.
The wizard asks for a few settings and gives you prompts and commands to copy.
You can also follow these steps directly.

1. Get [your own copy on GitHub](https://github.com/hershalpandya/WorksheetPlay). Use
   **Fork** if you want to keep your changes on GitHub, then use **Code** to copy the
   address and clone it to your computer. A clone is a local copy. You can also use
   **Code → Download ZIP** and unzip it if you just want to try the app.
2. Install Python 3.14 or newer, JDK 17 and Android Studio. Follow the
   [macOS or Windows setup](docs/customize-your-own-app.md#set-up-macos-or-windows) to install the
   Android tools and start an emulator, which is a virtual tablet on your computer.
3. Open the WorksheetPlay folder as a project in your coding assistant. Ask it to run
   the bundled app on your emulator:

   > Build the Petits Pas preview with `./gradlew :app:assemblePetitsPasDebug`
   > on macOS or `.\gradlew.bat :app:assemblePetitsPasDebug` on Windows.
   > Install the preview APK from `app/build/outputs/apk/petitsPas/debug/` on my
   > running Android emulator and open it. Use the emulator's serial from
   > `adb devices`. Tell me how to find « Les étoiles à compter » in P1.
   > Set up your command environment with JDK 17 and the Android SDK, including
   > its platform-tools folder. Ask me for either installation path if you
   > cannot find it.

4. Follow [Customize your own app](docs/customize-your-own-app.md) for copy-and-paste
   prompts that set up a separate app, preview a small change and check it with the
   invented worksheet sample. Then [create your own signing key](docs/customize-your-own-app.md#create-your-own-signing-key)
   and try installing and updating your signed APK.
5. To generate game pictures or read-aloud clips later, see
   [Set up a Gemini API key](docs/customize-your-own-app.md#set-up-a-gemini-api-key).

| App            | Language                 | School system                        | Status                      |
| -------------- | ------------------------ | ------------------------------------ | --------------------------- |
| **Petits Pas** | Belgian French (`fr-BE`) | Fédération Wallonie-Bruxelles, P1–P6 | Shipped: 14 games           |
| Kleine Stapjes | Flemish Dutch (`nl-BE`)  | Flanders, Leerjaar 1–6               | Worksheet preview available |
| Little Steps   | Indian English (`en-IN`) | CBSE, Class 1–5                      | Worksheet preview available |

Terms such as _app_, _flavor_, _draft_, _revision_ and _catalogue_ are defined in the
[glossary](GLOSSARY.md).

## Where things live

```text
config/apps.json          # registry: every app's identity, grades and worksheet routes
app/src/main/             # shared engine: Java code, layouts, clay art, symbols (no text)
app/src/petitsPas/        # Petits Pas: everything that is specific to one app
├── res/values/strings.xml    # all of its on-screen text
├── assets/games/             # its games and catalogue.json
├── assets/audio/             # its read-aloud clips
├── assets/classification-v*.json  # its approved subject/topic vocabularies
└── starter-approvals.json    # approvals for the games bundled with a fresh install
app/src/petitsPasDebug/   # the preview's name, "Petits Pas · Aperçu"
scripts/                  # drafting, preview, release and read-aloud tools
```

Gradle builds an app for every registry entry whose `app/src/<flavor>/` folder exists; the flavor
is the app ID in camelCase (`petits-pas` → `petitsPas`). Each app is installed under its own
application ID, and the `debug` (preview) and `coverage` build types add a suffix to it. Petits Pas
keeps its original application ID, so family tablets update in place. See
[ADR 0008](docs/adr/0008-one-flavor-per-app.md).

## Make your own app

Follow [Add an app](docs/add-an-app.md): add a registry entry, create the flavor folder with a full
`strings.xml` and a catalogue, and build. The guide lists which tools already work for any app and
which still need work for a new one.

## Add a game or install Petits Pas

Start with the [parent guide](docs/parent-handoff.md) to set up your computer, preview and approve a
game, and build and install a signed APK. It includes a practice run with a
[two-page synthetic worksheet](docs/samples/parent-handoff/review.md).

## Authoring and testing reference

- [P1 counting workflow](docs/p1-worksheet-preview.md) and [P3 matching workflow](docs/p3-worksheet-preview.md) for game definitions and sample prompts.
- [Game mechanics extension guide](docs/game-mechanics.md) for the portable format and how to add an interaction.
- [GitHub Actions](docs/parent-handoff.md#find-ci-results-and-diagnostic-files) for the tested starter and update APKs and failure diagnostics.

## Development quality checks

Use [uv](https://docs.astral.sh/uv/), JDK 17, Android SDK 35, and Node.js 20.17 or newer. Install the local quality tools and Git hook in a normal checkout:

```bash
uv sync
npm ci
```

`uv sync` creates `.venv` with the Python version in `.python-version` (3.14, as in CI) and the tools pinned in `uv.lock`, downloading a standalone Python on first use. The npm scripts and the hook call `uv run --locked`, so no venv needs activating, in any shell or worktree. Change a tool version in `pyproject.toml`, then run `uv lock`. The release tool itself needs only the standard library, so `python3 scripts/release.py` works with any Python 3.14 or newer.

`npm ci` activates Husky by setting Git's `core.hooksPath`. In a repository with multiple worktrees that setting may be shared; coordinate it with any existing hooks. The pre-commit hook checks staged formatting, Python lint and strict types, Java formatting, shuffled Python tests with a 70% release-tool line-coverage threshold, and Android debug/release lint. It requires the SDK and `JAVA_HOME`/`ANDROID_HOME` described in the [parent guide](docs/parent-handoff.md). The Java formatter downloads a pinned, checksum-verified release on first use; set `GOOGLE_JAVA_FORMAT_JAR` to a previously downloaded copy for offline use.

To run the same checks without committing:

```bash
npm run lint:python
npm run lint:java
npm run typecheck
npm test
npm run lint:android
```

The Python coverage gate covers the production release tool; the other Python files drive tests. Android lint treats new warnings as errors; existing findings are tracked in [the lint baseline](app/lint-baseline.xml). Android line coverage is enforced on pushes to `main`, on nightly runs and via manual workflow dispatch. The pull request gate runs change-scope, quality, Grype and JVM screenshot checks, with screenshots skipped for prose-only changes. For coverage, the `app-coverage` job installs the JaCoCo-instrumented `coverage` build (`be.hershalpandya.appforkids.coverage`, debug-signed, never for family devices), runs the installed-app suites in a shuffled order seeded by the run number, and fails below 70% of app lines. To replay it on a disposable, rooted, offline emulator — never a device with family data:

```bash
APPFORKIDS_TEST_STARTERS=1 ./gradlew :app:assemblePetitsPasCoverage
adb install -r app/build/outputs/apk/petitsPas/coverage/app-petitsPas-coverage.apk
APPFORKIDS_PACKAGE=be.hershalpandya.appforkids.coverage APPFORKIDS_COVERAGE_DIR=build/app-coverage python3 scripts/installed_suites.py --seed 11 build/app-coverage-reports
./gradlew :app:appCoverageReport :app:appCoverageVerification -PappforkidsCoverageData=build/app-coverage
```

See [quality practices](docs/quality-practices.md) for the reasoning behind each check.
