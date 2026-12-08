#!/usr/bin/env bash
# Give CI the family signing key, once. Run it yourself: it asks for the key password, checks
# that this is the family key, then stores both as secrets of the `release-signing` environment,
# which only main and v* tags can use. Nothing is written to disk or printed.
set -euo pipefail

cd "$(dirname "$0")/.."
environment=release-signing
alias=appforkids-family

command -v gh >/dev/null || { echo 'Install the GitHub CLI (gh) first.' >&2; exit 1; }
keytool="$(command -v keytool || true)"
for candidate in "${JAVA_HOME:-}/bin/keytool" "$HOME"/.local/jdk/*/Contents/Home/bin/keytool; do
  if [[ -x $candidate ]]; then
    keytool="$candidate"
    break
  fi
done
[[ -n $keytool ]] || { echo 'Set JAVA_HOME to JDK 17 first.' >&2; exit 1; }

default="$HOME/AppForKids-signing/family.p12"
read -rp "Family keystore [$default]: " keystore
keystore="${keystore:-$default}"
[[ -f $keystore ]] || { echo "No file at $keystore" >&2; exit 1; }
read -rsp 'Signing key password: ' APPFORKIDS_STORE_PASSWORD
printf '\n'
export APPFORKIDS_STORE_PASSWORD

fingerprint="$("$keytool" -exportcert -keystore "$keystore" -storetype PKCS12 -alias "$alias" \
  -storepass:env APPFORKIDS_STORE_PASSWORD | shasum -a 256 | cut -d ' ' -f 1)" || {
  echo 'Could not open the key. Check the password and the file.' >&2
  exit 1
}
if [[ $fingerprint != "$(<config/release-certificate.sha256)" ]]; then
  echo 'This is not the key that signed the installed family apps. Nothing was stored.' >&2
  exit 1
fi

api="repos/{owner}/{repo}/environments/$environment"
printf '{"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}' |
  gh api --method PUT "$api" --input - >/dev/null
policies="$(gh api "$api/deployment-branch-policies" --jq '.branch_policies[] | .type + " " + .name')"
if grep -vxF -e 'branch main' -e 'tag v*' <<<"$policies" | grep -q .; then
  echo "Remove the other branches or tags from the $environment environment first." >&2
  exit 1
fi
for policy in 'branch main' 'tag v*'; do
  if ! grep -qxF "$policy" <<<"$policies"; then
    gh api --method POST "$api/deployment-branch-policies" \
      -f "type=${policy%% *}" -f "name=${policy#* }" >/dev/null
  fi
done

base64 <"$keystore" | gh secret set RELEASE_KEYSTORE_BASE64 --env "$environment"
printf '%s' "$APPFORKIDS_STORE_PASSWORD" | gh secret set RELEASE_STORE_PASSWORD --env "$environment"

echo 'Done. Publish the current main with:'
echo '  gh workflow run android-apk.yml --ref main'
