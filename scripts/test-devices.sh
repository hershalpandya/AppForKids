#!/usr/bin/env bash
# Prepare the local test emulator and report on the family tablet. See the testing skill.
set -euo pipefail

usage() {
    cat >&2 <<'EOF'
Usage: test-devices.sh emulator         Start or reuse the test emulator, muted, offline and
                                        at the tablet's size. Prints ANDROID_SERIAL=... last.
       test-devices.sh locked -- CMD... Run CMD while holding the emulator for this agent.
       test-devices.sh tablet           Report whether the family tablet is attached, awake,
                                        unlocked and muted. Always exits 0.
       test-devices.sh tablet-mute      Set the tablet's media volume to 0 and verify it.
EOF
    exit 2
}

sdk=${ANDROID_HOME:?Set ANDROID_HOME, as in docs/agents/developing.md}
export PATH="$sdk/platform-tools:$PATH"
avd=${APPFORKIDS_AVD:-petitspas-tablet}
state_dir="$HOME/.android/appforkids-test"
mkdir -p "$state_dir"
emulator_lock="$state_dir/emulator.lock"

# The family tablet: Galaxy Tab A7, 2000x1200 px at 240 dpi, so 1333x800 dp.
tablet_model=SM_T500
tablet_size=2000x1200
tablet_density=240

device_shell() { adb -s "$1" shell "${@:2}" | tr -d '\r'; }

media_volume() {
    device_shell "$1" cmd media_session volume --stream 3 --get |
        sed -n 's/.*volume is \([0-9]*\) in range.*/\1/p'
}

# `--set 0` is ignored on some Android versions; volume-down presses lower the media stream
# when nothing else is playing.
mute_media() {
    local serial=$1 presses=0
    device_shell "$serial" cmd media_session volume --stream 3 --set 0 > /dev/null || true
    while [[ "$(media_volume "$serial")" != 0 ]] && (( presses < 20 )); do
        adb -s "$serial" shell input keyevent KEYCODE_VOLUME_DOWN
        presses=$((presses + 1))
    done
    local volume
    volume=$(media_volume "$serial")
    if [[ "$volume" != 0 ]]; then
        echo "Could not mute $serial: media volume is ${volume:-unknown}." >&2
        return 1
    fi
    echo "Media volume on $serial: 0"
}

running_emulator() {
    if [[ "${ANDROID_SERIAL:-}" == emulator-* ]] &&
       adb devices | grep -q "^$ANDROID_SERIAL[[:space:]]device"; then
        echo "$ANDROID_SERIAL"
        return
    fi
    adb devices | awk '/^emulator-[0-9]+[[:space:]]+device$/ { print $1; exit }'
}

wait_for_boot() {
    local serial=$1 deadline=$((SECONDS + 480))
    adb -s "$serial" wait-for-device
    until [[ "$(device_shell "$serial" getprop sys.boot_completed 2> /dev/null)" == 1 ]]; do
        if (( SECONDS > deadline )); then
            echo "$serial did not finish booting within 8 minutes." >&2
            exit 1
        fi
        sleep 2
    done
}

start_emulator() {
    local log="$state_dir/emulator.log" before after deadline
    before=$(adb devices | grep -c '^emulator-' || true)
    # A visible window the maintainer closes; -no-audio keeps every sound off the Mac.
    nohup "$sdk/emulator/emulator" -avd "$avd" -no-audio -no-boot-anim -no-snapshot-save \
        -no-metrics > "$log" 2>&1 < /dev/null &
    disown
    deadline=$((SECONDS + 120))
    while true; do
        after=$(adb devices | grep -c '^emulator-' || true)
        if (( after > before )); then
            break
        fi
        if (( SECONDS > deadline )); then
            echo "The $avd emulator did not appear in adb. See $log." >&2
            exit 1
        fi
        sleep 2
    done
    adb devices | awk '/^emulator-[0-9]+[[:space:]]/ { print $1 }' | tail -n 1
}

prepare_emulator() {
    local serial
    serial=$(running_emulator)
    if [[ -z "$serial" ]]; then
        echo "Starting the $avd emulator. It stays open after the tests." >&2
        serial=$(start_emulator)
    else
        echo "Reusing the running emulator $serial." >&2
    fi
    wait_for_boot "$serial"
    adb -s "$serial" shell input keyevent KEYCODE_WAKEUP
    adb -s "$serial" shell wm dismiss-keyguard
    adb -s "$serial" shell wm size "$tablet_size"
    adb -s "$serial" shell wm density "$tablet_density"
    for scale in window_animation_scale transition_animation_scale animator_duration_scale; do
        adb -s "$serial" shell settings put global "$scale" 0
    done
    adb -s "$serial" shell cmd connectivity airplane-mode enable
    adb -s "$serial" shell svc wifi disable
    mute_media "$serial" >&2
    echo "Emulator $serial: tablet size $tablet_size at $tablet_density dpi, offline, muted." >&2
    echo "ANDROID_SERIAL=$serial"
}

# Installed-app suites clear app data, so two agents must not share the emulator at once.
locked() {
    local lock=$emulator_lock deadline=$((SECONDS + 1800)) holder
    until mkdir "$lock" 2> /dev/null; do
        holder=$(cat "$lock/pid" 2> /dev/null || true)
        if [[ -n "$holder" ]] && ! kill -0 "$holder" 2> /dev/null; then
            echo "Removing a stale emulator lock from process $holder." >&2
            rm -rf "$lock"
            continue
        fi
        if (( SECONDS > deadline )); then
            echo "Another agent has held the emulator for 30 minutes ($lock)." >&2
            exit 1
        fi
        echo "Waiting for another agent's emulator run (process ${holder:-unknown})." >&2
        sleep 15
    done
    echo $$ > "$lock/pid"
    trap 'rm -rf "$emulator_lock"' EXIT
    "$@"
}

tablet_serial() {
    adb devices -l | awk -v model="model:$tablet_model" '$2 == "device" && index($0, model) { print $1; exit }'
}

report_tablet() {
    local serial power window
    serial=$(tablet_serial)
    if [[ -z "$serial" ]]; then
        if adb devices -l | grep -q "model:$tablet_model"; then
            echo "Tablet: attached but not authorized or offline. Tell the parent; carry on with the emulator."
        else
            echo "Tablet: not attached. Tell the parent; carry on with the emulator."
        fi
        return 0
    fi
    power=$(device_shell "$serial" dumpsys power)
    window=$(device_shell "$serial" dumpsys window)
    echo "Tablet: attached as $serial (Android $(device_shell "$serial" getprop ro.build.version.release))."
    if grep -q 'mWakefulness=Awake' <<< "$power"; then
        echo "Tablet: awake."
    else
        echo "Tablet: asleep ($(grep -o 'mLastSleepReason=[a-z_]*' <<< "$power" || true)). If the cover is closed, ask for it to be opened."
    fi
    if grep -q 'isKeyguardShowing=true' <<< "$window"; then
        echo "Tablet: locked. Ask the parent to unlock it; carry on with the emulator meanwhile."
    else
        echo "Tablet: unlocked."
    fi
    echo "Tablet: media volume $(media_volume "$serial")."
}

mute_tablet() {
    local serial
    serial=$(tablet_serial)
    if [[ -z "$serial" ]]; then
        report_tablet
        exit 1
    fi
    echo "Tablet media volume before muting: $(media_volume "$serial"). Restore it after the session."
    mute_media "$serial"
}

case "${1:-}" in
    emulator) prepare_emulator ;;
    locked)
        [[ "${2:-}" == -- && $# -ge 3 ]] || usage
        shift 2
        locked "$@"
        ;;
    tablet) report_tablet ;;
    tablet-mute) mute_tablet ;;
    *) usage ;;
esac
