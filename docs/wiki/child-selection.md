# Child selection and local data

The family app asks for a display name or nickname and keeps profiles in app-private storage on the device. It shows the chooser on each fresh launch. Names are trimmed, limited to 40 UTF-16 characters, must not contain control characters, and must be distinct ignoring case. « Changer d’enfant » appears only on the game list, never during a game, so a stray tap can't lose a round; to switch mid-game, the child goes back to the catalogue first ([#42](https://github.com/hershalpandya/AppForKids/issues/42), C6). The arithmetic prompt is a simple parent check, not a security boundary. It asks a different adult-level question each time, a two-digit sum such as 38 + 47 or a times-table product such as 7 × 8, never the same one twice in a row, and every answer has at least two digits. Worksheet previews remain separate and do not create profiles. These choices implement [issue #32](https://github.com/hershalpandya/AppForKids/issues/32), including its family decisions on distinct names, fresh launches and immediate switching.

Each profile has a random local ID. Deleting it removes that ID; reusing the name creates a new ID. Completed games save a result under that ID and the game ID. The result is the number of completed items, including retries; it is not a first-attempt accuracy score. The catalogue shows a star rather than the number. Within one revision the highest completed-item count is retained; ties keep the existing result. A previous revision remains marked as such until the new revision is completed, when its result replaces the old one even if its count is lower. Incomplete rounds save no result. Children see only child actions. Deleting a profile and clearing one child's results live in **Espace parents**, a smaller button at the end of the chooser set apart from the names ([issue #52](https://github.com/hershalpandya/AppForKids/issues/52)). It opens the parent check, then a page with **Supprimer** _name_ and **Réinitialiser les résultats** for each child, each with its own confirmation. Adding a child stays on the chooser behind the same check. Profile deletion removes its results in the same local storage commit; recovery that erases damaged profiles also erases all results. If profile data cannot be read, the app does not overwrite it; a parent can retry by reopening the app or explicitly erase damaged profiles after a warning.

Uninstalling or clearing app data loses local profiles and results. The manifest disables Android backup and the Android 12+ data extraction rules exclude app data from cloud backup and device transfer. Do not promise anything beyond the checks below. Neither accounts nor network access are needed for the feature.

### Backup and transfer checks

| Date       | Device                                                                      | Check                                                                                                                                                                                                                 | Result                                           |
| ---------- | --------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------ |
| 2026-11-28 | Family tablet: Samsung Galaxy Tab A7 10.4 (SM-T500), Android 12, One UI 4.1 | `bmgr backupnow` with the Google backup transport, for the installed family release (2.0) and a test build                                                                                                            | Refused: "Backup is not allowed"                 |
| 2026-11-28 | Same tablet                                                                 | Device transfer simulated with Android's local transport (`backup_local_transport_parameters` set to `is_device_transfer=true`) on a test build holding two synthetic profiles; app data cleared, then `bmgr restore` | Backup refused; restore brought back no profiles |

The family will keep Petits Pas on one tablet. Real device-to-device transfer, including Samsung Smart Switch and Google's transfer, remains untested. See [ADR 0001](../adr/0001-single-family-tablet.md).

#### Android emulator backup checks

The Android SDK emulator used the built-in local backup transport and a Petits Pas coverage build holding a synthetic profile. A companion build with backup enabled restored the same synthetic profile after app data was cleared. This confirmed the transport could back up and restore the profile on each passing image.

| Android | API   | Petits Pas result                                       |
| ------- | ----- | ------------------------------------------------------- |
| 6.0     | 23    | Full backup and restore attempted. No profile restored. |
| 7.0–7.1 | 24–25 | Backup refused. No profile restored.                    |
| 8.0–14  | 26–34 | Backup refused. No profile restored.                    |
| 15      | 35    | Backup refused. No profile restored.                    |

The Android 7 SDK images required adding the built-in transport service to the emulator's system allowlist and waiting for the restore completion event before reading app data. The Petits Pas backup settings were identical across the emulator tests.

See the logs and build fingerprints for [Android 6 and 8–14](https://github.com/hershalpandya/AppForKids/actions/runs/46192298842), [Android 7](https://github.com/hershalpandya/AppForKids/actions/runs/46192990713), and [Android 15](https://github.com/hershalpandya/AppForKids/actions/runs/46192608908). These checks cover Android's local backup transport. The tablet results above cover the tested Google transport and the transfer simulation.

### Parent check on the tablet

On the family tablet the Samsung keyboard is in floating mode. The parent check and the name entry open near the top of the screen with the field focused and the keyboard up, so the floating keyboard does not cover the field. A wrong answer clears the field and shows « Essaie encore. ». The installed app smoke test checks field position, keyboard visibility, focus, and retry behavior. Clearance with the floating Samsung keyboard was checked visually on the tablet.

The CI-tested release APK requests no permissions. Its packaged manifest disables backup and contains the cloud backup and device transfer exclusions. The Gradle file declares no app runtime library dependencies. The only application log call found is a bundled catalogue loading error, which does not include a child name. The family tablet check found no names in the app logs.
