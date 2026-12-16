#!/bin/sh
# Claude Code cloud sessions: turn on the pre-push hook, and set up the Linux audio tests that it runs (D51, plan L6).
set -e
cd "${CLAUDE_PROJECT_DIR:-.}"

git config core.hooksPath scripts/hooks

if [ "${CLAUDE_CODE_REMOTE:-}" != true ]; then
    exit 0
fi

sh scripts/linux-test-setup.sh packages
# The model is 2.5 GB. It downloads in the background, so the session starts at once. `make test-linux` waits for it.
nohup sh scripts/linux-test-setup.sh model > /tmp/smolscribe-model.log 2>&1 &
