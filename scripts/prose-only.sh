#!/usr/bin/env bash
# Success means the diff is nonempty and every changed path is recognized prose.
# --no-renames ensures both sides of a move are classified.
set -u
if [[ $# == 1 && $1 == --cached ]]; then
    comparison=(--cached)
elif [[ $# == 2 ]]; then
    comparison=("$1" "$2")
else
    exit 2
fi

git diff --quiet --no-renames "${comparison[@]}" -- && exit 1
[[ $? == 1 ]] || exit 2
git diff --quiet --no-renames "${comparison[@]}" -- . \
    ':(top,exclude)README.md' ':(top,exclude)SECURITY.md' \
    ':(top,exclude)AGENTS.md' ':(top,glob,exclude)docs/**/*.md'
