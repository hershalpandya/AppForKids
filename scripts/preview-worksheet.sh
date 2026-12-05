#!/usr/bin/env bash
set -euo pipefail

usage='Usage: bash scripts/preview-worksheet.sh --review /path/to/review.json [--app ID] [--build] [--look bonbon|papier|cosmos|argile] /path/to/game-draft.json'
app=petits-pas
review=
build_preview=false
look=
while [[ ${1:-} == --* ]]; do
    case $1 in
        --review)
            [[ -n ${2:-} ]] || { echo "$usage" >&2; exit 2; }
            review=$2
            shift 2
            ;;
        --app)
            if [[ -z ${2:-} ]]; then
                echo "$usage" >&2
                exit 2
            fi
            app=$2
            shift 2
            ;;
        --build)
            build_preview=true
            shift
            ;;
        --look)
            case ${2:-} in
                bonbon | papier | cosmos | argile) look=$2 ;;
                *)
                    echo "$usage" >&2
                    exit 2
                    ;;
            esac
            shift 2
            ;;
        *)
            echo "$usage" >&2
            exit 2
            ;;
    esac
done

if [[ $# != 1 || $1 != *.json || ! -f $1 || ! -r $1 || -z $review ]]; then
    echo "$usage" >&2
    exit 2
fi

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$repo/scripts/preview_review.py" --app "$app" --review "$review" "$1"

# Draft validation is still Petits Pas's (#145, #148); the build and package follow --app.
flavor=$(python3 "$repo/scripts/app_registry.py" get "$app" flavor)
package=$(python3 "$repo/scripts/app_registry.py" get "$app" previewApplicationId)
sdk=${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}
if [[ -z $sdk ]]; then
    echo 'Set ANDROID_HOME or ANDROID_SDK_ROOT to the Android SDK.' >&2
    exit 1
fi
aapt="$sdk/build-tools/35.0.0/aapt"
if "$build_preview"; then
    gradle_name=$(python3 "$repo/scripts/app_registry.py" get "$app" gradleName)
    "$repo/gradlew" -p "$repo" ":app:assemble${gradle_name}Debug"
    apk="$repo/app/build/outputs/apk/$flavor/debug/app-$flavor-debug.apk"
    identity=$("$aapt" dump badging "$apk")
    [[ $identity == "package: name='$package' "* ]] || { echo 'Unexpected preview APK package.' >&2; exit 1; }
    adb install -r "$apk"
fi

installed=$(adb shell pm path "$package" | tr -d '\r')
[[ $installed == package:*.apk && $installed != *$'\n'* ]] || { echo 'Expected single preview APK is not installed.' >&2; exit 1; }
temporary_apk=$(mktemp "${TMPDIR:-/tmp}/worksheet-preview.XXXXXX")
trap 'rm -f "$temporary_apk"' EXIT
adb pull "${installed#package:}" "$temporary_apk" >/dev/null
identity=$("$aapt" dump badging "$temporary_apk")
[[ $identity == "package: name='$package' "* ]] || { echo 'Unexpected installed preview package.' >&2; exit 1; }
python3 "$repo/scripts/preview_review.py" --app "$app" --review "$review" --apk "$temporary_apk" "$1"

# Move the complete definition into place inside the preview app's private storage.
install_draft='
    mkdir -p files || exit 1
    temporary=$(mktemp files/worksheet-draft.XXXXXX) || exit 1
    if ! cat > "$temporary" || ! mv "$temporary" files/worksheet-draft.json; then
        rm -f "$temporary"
        exit 1
    fi
'
if ! adb shell -T "run-as $package sh -c '$install_draft'" < "$1"; then
    echo 'Could not load the draft. Check the adb device and install the debug APK first.' >&2
    exit 1
fi
# The chosen look stays until another --look.
look_extra=()
if [[ -n $look ]]; then
    look_extra=(--es look "$look")
fi
if ! launch_output=$(adb shell am start -W -S -f 0x10008000 \
    -n "$package/be.hershalpandya.appforkids.MainActivity" ${look_extra[@]+"${look_extra[@]}"} 2>&1) ||
    ! grep -q '^Status: ok[[:space:]]*$' <<< "$launch_output"; then
    echo 'Could not launch the worksheet preview.' >&2
    printf '%s\n' "$launch_output" >&2
    exit 1
fi
printf '%s\n' "$launch_output"
