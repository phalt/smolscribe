#!/bin/sh
set -e

state() { git rev-parse HEAD; git status --porcelain; }

before=$(state)
make check-fast check-slow
if [ "$(state)" = "$before" ] && [ -z "$(git status --porcelain)" ]; then
    git rev-parse HEAD > "$(git rev-parse --git-path make-check-passed)"
fi
