#!/usr/bin/env bash
# One-off issue #49 experiment on a disposable tablet emulator: compare main and the pilot.
set -Eeuo pipefail
trap 'printf "Probe stopped at line %s: %s\\n" "$LINENO" "$BASH_COMMAND" >&2' ERR

api=${1:?API level required}
reports=build/insets-evidence
mkdir -p "$reports"
export ANDROID_SERIAL=emulator-5554
export ANDROID_AVD_HOME="$RUNNER_TEMP/insets-avds"
export PATH="$ANDROID_HOME/platform-tools:$PATH"
mkdir -p "$ANDROID_AVD_HOME"
avdmanager create avd --name insets-probe --package "$ANDROID_TABLET_IMAGE" --device pixel_tablet <<< no
"$ANDROID_HOME/emulator/emulator" -avd insets-probe -port 5554 -partition-size 2048 \
  -memory 2048 -accel on -no-window -gpu swiftshader -no-snapshot -no-audio \
  -no-boot-anim -no-metrics > "$reports/emulator.log" 2>&1 &
emulator_pid=$!
trap 'kill "$emulator_pid" 2>/dev/null || true' EXIT
timeout 8m bash -c '
  until [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d "\r")" == 1 ]]; do
    kill -0 "$1" || exit 1
    sleep 2
  done
' bash "$emulator_pid"
[[ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" == "$api" ]]
adb shell getprop ro.build.fingerprint | tee "$reports/fingerprint.txt"
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
adb shell settings put system screen_off_timeout 1800000
adb shell input keyevent 82
adb shell wm dismiss-keyguard || true
# The family tablet is used in landscape.
adb shell settings put system accelerometer_rotation 0
size=$(adb shell wm size | tail -n1 | grep -oE '[0-9]+x[0-9]+')
if (( ${size%x*} < ${size#*x} )); then
  adb shell settings put system user_rotation 1
fi
sleep 5
adb shell wm size | tee "$reports/wm-size.txt"
adb shell wm density | tee "$reports/wm-density.txt"
for label in main pilot; do
  adb install -r "insets-apks/$label.apk"
  python3 scripts/check-issue-49-insets.py "$label" "$reports"
  adb uninstall be.hershalpandya.appforkids.preview
done
python3 - "$reports" <<'PYTHON'
import json, sys
from pathlib import Path
reports = Path(sys.argv[1])
main = json.loads((reports / "main/results.json").read_text())
pilot = json.loads((reports / "pilot/results.json").read_text())
lines = []
same = True
for scale in ("1.0", "2.0"):
    for view in ("top", "bottom", "reentry"):
        a, b = main[scale][view], pilot[scale][view]
        boxes_a = [(c["text"], c["bounds"]) for c in a["controls"]]
        boxes_b = [(c["text"], c["bounds"]) for c in b["controls"]]
        match = boxes_a == boxes_b and a["identity"] == b["identity"]
        same &= match
        lines.append(
            f"| {main['api']} | {scale} | {view} | {a['first_game_visible']} / {b['first_game_visible']}"
            f" | {', '.join(a['under_bar']) or 'none'} / {', '.join(b['under_bar']) or 'none'}"
            f" | {a['identity']} / {b['identity']} | {'same' if match else 'DIFFERENT'} |"
        )
summary = "\n".join(lines)
(reports / "summary.md").write_text(summary + "\n")
print(summary)
PYTHON
