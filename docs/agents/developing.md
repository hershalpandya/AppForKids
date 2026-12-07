# Developing Petits Pas as an agent

Gotchas the README and config don't state. For toolchain versions, quality gates and the `coverage` build, read the [README](../../README.md) and [quality practices](../quality-practices.md).

## Branches and commits

- Cut branches from `origin/main` after `git fetch`. Local `main` is often checked out in another worktree and stale.
- Commit through the pre-commit hook, never `--no-verify`. If the hook can't run, fix the environment or ask the user.
- When every staged path is recognized prose (`README.md`, `SECURITY.md`, `AGENTS.md` or `docs/**/*.md`), `scripts/prose-only.sh` stops the hook after formatting, and pull requests skip JVM screenshot tests. Any other path, such as a sample, script or skill, runs the full hook: Python, Java format and typing, tests and Android lint. Both Android emulator jobs run on every push to `main`, nightly and on manual runs of **Android APK smoke test**. To validate emulator-affecting work before merge, run `gh workflow run android-apk.yml --ref <branch>`. The installed-app 70% line-coverage threshold runs in the `app-coverage` job. Keep prose and app changes in separate commits only when that matches how they should be reviewed, not to dodge checks.
- On the maintainer's Mac, the JDK 17 and SDK sit outside the shell profile:

  ```bash
  export JAVA_HOME="$HOME/.local/jdk/jdk-17.0.21.1+2/Contents/Home" ANDROID_HOME=/usr/local/share/android-commandlinetools ANDROID_SDK_ROOT=/usr/local/share/android-commandlinetools
  export PATH="$JAVA_HOME/bin:$ANDROID_HOME/platform-tools:$PATH"
  ```

  Pass `npm_config_cache="$TMPDIR/npm-cache"` to `npm ci` and the commit, because the global npm cache has root-owned files.

- The Mac's `python3` has none of the quality tools. Run `uv sync` once per worktree, then commit as usual: the hook runs them through `uv run --locked` with the locked Python 3.14. Run uv outside the Claude Code sandbox, the commit included: it downloads Python and packages on first use, and even `uv run` needs `~/.cache/uv`.

- In the Claude Code sandbox, `gh` fails TLS verification, and Gradle needs the network and the SDK outside the worktree. Run both outside the sandbox.
- A PR closes an issue (`Closes #n`) only when every acceptance item is done, physical checks included. Otherwise write `Part of #n` and comment on the issue with what remains.

## Layout changes

- Check a layout change with the [screenshot tests](../quality-practices.md#screenshot-tests). Look at the failing `_compare.png` files in `app/build/outputs/roborazzi/` (shrink them with `sips -Z 1000`). Re-record after an intended change and commit the new goldens in the same pull request.
- Iterate on the computer, then on the emulator. The `testing` skill lists what only the tablet can show, such as the Samsung keyboard, real touch and the cover sleep ([ADR 0003](../adr/0003-jvm-screenshot-tests.md#limits)), and when a tablet session is needed.
- The first run downloads Robolectric's SDK 35 and SDK 31 jars (about 200 MB each) into `~/.m2`. After that the whole suite takes under a minute.
- `sips` and Gradle can't write their temporary files inside the Claude Code sandbox, so run both outside it.

## Issues

Put each decision only the family can make as a numbered question in the issue: options, a recommendation, and the default if nobody replies. Everything an agent can run, including tablet checks, it runs itself. Then label the issue `ready-for-human` if a blocking question remains, or `ready-for-agent`.

## Agent gotchas

- `$TMPDIR` differs inside and outside the Claude Code sandbox. Write anything a later command
  needs, such as a review folder, under the session's scratchpad or the private folder instead.
- A default `coverage` APK includes the bundled game catalogue. To add privately approved games or
  newer approved revisions, pass
  `-PappforkidsReleaseSelection="$HOME/AppForKids-private/coverage-selection.json"` and list their
  `id@revision` selectors in that file.
- Signing a family APK needs the key password, which only the parent types. Write the
  `build_signed` call from the [parent handoff](../parent-handoff.md#build-the-family-apk) into a
  script and start it with the Terminal panel's `run_in_terminal`; the parent types the password
  there. The key's password is in Keychain Access under **AppForKids family APK signing**. Keep
  each signed APK in `~/AppForKids-private/apks/` and use the installed one as `--previous-apk`.

## Gemini calls

Before any Gemini call, follow the `gemini-calls` skill: it finds each model's limits and price,
and sets `--rpm`.

## The family tablet

The family's Samsung Galaxy Tab A7 (SM-T500, Android 12, landscape 2000×1200 at 240 dpi) is attached by USB with USB debugging on. Use it only when the `testing` skill calls for a tablet check.

- Set the tablet's media volume to 0 and verify it before every test, with `scripts/test-devices.sh tablet-mute`. If a check needs audible playback, ask the parent before turning up the volume. Restore the original volume after the session.
- `be.hershalpandya.appforkids` on it is the family-signed release and holds the children's real profiles. Leave it exactly as it is. Test with the `coverage` build (`be.hershalpandya.appforkids.coverage`), which installs alongside it, and use synthetic names.
- `scripts/smoke_test.py` runs on the tablet with `APPFORKIDS_PACKAGE=be.hershalpandya.appforkids.coverage` and airplane mode on (`adb shell cmd connectivity airplane-mode enable`). `review_regression.py` and `installed_suites.py` need `adb root`, so they run only on emulators and in CI.
- The Samsung keyboard is in **floating** mode and sits over the middle of the screen. Its mode buttons are disabled in number fields; switch modes from a text field's toolbar ("Fixed keyboard" / "Floating keyboard"), and only with the user's permission.
- The tablet sleeps when its magnetic cover closes (`dumpsys power` shows `mLastSleepReason=cover_close`), whatever the stay-awake setting. It also reports USB charging as AC power. If screens go blank mid-test, ask for the cover to be opened.
- `adb shell input text` types ASCII only, so use names like `Zoe`.
- Read screens with `uiautomator dump` (add `--windows` to include the keyboard). Shrink screenshots before viewing them: `sips -Z 1000`.
- Leave the tablet awake while charging (`svc power stayon true`), so it doesn't lock between test runs. If it is locked, ask the parent to unlock it; never draw the pattern yourself.
- Restore everything else you changed before finishing: airplane mode, `screen_off_timeout` (120000), `font_scale` (1.0), the backup transport (`com.google.android.gms/.backup.BackupTransportService`) and keyboard mode. Then uninstall the coverage build. Dark mode and Eye comfort shield are the family's own settings.
