#!/usr/bin/env bash
# One-off issue #32 experiment. Use only a disposable emulator.
set -Eeuo pipefail
trap 'printf "Probe stopped at line %s: %s\\n" "$LINENO" "$BASH_COMMAND" >&2' ERR

api=${1:?API level required}
reports=build/backup-evidence
test_package=be.hershalpandya.appforkids.coverage
control_package=be.hershalpandya.appforkids.backupcontrol
marker=BackupProbe
prefs=shared_prefs/MainActivity.xml
mkdir -p "$reports"
export ANDROID_SERIAL=emulator-5554
export ANDROID_AVD_HOME="$RUNNER_TEMP/backup-avds"
export PATH="$ANDROID_HOME/platform-tools:$PATH"
mkdir -p "$ANDROID_AVD_HOME"
avdmanager create avd --name backup-probe --package "$ANDROID_TABLET_IMAGE" <<< no
system_args=()
if (( api == 24 || api == 25 )); then
  system_args=(-writable-system)
fi
"$ANDROID_HOME/emulator/emulator" "${system_args[@]}" -avd backup-probe -port 5554 -partition-size 2048 \
  -memory 2048 -accel on -no-window -gpu swiftshader -no-snapshot -no-audio \
  -no-boot-anim -no-metrics > "$reports/emulator.log" 2>&1 &
emulator_pid=$!
cleanup() {
  adb logcat -d -s BackupManagerService UserBackupManagerService PerformFullTransportBackupTask LocalTransport \
    > "$reports/backup-logcat.txt" 2>&1 || true
  kill "$emulator_pid" 2>/dev/null || true
}
trap cleanup EXIT
wait_boot() {
  timeout 6m bash -c '
    until [[ "$(adb shell getprop sys.boot_completed 2>/dev/null | tr -d "\r")" == 1 ]]; do
      kill -0 "$1" || exit 1
      sleep 2
    done
  ' bash "$emulator_pid"
  [[ "$(adb shell getprop ro.build.version.sdk | tr -d '\r')" == "$api" ]]
  [[ "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" == 1 ]]
  adb shell getprop ro.build.fingerprint | tee "$reports/fingerprint.txt"
}
wait_boot
if (( api == 24 || api == 25 )); then
  # The SDK images ship the platform transport service without listing it.
  adb root
  adb wait-for-device
  adb remount
  printf '%s\n' '<config><backup-transport-whitelisted-service service="android/com.android.internal.backup.LocalTransportService" /></config>' \
    > "$reports/probe-transport.xml"
  adb push "$reports/probe-transport.xml" /system/etc/sysconfig/probe-transport.xml
  adb shell chmod 644 /system/etc/sysconfig/probe-transport.xml
  adb shell restorecon /system/etc/sysconfig/probe-transport.xml
  adb reboot
  adb wait-for-device
  wait_boot
fi
adb shell input keyevent 82
adb shell settings put global device_provisioned 1
adb shell settings put secure user_setup_complete 1
transport=
for attempt in {1..30}; do
  transports=$(adb shell bmgr list transports | tr -d '\r')
  transport=$(awk '$NF ~ /(^com[.]android[.]localtransport\/|\/.*LocalTransport$)/ {print $NF; exit}' <<< "$transports")
  [[ -z "$transport" ]] || break
  sleep 2
done
printf '%s\n' "$transports"
[[ -n "$transport" ]]
adb shell bmgr transport "$transport"
adb shell bmgr list transports | tr -d '\r' | grep -F "* $transport"
for attempt in {1..10}; do
  adb shell bmgr enable true
  enabled=$(adb shell bmgr enabled | tr -d '\r')
  printf '%s\n' "$enabled"
  [[ "$enabled" != *"currently enabled"* ]] || break
  sleep 2
done
[[ "$enabled" == *"currently enabled"* ]]

launch() {
  adb shell am start -W -n "$1/be.hershalpandya.appforkids.MainActivity" | grep -F 'Status: ok'
  adb shell input keyevent 3
}

seed() {
  local pkg=$1
  launch "$pkg"
  adb shell run-as "$pkg" mkdir -p shared_prefs
  adb shell "cat /data/local/tmp/issue-32-profile.xml | run-as $pkg sh -c 'cat > $prefs'"
  adb shell run-as "$pkg" cat "$prefs" | grep -F "$marker"
}

backup() {
  local pkg=$1
  if (( api == 23 )); then
    adb shell bmgr fullbackup "$pkg"
  else
    adb shell bmgr backupnow "$pkg"
  fi
}

clear_profile() {
  adb shell pm clear "$1" | tr -d '\r' | grep -Fx Success
  launch "$1"
  adb shell run-as "$1" sh -c "'! test -f $prefs'"
}

restore() {
  if (( api == 24 || api == 25 )); then
    adb logcat -c
  fi
  adb shell bmgr restore "$token" "$1" | tr -d '\r'
  if (( api == 24 || api == 25 )); then
    # On Nougat bmgr exits when the restore starts, before the data is written.
    for attempt in {1..30}; do
      logs=$(adb logcat -d -s BackupManagerService)
      if [[ "$logs" == *"Restore complete."* ]]; then
        printf '%s\n' "$logs" >> "$reports/nougat-restore-log.txt"
        return 0
      fi
      sleep 1
    done
    printf '%s\n' "$logs" >&2
    return 1
  fi
}

printf '%s\n' '<?xml version="1.0" encoding="utf-8" standalone="yes" ?>' \
  '<map><string name="children">[{"id":"backup-probe","name":"BackupProbe"}]</string></map>' > "$reports/probe-profile.xml"
adb push "$reports/probe-profile.xml" /data/local/tmp/issue-32-profile.xml
adb install backup-apks/control.apk
adb install backup-apks/coverage.apk
seed "$control_package"
seed "$test_package"
if (( api == 23 )); then
  # Marshmallow runs an initial key/value pass before full transport backup.
  adb shell bmgr run
  sleep 20
fi
backup "$control_package" | tr -d '\r' | tee "$reports/control-backup.txt"
if (( api >= 24 )); then
  grep -F "$control_package with result: Success" "$reports/control-backup.txt"
fi
sets=$(adb shell bmgr list sets | tr -d '\r')
printf '%s\n' "$sets"
token=$(awk -F: '/^[[:space:]]*[0-9a-fA-F]+[[:space:]]*:/ {gsub(/[[:space:]]/, "", $1); print $1; exit}' <<< "$sets")
[[ -n "$token" ]]
clear_profile "$control_package"
restore "$control_package" | tee "$reports/control-restore.txt"
adb shell run-as "$control_package" cat "$prefs" | grep -F "$marker"

backup "$test_package" | tr -d '\r' | tee "$reports/package-backup.txt"
if (( api >= 24 )); then
  grep -F "$test_package with result: Backup is not allowed" "$reports/package-backup.txt"
fi
clear_profile "$test_package"
restore "$test_package" | tee "$reports/package-restore.txt"
adb shell run-as "$test_package" sh -c "'! test -f $prefs'"

printf 'PASS Android API %s: control profile restored, Petits Pas profile absent\n' "$api" |
  tee "$reports/result.txt"
