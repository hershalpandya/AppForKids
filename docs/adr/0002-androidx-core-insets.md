---
status: accepted
---

# Keep Java Views and handle system bars with AndroidX Core

Petits Pas stays a native Java Views app. AndroidX Core `1.16.0` handles the system bars and window insets. Compose is not used. The app always draws behind the system bars, and each screen pads its content from `WindowInsetsCompat`. Android 6 to 15 then follow one code path, so the API 35 emulator in CI and the family's Android 12 tablet test the same behavior as the oldest supported devices. [Issue #49](https://github.com/hershalpandya/AppForKids/issues/49) · [Compatibility research](../android-compatibility-research.md)

## Considered options

|                   | Views + AndroidX Core insets (chosen)                                                                                                                                                                                                 | One Compose screen inside the Views app                                                                                                                                                                                                                                                                        |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Code it replaces  | The two Android-version branches in `MainActivity`: the platform inset listener that ran only on Android 11+, and the older path that let the system lay out around the bars                                                          | The catalogue part of `render()` and `renderFilters()`, rewritten in Kotlin, plus a bridge so the catalogue's filters and back navigation still reach the Java screens                                                                                                                                         |
| SDK and build     | One `implementation` line. Version 1.16.0 supports API 21 and up and needs compileSdk 35, AGP 8.6 or later. Version 1.17.0 and later need compileSdk 36. It brings in the Kotlin standard library, which adds about 1.5 MB to the APK | The Compose compiler plugin and Kotlin sources. Compose UI 1.11.4 is the last line that compiles against SDK 35; 1.12 needs compileSdk 37. It needs a `ComponentActivity` from AndroidX Activity                                                                                                               |
| Worksheet preview | Unchanged. The preview build uses the same activity and catalogue                                                                                                                                                                     | The preview also shows the catalogue, so it would need the same Compose screen and test path                                                                                                                                                                                                                   |
| Tests             | The existing installed-app checks keep working, because they read the screen through UI Automator. The checks that move a control under the status bar or taskbar on purpose still apply                                              | `ComponentActivity` makes `onRetainNonConfigurationInstance` final. The app uses it to tell a rotation from a new process, which decides whether a round resumes or the chooser opens. That restore logic and its tests would need to change before any screen moves. Compose test rules need a new test setup |
| Rollback          | Revert one commit: the dependency line, the Dependabot ignore rule and the two methods                                                                                                                                                | Remove the Kotlin build setup, the screen, the bridge and the activity change. The restore change would probably stay, because profile restore would then depend on it                                                                                                                                         |

Compose would rewrite the screen that #35 is about to change and would touch profile restore along the way. Its benefits are a new UI toolkit and declarative layout, and the catalogue problems recorded in #35 and #36 do not need either.

## Pattern for the next screen

- Build layouts with Views in `MainActivity`. Read insets only through `ViewCompat.setOnApplyWindowInsetsListener` and `WindowInsetsCompat.Type.systemBars() | displayCutout()`. Do not add `Build.VERSION` branches for the system bars.
- When a screen splits into panes, for example filters beside a game grid, give each pane only the inset sides it touches.
- Add another AndroidX library only when it removes a version branch or a workaround. Check its `minCompileSdk` and `minSdkVersion` in the AAR metadata against compileSdk 35 and API 23 first.
- Raising compileSdk to 36 or later, which newer AndroidX Core releases need, is a separate decision. Dependabot ignores `androidx.core` 1.17 and later until then.

## When a device check is warranted

- Inset or window changes: run the existing API 35 CI jobs. If the change can behave differently below Android 11, also run the matrix probe on the `verify/issue-49-insets` branch.
- Layout at large text sizes, touch targets, the Samsung keyboard, or anything the child sees and touches: one family-tablet session using the `coverage` build, following [developing](../agents/developing.md). Share that session between tickets that change the same controls.

## Pilot result

Recorded on [issue #49](https://github.com/hershalpandya/AppForKids/issues/49) with the before/after comparison.

## Rollback

1. `git revert` the pilot commit "Use AndroidX Core insets for the system bars". That restores the two Android-version branches and removes the dependency and the Dependabot rule.
2. Push the revert through the normal pull request. Both CI emulator jobs run because it changes app code.
3. Nothing on the device needs migrating. The change does not touch profile storage, game files, signing or approvals, so an in-place update over the pilot build keeps the children's profiles.
