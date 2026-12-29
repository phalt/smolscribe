---
title: Release smolscribe
description: Release a new version of smolscribe to GitHub, the docs site, PyPI and the installer.
output_path: logs/release-<VERSION>.md
inputs:
  - name: VERSION
    description: The version to release, e.g. 0.1.0
    pattern: '^\d+\.\d+\.\d+$'
  - name: UV_PUBLISH_TOKEN
    description: PyPI API token for smolscribe
    secret: true
---

# 📝 Releasing smolscribe

smolscribe is released with [rundot](https://github.com/phalt/rundot), which runs this runbook:

```sh
uv tool install rundot
rundot check PUBLISHING.md
rundot PUBLISHING.md --dry
rundot PUBLISHING.md
```

You can also do the steps by hand. Each step gives its commands in the order they run.

Run it on the Mac, in a terminal app that has the Microphone and System Audio Recording permissions. The live check needs them. [SETUP.md](SETUP.md) tells you how to give them, and how to set up the domains, GitHub Pages and PyPI one time.

Before you start, change the `## Unreleased` heading at the top of `CHANGELOG.md` to `## <version>`, and copy the file to `docs/CHANGELOG.md`. The version commit includes that change.

The tag is `v<version>`, as the handoff (§18.1) says. The installer accepts `0.1.0` and `v0.1.0`.

Each run is recorded in `logs/release-<version>.md`. Git ignores that folder.

**TODO: the release workflow.** `.github/workflows/release.yml` is not built yet (plan.md, P15). It will build on a `v*` tag, publish to PyPI with trusted publishing, and send the `smolscribe-release` dispatch to phalt/smolscribe.dev (D43). When it lands, the "Release to PyPI" and "Deploy the site" steps change to "wait for the release workflow", and the `UV_PUBLISH_TOKEN` input goes.

## Check before releasing

Release from an up-to-date `main`. Only the changelog can have changes that are not committed. The version must not have a tag yet.

```sh run
git switch main
git pull origin main
git fetch --tags

if [ -n "$(git status --porcelain -- . ':!CHANGELOG.md' ':!docs/CHANGELOG.md' ':!logs')" ]; then
  echo "Commit or stash these changes first:"
  git status --short
  exit 1
fi
if git rev-parse --quiet --verify "refs/tags/v<VERSION>" > /dev/null; then
  echo "Tag v<VERSION> already exists"
  exit 1
fi
if ! grep -qx "## <VERSION>" CHANGELOG.md; then
  echo "CHANGELOG.md has no '## <VERSION>' section"
  exit 1
fi
if ! cmp -s CHANGELOG.md docs/CHANGELOG.md; then
  echo "docs/CHANGELOG.md is not the same as CHANGELOG.md"
  exit 1
fi
if [ ! -f install.sh ]; then
  echo "install.sh is not on main"
  exit 1
fi
```

## Update the version

`pyproject.toml` has the only copy of the version. `uv version` sets it and updates `uv.lock`.

Some docs screenshots and clips show the version, so `make docs-media` makes them again (about 4 minutes). `make check` fails when they show the old version. When a release PR already set the version, this step changes nothing.

```sh run
if [ "$(uv version --short)" != "<VERSION>" ]; then
  uv version <VERSION>
  make docs-media
fi
uv run smolscribe --version
```

## Commit the version

The `main-protection` ruleset needs signed commits, so the commit is signed. The commit comes before the checks, so the checks test the commit that you push.

When the version and changelog are already committed, there is nothing to commit. That is true when you run a failed release again after this step.

```sh run
if git diff --quiet HEAD; then
  echo "Nothing to commit"
else
  git commit -S -am "version <VERSION>"
fi
```

## Run the checks

`make check` runs every check: ruff, ty, import-linter, the strict docs build, the docs media check and pytest. CI runs only `make check-fast`. The Linux test skips on the Mac.

`make check` records the commit that it passed on. The pre-push hook does not run the checks again for that commit, or for a tag or the docs push.

```sh run
make check
```

## Check the Mac

The tests use fake audio. This step checks the real microphone, the real system audio tap and the real speech model.

```sh run
uv run smolscribe doctor
```

```confirm
Do one live meeting with the app (uv run smolscribe):

1. Press m, answer y to the two consent questions.
2. Play a video with speech, and speak into the mic for about 30 seconds.
3. Press n and add a note. Press b and add a bookmark.
4. Press space and stop. Process the session and write the note.

The note must have your speech, the video's speech, the note and the bookmark.
```

## Push

The push goes direct to `main` with your admin bypass.

```sh run
git push origin main
```

## Tag the release

The tag is a plain git tag, as in rundot and zoetty. Your git config decides whether it is signed. A tag from a run that stopped after this step is kept.

```sh run
if ! git rev-parse --quiet --verify "refs/tags/v<VERSION>" > /dev/null; then
  git tag v<VERSION>
fi
git push origin v<VERSION>
```

## Create the GitHub release

These are the release notes, from `CHANGELOG.md`:

```python run
import os
import re
from pathlib import Path

version = re.escape(os.environ["VERSION"])
changelog = Path("CHANGELOG.md").read_text()
notes = re.search(rf"^## {version}\n(.*?)(?=^## |\Z)", changelog, re.MULTILINE | re.DOTALL)
print(notes.group(1).strip())
```

```confirm
Create a release on GitHub from tag v<VERSION>:
https://github.com/phalt/smolscribe/releases/new?tag=v<VERSION>

Paste the release notes above, and mark it as the latest release.
```

## Publish the documentation

The `deploy-docs` workflow deploys the docs on each push to `main`, so the push above starts it. GitHub Pages serves them at docs.smolscribe.dev.

```confirm
Wait until the deploy-docs run for the version commit is green:
https://github.com/phalt/smolscribe/actions/workflows/deploy-docs.yml

If it failed, run `make deploy-docs` in another terminal. It builds the docs and pushes them to the `gh-pages` branch.
```

## Release to PyPI

`uv publish` uploads all files in `dist/`, so delete the folder first.

```sh run
rm -rf dist
# uv publish reads the token from $UV_PUBLISH_TOKEN.
make release
```

## Deploy the site

The site at smolscribe.dev serves `install.sh` from the latest GitHub release. The `pages` workflow in phalt/smolscribe.dev copies it. It reads this repo with the `SMOLSCRIBE_READ_TOKEN` secret.

The release workflow will start this deploy with a `smolscribe-release` dispatch. Until then, start it by hand:

```confirm
Run the pages workflow with ref v<VERSION>:
https://github.com/phalt/smolscribe.dev/actions/workflows/pages.yml

Click "Run workflow", type v<VERSION> in the ref field, and wait until the run is green.
```

The site must now serve the tagged `install.sh`:

```sh run
if curl -fsSL https://smolscribe.dev/install.sh | cmp -s - <(git show v<VERSION>:install.sh); then
  echo "smolscribe.dev serves install.sh from v<VERSION>"
else
  echo "smolscribe.dev does not serve install.sh from v<VERSION>"
  exit 1
fi
```

## Check the install

Install the new version with the curl installer, as a user does. This replaces your `smolscribe` tool with the PyPI release. PyPI can take a minute to show a new version.

```sh run
curl -fsSL https://smolscribe.dev/install.sh | sh -s -- <VERSION>
~/.local/bin/smolscribe --version
```
