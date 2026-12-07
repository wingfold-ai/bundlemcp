# Design

## Context

The site is static files built by VitePress. Infomaniak's Apache serves them today; `docs/public/.htaccess` redirects
other host names and HTTP, maps clean URLs to `.html` files, names `404.html` and sets a year-long cache on hashed
assets. DNS for both domains is at Infomaniak. The repository is public.

## Goals / Non-Goals

**Goals:** room for the slideshows and later growth; the same address, HTTPS and clean URLs; old links keep working.

**Non-Goals:** moving `bundlemcp.com` or the mail records; a password gate (the site is public, and no `DOCS_AUTH_*`
secret is set).

## Decisions

- **Pages from Actions, not from a branch.** `actions/upload-pages-artifact` and `actions/deploy-pages` publish the
  built folder, so no build output is committed. The deploy job runs in the `github-pages` environment with
  `pages: write` and `id-token: write`; the build job keeps `contents: read`.
- **The custom domain is a repository setting**, not a `CNAME` file: a deploy from Actions ignores the file.
- **`bundlemcp.com` stays on Infomaniak.** Pages serves one custom domain plus its `www` name, so `bundlemcp.dev`
  moves and `bundlemcp.com` keeps its records. The `.htaccess` the last FTP upload left there already sends every host
  other than `bundlemcp.dev` to `https://bundlemcp.dev`, path and query kept, which is all `bundlemcp.com` needs.
- **A 100 MB guard instead of a quota.** It still catches a stray video, and leaves room for many slideshows.

## Risks / Trade-offs

- [HTTPS fails for a few minutes after the DNS switch, until Pages has issued the certificate] → Lower the records'
  TTL first, and switch at a quiet time; Pages issues the certificate once the records resolve to it.
- [Hashed assets are cached for 10 minutes instead of a year] → Repeat visits load them again; nothing breaks.
- [The Infomaniak hosting must stay for `bundlemcp.com`] → It costs what it costs today; a redirect at the registrar
  could replace it later.

## Migration Plan

1. Merge the workflow change; enable Pages with GitHub Actions as the source and run the workflow.
2. Set `bundlemcp.dev` as the custom domain.
3. At Infomaniak, replace the `bundlemcp.dev` `A` record with GitHub's four `A` and four `AAAA` records, and point
   `www.bundlemcp.dev` at `wingfold-ai.github.io`. Keep the `MX`, `TXT` and `bundlemcp.com` records.
4. Once Pages reports the certificate, enforce HTTPS, and check `https://bundlemcp.dev`, `https://www.bundlemcp.dev`
   and `https://bundlemcp.com/guide/quickstart`.

Rollback: restore the old `A` record; the site files are still on Infomaniak.
