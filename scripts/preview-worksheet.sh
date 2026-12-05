#!/usr/bin/env bash
set -euo pipefail

usage='Usage: bash scripts/preview-worksheet.sh --review /path/to/review.json [--app ID] [--snapshot /private/opened.json] [--build] [--look bonbon|papier|cosmos|argile] /path/to/game-draft.json'
app=
review=
snapshot=
build_preview=false
look=
while [[ ${1:-} == --* ]]; do
    case $1 in
        --review)
            [[ -n ${2:-} ]] || { echo "$usage" >&2; exit 2; }
            review=$2
            shift 2
            ;;
        --snapshot)
            [[ -n ${2:-} ]] || { echo "$usage" >&2; exit 2; }
            snapshot=$2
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
# The draft names its app; one without app identity is a Petits Pas game. An explicit --app must
# agree with it, which preview_review.py checks before anything is built or installed.
if [[ -z $app ]]; then
    app=$(python3 -c 'import json, sys
game = json.load(open(sys.argv[1], encoding="utf-8"))
print(game.get("app", "petits-pas") if isinstance(game, dict) else "petits-pas")' "$1")
fi
python3 "$repo/scripts/preview_review.py" --app "$app" --review "$review" "$1"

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
scratch=$(mktemp -d "${TMPDIR:-/tmp}/worksheet-preview.XXXXXX")
trap 'rm -rf "$scratch"' EXIT
temporary_apk="$scratch/preview.apk"
adb pull "${installed#package:}" "$temporary_apk" >/dev/null
identity=$("$aapt" dump badging "$temporary_apk")
[[ $identity == "package: name='$package' "* ]] || { echo 'Unexpected installed preview package.' >&2; exit 1; }
draft=$1
freeze_args=()
if [[ -n $snapshot ]]; then
    freeze_args=(--aapt2 "$sdk/build-tools/35.0.0/aapt2" --freeze "$scratch/opened.json" --game-output "$scratch/game.json")
    draft="$scratch/game.json"
fi
python3 "$repo/scripts/preview_review.py" --app "$app" --review "$review" --apk "$temporary_apk" ${freeze_args[@]+"${freeze_args[@]}"} "$1"

if [[ -n $snapshot ]]; then
    PYTHONPATH="$repo/scripts" python3 - "$scratch/opened.json" "$snapshot" <<'PYTHON'
import sys
from pathlib import Path
from release import encoded, read_json
from worksheet_drafts import private

source, output = Path(sys.argv[1]), private(Path(sys.argv[2]))
if output.exists() and output.read_bytes() != encoded({"openedPreview": read_json(source)}):
    sys.exit(f"Preview already recorded at {output}. Choose a new snapshot path.")
PYTHON
fi

# Move the complete definition into place inside the preview app's private storage.
draft_name=worksheet-draft.json
token=
if [[ -n $snapshot ]]; then
    token=${scratch##*.}
    draft_name="worksheet-draft-$token.json"
fi
install_draft='
    mkdir -p files || exit 1
    temporary=$(mktemp files/worksheet-draft.XXXXXX) || exit 1
    if ! cat > "$temporary" || ! mv "$temporary" "files/$1"; then
        rm -f "$temporary"
        exit 1
    fi
'
if ! adb shell -T "run-as $package sh -c '$install_draft' sh $draft_name" < "$draft"; then
    echo 'Could not load the draft. Check the adb device and install the debug APK first.' >&2
    exit 1
fi
# The chosen look stays until another --look.
look_extra=()
if [[ -n $look ]]; then
    look_extra+=(--es look "$look")
fi
if [[ -n $token ]]; then
    look_extra+=(--es worksheetPreviewToken "$token")
fi
if ! launch_output=$(adb shell am start -W -S -f 0x10008000 \
    -n "$package/be.hershalpandya.appforkids.MainActivity" ${look_extra[@]+"${look_extra[@]}"} 2>&1) ||
    ! grep -q '^Status: ok[[:space:]]*$' <<< "$launch_output"; then
    echo 'Could not launch the worksheet preview.' >&2
    printf '%s\n' "$launch_output" >&2
    exit 1
fi
printf '%s\n' "$launch_output"
if [[ -n $snapshot ]]; then
    if ! adb shell "run-as $package test -s files/worksheet-loaded-$token"; then
        echo 'The preview app did not confirm loading this draft. Rebuild the preview APK.' >&2
        exit 1
    fi
    adb shell "run-as $package rm -f files/worksheet-loaded-$token"
    PYTHONPATH="$repo/scripts" python3 - "$scratch/opened.json" "$snapshot" <<'PYTHON'
import os
import sys
import tempfile
from pathlib import Path
from release import encoded, read_json
from worksheet_drafts import private

source, output = Path(sys.argv[1]), private(Path(sys.argv[2]))
data = encoded({"openedPreview": read_json(source)})
output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(dir=output.parent) as directory:
    temporary = Path(directory) / "preview.json"
    temporary.write_bytes(data)
    try:
        os.link(temporary, output)
    except FileExistsError:
        if output.read_bytes() != data:
            sys.exit(f"Preview already recorded at {output}. Choose a new snapshot path.")
snapshot = read_json(source)
payload = snapshot["snapshot"]
game = payload["game"]
print(f"Opened {payload['app']} {game['id']}@{game['revision']} — {payload['classification']}")
print(f"Fingerprint: {snapshot['sha256']}")
PYTHON
fi
