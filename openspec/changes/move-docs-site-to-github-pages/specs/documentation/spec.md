# Spec Delta

## MODIFIED Requirements

### Requirement: DOC-6 Published site
Every push to `main` that touches `docs/` MUST build the site and deploy it to GitHub Pages
(`.github/workflows/publish-docs.yml`), which serves it at `https://bundlemcp.dev` over HTTPS only, with clean URLs and
`404.html`. The built site must stay at or under 100 MB, a guard against an accidental large file far below Pages'
1 GB; CI checks this on every pull request and again before each deploy. The published build alone loads cookieless
Plausible analytics (self-hosted, in Switzerland), enabled by the `DOCS_PLAUSIBLE_SCRIPT_URL` repository variable; local
builds, CI and forks load no tracking script. The site has no password gate.

#### Scenario: Oversized site fails before upload
- **WHEN** the built site exceeds 100000000 bytes
- **THEN** the CI `docs` job on the pull request fails, and the publish workflow stops before the deploy

#### Scenario: Local build carries no analytics
- **WHEN** the site is built without `DOCS_PLAUSIBLE_SCRIPT_URL` set
- **THEN** no Plausible script tag is emitted

#### Scenario: Password gate follows the secrets
- **GIVEN** `DOCS_AUTH_USER` and `DOCS_AUTH_PASSWORD` are set
- **WHEN** the publish workflow runs
- **THEN** it reads neither, and the published site answers without asking for credentials, as GitHub Pages has no
  password gate
