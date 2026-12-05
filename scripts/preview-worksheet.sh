#!/usr/bin/env bash
set -euo pipefail

usage='Usage: bash scripts/preview-worksheet.sh [--app ID] [--build] [--look bonbon|papier|cosmos|argile] /path/to/game-draft.json'
app=petits-pas
build_preview=false
look=
while [[ ${1:-} == --* ]]; do
    case $1 in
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

if [[ $# != 1 || $1 != *.json || ! -f $1 || ! -r $1 ]]; then
    echo "$usage" >&2
    exit 2
fi

repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
python3 "$repo/scripts/worksheet_drafts.py" check-preview "$1"
python3 "$repo/scripts/release.py" validate "$1"

# Draft validation is still Petits Pas's (#145, #148); the build and package follow --app.
flavor=$(python3 "$repo/scripts/app_registry.py" get "$app" flavor)
package=$(python3 "$repo/scripts/app_registry.py" get "$app" previewApplicationId)
if "$build_preview"; then
    gradle_name=$(python3 "$repo/scripts/app_registry.py" get "$app" gradleName)
    "$repo/gradlew" -p "$repo" ":app:assemble${gradle_name}Debug"
    adb install -r "$repo/app/build/outputs/apk/$flavor/debug/app-$flavor-debug.apk"
fi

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
