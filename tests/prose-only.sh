#!/usr/bin/env bash
set -euo pipefail
classifier="$PWD/scripts/prose-only.sh"
repo=$(mktemp -d)
trap 'rm -rf "$repo"' EXIT
# Hooks export Git variables referring to the caller's repository.
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE
cd "$repo"
git init -q
git config user.name Test
git config user.email test@example.invalid
git config core.hooksPath /dev/null
mkdir -p docs/wiki app
touch README.md docs/wiki/guide.md app/game
git add .
git commit -qm baseline

expect_full() {
    if bash "$classifier" "$@"; then
        echo "Unexpected prose-only classification for $*" >&2
        exit 1
    fi
}

expect_full --cached
echo change >> README.md
git add README.md
bash "$classifier" --cached
git mv docs/wiki/guide.md "docs/renamed guide.md"
git commit -qam prose
bash "$classifier" HEAD^ HEAD
expect_full missing-ref HEAD
git rm -q 'docs/renamed guide.md'
bash "$classifier" --cached
git mv app/game docs/game.md
expect_full --cached
git reset -q --hard HEAD
git mv README.md app/README.md
expect_full --cached
git reset -q --hard HEAD
touch docs/fixture.json
git add docs/fixture.json
expect_full --cached
