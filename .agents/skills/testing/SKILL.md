---
name: testing
description: Test a change in AppForKids, from the deterministic checks through the emulator, the family tablet and CI. Use whenever you test, verify or check new work, whatever skill or prompt started the task.
---

# Testing a change

Four gates, in order. Each starts only when the one before is green. The emulator carries the device testing, so agents can work in parallel; the tablet is for the few things only it can show; CI is the last word before merge.

Every device stays **silent**: the laptop is in a room where people must not be disturbed. The emulator runs with `-no-audio` and media volume 0, and the tablet's media volume is 0 before any test. Check sound through media state, transcripts and logs, never by playing it aloud.

## 1. Deterministic checks

Set up the worktree as in [developing](../../../docs/agents/developing.md#branches-and-commits) (`JAVA_HOME`, `ANDROID_HOME`, `uv sync`, `npm ci`), outside the Claude Code sandbox. Then run the checks the pre-commit hook runs, listed in `.husky/pre-commit` and `package.json`: Python lint and format, Java format, strict mypy, the shuffled Python suites with coverage, and Android lint. When the change touches what a screen shows, also run the [screenshot tests](../../../docs/quality-practices.md#screenshot-tests).

Done when every command exits 0. Fix a red check before going on: a device run on top of it proves nothing.

## 2. The emulator

Needed whenever the change can reach an APK or a device: anything under `app/`, the bundled games, audio and art, the app registry, or the scripts that drive a device. A change to prose and agent docs alone ends after gate 1.

1. Prepare the emulator:

   ```bash
   eval "$(scripts/test-devices.sh emulator | tail -n 1)"; export ANDROID_SERIAL
   ```

   It reuses a running emulator or starts the `petitspas-tablet` AVD (Pixel Tablet, API 35) with its window open. It sets the tablet's screen (2000×1200 at 240 dpi, so the tablet's 1333×800 dp), turns animations off, turns airplane mode on and mutes it. Done when it prints `ANDROID_SERIAL=emulator-…`.

2. Build and install the `coverage` build of each app the change touches, for example `APPFORKIDS_TEST_STARTERS=1 ./gradlew :app:assemblePetitsPasCoverage` and `adb install -r app/build/outputs/apk/petitsPas/coverage/app-petitsPas-coverage.apk`. Use the `coverage` package (the app's ID plus `.coverage`) and synthetic names.

3. Run the device work inside the emulator lock, so two agents never clear each other's app data:

   ```bash
   scripts/test-devices.sh locked -- bash -c 'adb root && adb wait-for-device && APPFORKIDS_APP=petits-pas APPFORKIDS_PACKAGE=be.hershalpandya.appforkids.coverage python3 scripts/installed_suites.py --seed 11 "$REPORTS"'
   ```

   Run `installed_suites.py` when the change touches app code. For a narrower change, run the suite that covers it (`smoke_test.py`, `review_regression.py`, `read_aloud_suite.py`, `automatic_audio_suite.py`, `worksheet_smoke_test.py`). Then exercise the changed behaviour through its normal entry point: tap through it, and read the screens with `uiautomator dump` and `screencap` (shrink screenshots with `sips -Z 1000`).

Done when the suites exit 0 and you have seen the changed behaviour on the emulator's screen. Leave the emulator running and muted: the maintainer closes it when the laptop needs the memory.

## 3. The family tablet, only when needed

Check the change against the trust list below. When it touches only what the emulator shows, skip this gate and say so in the PR.

When a tablet check is needed:

1. Run `scripts/test-devices.sh tablet`. If the tablet is missing, locked, asleep or unauthorized, tell the maintainer in chat and carry on with gates 2 and 4. Record the tablet check as outstanding in the PR and as a comment on the issue, so the PR says `Part of #n`.
2. Run `scripts/test-devices.sh tablet-mute`. It prints the volume to restore afterwards.
3. Follow [the family tablet](../../../docs/agents/developing.md#the-family-tablet): the `coverage` build only, synthetic names, restore its settings and the volume at the end.

Done when every tablet-only item the change touches has been checked on the tablet, or recorded as outstanding with the reason.

### What the emulator can be trusted with

The emulator, at the tablet's dp size, offline, running the `coverage` build, shows:

- App logic: game rounds, scoring and points, profiles, the parent check, filters, settings and saved progress across restarts.
- Offline behaviour, with airplane mode on.
- Installation, in-place updates, release and preview isolation, and the bundled catalogue, art, looks and audio files.
- Layout at the tablet's 1333×800 dp in landscape at 100% and 130% text, alongside the JVM screenshots.
- Read-aloud and automatic audio starting, stopping and choosing the right clip, through media state and the suites.
- Accessibility names and focus, through `uiautomator dump`.
- Crashes, ANRs and errors in `logcat`.

Only the tablet shows:

- The Samsung keyboard, in its floating mode, over any text or number entry.
- Real touch: a child's finger, hit areas, accidental double taps and scrolling by finger.
- Samsung's One UI: fonts, display scaling and system bars.
- Power and lifecycle: the magnetic cover's sleep, the lock screen and Family Link.
- Speed and memory on the Tab A7's slow hardware: long lists, large pictures, animations and audio delay.
- Android 12's text scaling at 200%: Android 14 and later scale large text less. `Android12GameLayoutTest` covers the games on the JVM.
- Installing the family-signed APK over the release with the children's real profiles. That is the parent's step, in the [parent handoff](../../../docs/parent-handoff.md).

Portrait mode and other Android versions belong to the periodic check in [#181](https://github.com/hershalpandya/AppForKids/issues/181), not to each change.

## 4. CI

Push and let the pull request gate run: change scope, quality, Grype and the JVM screenshots. When the change reaches an APK, also run both emulator jobs on the branch before merging: `gh workflow run android-apk.yml --ref <branch>`. Run `gh` outside the sandbox.

Done when every check on the merge candidate is green. Diagnose a red check; rerun a transient one and say so in the PR.

## Report

In the PR's testing section, list each gate with its result: the commands of gate 1, the emulator suites and what you exercised, the tablet items checked or outstanding (or why none were needed), and the CI runs.
