# Proposal: Move the documentation site to GitHub Pages

## Why

The site is hosted on Infomaniak's Starter plan, whose quota is 10 MB. The built site is already 9.5 MB of the 9.6 MB
the CI allows, and the slideshows the guides are about to embed add 9.9 MB on their own, so no compression makes them
fit. GitHub Pages serves a site up to 1 GB from the repository's own Actions, with HTTPS and a CDN, at no cost for a
public repository; the repository is public.

## What Changes

- `publish-docs.yml` deploys the built site to GitHub Pages instead of uploading it to Infomaniak by FTP. The FTP
  secrets and variables are no longer read.
- The size limit becomes a guard against an accidental large file instead of a quota: 100 MB, far below Pages' 1 GB.
- `docs/public/.htaccess` and the optional password gate (`DOCS_AUTH_USER`, `DOCS_AUTH_PASSWORD`) go away: Pages reads
  no `.htaccess`. Pages redirects HTTP to HTTPS and `www.bundlemcp.dev` to `bundlemcp.dev`, and serves clean URLs and
  `404.html` by itself.
- `bundlemcp.dev` points at GitHub Pages. `bundlemcp.com` and `www.bundlemcp.com` stay on the Infomaniak hosting, whose
  last uploaded `.htaccess` keeps redirecting them to `https://bundlemcp.dev`.

## Capabilities

### Modified Capabilities

- `documentation`: DOC-6 (the published site) is hosted on GitHub Pages, with a 100 MB size guard and no password gate.

## Impact

- `.github/workflows/publish-docs.yml`, `.github/workflows/ci.yml`, `docs/public/.htaccess`,
  `docs/.vitepress/basic-auth.htaccess`, `docs/README.md`.
- Outside the repository: GitHub Pages enabled with GitHub Actions as its source and `bundlemcp.dev` as its custom
  domain; the `bundlemcp.dev` DNS records at Infomaniak.
- Assets lose the year-long `Cache-Control` the `.htaccess` set for `/assets/`: Pages caches every file for 10 minutes.
