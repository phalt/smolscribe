---
title: Set up smolscribe's hosting and Mac
description: One-time setup for the branch rules, GitHub Pages, the smolscribe.dev DNS, PyPI and the Mac permissions.
output_path: logs/setup.md
---

# 🛠️ Setting up smolscribe

Do these steps one time, before the first release. [PUBLISHING.md](PUBLISHING.md) needs all of them. Run this runbook with [rundot](https://github.com/phalt/rundot):

```sh
rundot SETUP.md
```

You can also do the steps by hand. If one is already done, check it and go on.

These are the parts:

| Part | Where | Served at |
|---|---|---|
| App and docs source | phalt/smolscribe | |
| Docs site | `gh-pages` branch of phalt/smolscribe, from the `deploy-docs` workflow | docs.smolscribe.dev |
| Marketing site and `install.sh` | phalt/smolscribe.dev, from its `pages` workflow | smolscribe.dev |
| Package | PyPI project `smolscribe` | pypi.org/project/smolscribe |
| DNS | Cloudflare, zone `smolscribe.dev` | |

## Set the branch rules

phalt/smolscribe uses the `main-protection` ruleset, the same as zoetty. It applies to the default branch:

- No deletion and no force push.
- Changes come in a pull request with 1 approval. All review threads are resolved. Squash or rebase merge only.
- Linear history.
- Signed commits.
- The `test` check (the `ci` workflow's job) passes on a branch that is up to date with `main`.
- Repository admins can bypass the ruleset. The release runbook pushes the version commit and tag with this bypass.

```confirm
Open https://github.com/phalt/smolscribe/settings/rules and make sure
main-protection is active, with the rules above.
```

## Set up the docs site

The `deploy-docs` workflow runs `make deploy-docs` on each push to `main`. It pushes the built docs to the `gh-pages` branch. `docs/CNAME` holds `docs.smolscribe.dev`, so each deploy keeps the custom domain.

```confirm
Open https://github.com/phalt/smolscribe/settings/pages and set:

- Source: Deploy from a branch
- Branch: gh-pages, folder / (root)
- Custom domain: docs.smolscribe.dev

GitHub Pages on a private repo needs GitHub Pro (D14).
```

## Set up the marketing site

The `pages` workflow in phalt/smolscribe.dev builds `site/` and adds `install.sh` from the latest smolscribe release. It runs on a push to `main`, by hand, and on a `smolscribe-release` dispatch.

```confirm
Open https://github.com/phalt/smolscribe.dev/settings/pages and set:

- Source: GitHub Actions
- Custom domain: smolscribe.dev
```

While phalt/smolscribe is private, the workflow reads `install.sh` with a token.

```confirm
Make a fine-grained token at https://github.com/settings/personal-access-tokens/new:

- Repository access: only phalt/smolscribe
- Permissions: Contents, read-only

Add it as the secret SMOLSCRIBE_READ_TOKEN at
https://github.com/phalt/smolscribe.dev/settings/secrets/actions

Put the token's expiry date in your calendar. The site deploy fails when the token expires.
When phalt/smolscribe is public, delete the secret.
```

## Verify the domain on GitHub

Verify `smolscribe.dev` on your account before you add the DNS records. Then nobody else can use the domain or its subdomains for a GitHub Pages site.

```confirm
Open https://github.com/settings/pages, click "Add a domain" and type smolscribe.dev.
Add the TXT record that GitHub shows (_github-pages-challenge-phalt) in Cloudflare, then click "Verify".
```

## Add the DNS records

Add these records in Cloudflare, in the `smolscribe.dev` zone. Set the proxy status of each record to **DNS only** (grey cloud). GitHub cannot issue the HTTPS certificate through the Cloudflare proxy.

| Type | Name | Content |
|---|---|---|
| A | `@` | `185.199.108.153` |
| A | `@` | `185.199.109.153` |
| A | `@` | `185.199.110.153` |
| A | `@` | `185.199.111.153` |
| AAAA | `@` | `2606:50c0:8000::153` |
| AAAA | `@` | `2606:50c0:8001::153` |
| AAAA | `@` | `2606:50c0:8002::153` |
| AAAA | `@` | `2606:50c0:8003::153` |
| CNAME | `docs` | `phalt.github.io` |

Point `docs` at `phalt.github.io`, not at the repo or at `smolscribe.dev`. Do not add a wildcard record. Delete other A, AAAA or CNAME records on `@` and `docs`.

```confirm
Add the records above in Cloudflare: https://dash.cloudflare.com
```

DNS can take up to 24 hours. This check passes when Cloudflare serves the records:

```sh run
apex=$(dig +short smolscribe.dev A | sort | tr '\n' ' ')
docs=$(dig +short docs.smolscribe.dev CNAME)
echo "smolscribe.dev A: $apex"
echo "docs.smolscribe.dev CNAME: $docs"
if [ "$apex" != "185.199.108.153 185.199.109.153 185.199.110.153 185.199.111.153 " ]; then
  echo "smolscribe.dev does not point at GitHub Pages yet"
  exit 1
fi
if [ "$docs" != "phalt.github.io." ]; then
  echo "docs.smolscribe.dev does not point at phalt.github.io yet"
  exit 1
fi
```

## Turn on HTTPS

GitHub issues a certificate for each custom domain after the DNS check passes. This can take up to 24 hours.

```confirm
In the Pages settings of both repos, turn on "Enforce HTTPS":

- https://github.com/phalt/smolscribe/settings/pages
- https://github.com/phalt/smolscribe.dev/settings/pages
```

```sh run
curl -fsSI https://smolscribe.dev | head -n 1
curl -fsSI https://docs.smolscribe.dev | head -n 1
curl -fsSL https://smolscribe.dev/install.sh | head -n 1
```

## Set up PyPI

The name `smolscribe` was free on 2026-12-13. The first upload makes the project.

```confirm
For the first release, make an API token at https://pypi.org/manage/account/token/
with the scope "Entire account". A project-scoped token needs the project to exist.

After the first release, delete it and make a token with the scope "Project: smolscribe".
```

**TODO: trusted publishing.** The release workflow is not built yet (plan.md, P15). When it is, add a trusted publisher at https://pypi.org/manage/project/smolscribe/settings/publishing/ with owner `phalt`, repository `smolscribe`, workflow `release.yml` and environment `pypi`. Then delete the API token.

## Give the terminal its permissions

smolscribe runs in your terminal app, so macOS gives the permissions to the terminal app. Each terminal app (Terminal, iTerm2, Ghostty, the VS Code terminal) needs its own.

```confirm
In System Settings > Privacy & Security, turn on your terminal app in:

- Microphone. macOS asks the first time you record.
- Screen & System Audio Recording, under "System Audio Recording Only".
  macOS does not always ask. Add the terminal app with +.

Then quit the terminal app and open it again.
```

Without System Audio Recording, the call audio is silent and macOS shows no error. Doctor reads the permission and shows "Allowed", "Not allowed" or "Not asked yet". It exits with code 1 when a check fails.

```sh run
uv run smolscribe doctor
```
