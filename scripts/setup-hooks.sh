#!/bin/sh
# Enable the shared git hooks in .githooks for this clone (run once per clone)
set -e
cd "$(git rev-parse --show-toplevel)"
git config core.hooksPath .githooks
echo "git hooks enabled: core.hooksPath = $(git config core.hooksPath)"
