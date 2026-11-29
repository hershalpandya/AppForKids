---
status: accepted
---

# Check layouts with Roborazzi screenshots on Robolectric

Layout changes are checked first on the computer, by JVM screenshot tests, and only then on an emulator or the family tablet. [Roborazzi](https://github.com/takahirom/roborazzi) `1.79.0` captures the screens and compares them with golden images. [Robolectric](https://robolectric.org) `4.18.1` runs the real `MainActivity` on the JVM against Android 15 (SDK 35, `android-all-instrumented` `15-robolectric-14663667-2-i7`), with native graphics. JUnit is `4.13.2`. All three are test-only dependencies, so the APKs don't change. [Issue #54](https://github.com/hershalpandya/AppForKids/issues/54)

## Why Roborazzi on Robolectric

- The app builds its screens in Java inside `MainActivity`, not in XML layouts. Robolectric launches that activity and the tests reach each state through the same taps and typed text a parent or child would use: the parent check, adding a profile, filters, a round, the results. Paparazzi renders isolated views or layouts, so it would need the screens split out of the activity first.
- It works with what the project already has: AGP 9.5.3, compileSdk and targetSdk 35, minSdk 23, Java 17. No SDK or toolchain bump was needed.
- It runs on a plain CI runner with no emulator. The whole suite takes about 40 seconds on the maintainer's Mac once Gradle and the SDK 35 jar are cached. The CI job took 1 min 40 s on `ubuntu-24.04` (1 min 21 s of Gradle, including the jar download), where each emulator job takes about 18 minutes. Goldens recorded on macOS matched the Linux renders exactly.

## What the tests cover

- Every screen state in #54 plus the P1 instructions, at the tablet size (`w1333dp-h800dp-land-hdpi`) with 100%, 130% and 200% text, and on a phone in portrait (`w360dp-h800dp-port-xxhdpi`) at 100%. Qualifiers take whole dp, so the tablet renders 1999×1200 px instead of 2000×1200.
- The release-like states run as unit tests of the `coverage` build type, which is the only build type AGP 9 gives unit tests by default. The worksheet preview needs `BuildConfig.PREVIEW`, so `app/build.gradle` also turns on unit tests for `debug`.
- Robolectric shows no system bars by default. `SystemBars` gives the window the tablet's measured bars: a 24 dp status bar and a 48 dp navigation bar. Robolectric's bar simulation isn't public API yet, so it's reached by reflection, and the tests fail if a Robolectric upgrade changes it.
- Alongside each image, `LayoutChecks` fails with a sentence when a tappable control is visible under a system bar or runs past the screen edge, or when a view's text is taller than the view, shortened with an ellipsis or split mid-word.
- Android 14 and later scale large text less than the font scale: at 200%, a 34sp heading grows about 1.3 times on SDK 35 but the full 2 times on the family tablet's Android 12. So `Android12GameLayoutTest` also runs the P1 and P3 games on SDK 31 at the tablet size with 100%, 130% and 200% text. It records no goldens. It fails on the layout faults above and when an answer, tile or main button needs scrolling to reach ([#36](https://github.com/hershalpandya/AppForKids/issues/36)). The SDK 31 jar is a second download of about 200 MB.

These are real-code tests. Nothing in the app is mocked or faked: the bars, screen size and text size are Robolectric's device configuration.

## Determinism

- **Locale:** the `fr` qualifier.
- **Clock and animations:** Robolectric's paused looper and fixed clock. Nothing advances unless a test idles the looper, so ripples, the text cursor and dialog animations stay in the same state on every run.
- **Fonts:** the Roboto fonts inside the SDK 35 jar, the same on macOS and Linux. No system fonts are used.
- **Rendering:** native graphics, with `robolectric.pixelCopyRenderMode=hardware` so button shadows are drawn.
- **Comparison:** Roborazzi's default. No pixel may change beyond a small per-channel colour tolerance.

## Limits

A JVM render isn't the tablet. These still need the device check described in [ADR 0002](0002-androidx-core-insets.md#when-a-device-check-is-warranted):

- The Samsung floating keyboard and any other IME. Robolectric shows no keyboard, so a dialog that the keyboard covers still looks fine here.
- The magnetic cover putting the tablet to sleep, and other power and lifecycle behaviour.
- Real touch: hit slop, accidental double taps, scrolling by finger, and whether a target is comfortable for a child's hand.
- Samsung's One UI fonts, display scaling and system bars. The bars here have the measured sizes but aren't drawn.
- Performance, memory and frame drops.
- Android versions other than 15. The inset path is the same on every version ([ADR 0002](0002-androidx-core-insets.md)), but the emulator jobs remain the check for API differences.

## Consequences

- An intentional UI change re-records its goldens in the same pull request, and reviewers look at the image diff. See [quality practices](../quality-practices.md#screenshot-tests).
- The goldens add about 4 MB to the repository, and every re-recorded screen adds its new images to the history.
- Upgrading Robolectric can change the rendering or the bar simulation. Re-record and review all the goldens in that upgrade's pull request.
- [Issue #63](https://github.com/hershalpandya/AppForKids/issues/63) uses the JVM screenshot tests for the pull request gate. Both emulator jobs run on pushes to `main`, nightly, and on manual dispatch. The installed-app suites run once on the coverage build, and the signed-release job checks the offline preview and in-place update. Use the tablet smoke test when a change warrants a physical check.
