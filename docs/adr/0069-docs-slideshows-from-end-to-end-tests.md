# ADR-0069: Docs slideshows are recorded by end-to-end tests, in light and dark

**Status:** accepted · **Date:** 2026-12-05

## Context

The manage guides explain the admin app in prose and in screenshots taken by hand-run specs
(`apps/web/docs-screenshots/`). Nobody re-takes them when a page changes, so they drift from the app and nothing
notices. The end-to-end tests already drive each of those tasks through the real app and assert every step. Two
sibling projects record their user documentation from such tests: markoto's flow docs and fan-flash's help flows,
which followed markoto. Both record captioned screenshots with click targets and highlights, publish only recordings
whose test passed, and play them in a slideshow with a gliding cursor.

## Decision drivers

- One run proves a task works and renews its explanation, so the docs cannot drift without a test noticing.
- The documentation site has a light and a dark theme, and its pictures should match the one the reader chose.
- The explanation sits in the test that asserts it, not in a second script.
- No new dependency, and no CI check that fails because two machines render fonts differently.

## Decision

- **A tag makes a scenario a slideshow.** An end-to-end scenario tagged `@slideshow` writes its captions through a
  `slides` fixture (`slides.click(caption, locator, { result, ready, highlights })`, `slides.shot`, ...). Each call
  also performs and asserts its step. The same calls in an untagged test only act and assert, so edge-case tests are
  written the same way and never published. The scenario map gives a slideshow its slug.
- **One Playwright project per colour scheme.** `slides-light` and `slides-dark` run only the tagged tests; `e2e` runs
  the rest. Each scheme is asserted on its own and records its own variant.
- **Publishing encodes and compares in Playwright's Chromium.** WebP encoding and the pixel comparison (markoto's 16×16
  square rule, outside volatile boxes) run in a headless page, so no image library is added. A frame that looks the same
  keeps its published bytes, and a variant whose test failed keeps its published frames.
- **CI proposes, it does not block.** Every run uploads its recordings. A workflow turns a run on `main` into one pull
  request on `docs/slides`. A hermetic test fails when a page embeds a slideshow that is not published in both
  schemes.
- **A VitePress component plays them.** `<SlideShow id>` shows the variant of the site's theme and follows the theme
  toggle.

## Alternatives considered

- **Separate flow specs next to the scenarios** (fan-flash). They repeat the steps and drift from the assertions.
- **Every gherkin step becomes a slide.** Gherkin text is written for reviewers, not operators, and a step often spans
  several screens.
- **Screenshot each screen twice with a theme switch mid-test.** It halves the run time, but the dark variant is never
  asserted on its own, and a transition can be caught half-drawn.
- **`sharp`, or `pngjs` with `pixelmatch`** (fan-flash, markoto). They add dependencies for what the shipped Chromium
  already does.
- **Fail CI when published frames differ from a fresh run.** Rendering differs between a laptop and the runner, so the
  check would fail without a real change.

## Consequences

### Positive

- A guide's slideshow shows the released app in the reader's theme, and changes when the app changes.
- A changed page or broken step fails the test that would have re-recorded it.
- Contributors write one scenario, with captions beside the assertions.

### Trade-offs

- Each slideshow test runs twice, lengthening the e2e job.
- A pull request opened with `GITHUB_TOKEN` does not trigger CI, so the slides pull request needs a manual CI run.
- Published screenshots add a few megabytes to the repository, growing only when a frame visibly changes.
