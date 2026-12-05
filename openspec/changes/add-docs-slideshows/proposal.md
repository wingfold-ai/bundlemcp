# Proposal

## Why

The manage guides explain the admin app in prose and a handful of hand-taken screenshots (`docs/public/screenshots/`).
Nobody re-takes them when a page changes, so they drift from the app, and nothing tells anyone they have. The
end-to-end tests already drive every one of those tasks through the real app and assert each step; they could record
the explanation while they prove the feature works, as markoto's flow docs and fan-flash's help flows do.

## What Changes

- **Slideshows from end-to-end tests.** A Playwright test tagged `@slideshow` records, while it runs, a captioned
  slideshow of the task: screenshots, the target of every click (for an animated cursor), highlights on what changed,
  chapter headings and narration. Captions are written into the test through a `slides` fixture (`slides.click`,
  `slides.fill`, `slides.shot`, ...) whose calls also perform and assert the action. The same calls in an untagged test
  only act and assert, so error-path and edge-case tests stay ordinary tests.
- **Light and dark.** Every slideshow test runs twice, in a light and a dark Playwright project, and records a variant
  per color scheme. The docs player shows the variant of the reader's theme and switches with it.
- **Failure is loud.** A recording counts only if its test passed (`.passed`). A 5xx from the gateway or the web app, a
  highlight or target that is not on screen, or a caption whose `ready` element never appears fails the test.
- **Publishing.** `npm run slides:publish` copies the passed recordings that a docs page embeds into
  `docs/public/slides/<slug>/<theme>/` as WebP, keeps every frame that looks the same as the published one (pixel
  comparison outside volatile boxes), and removes slideshows no page embeds. CI uploads every run's recordings; a
  workflow turns the recordings of a run on `main` into one pull request on `docs/slides`, so the docs follow the app.
- **The player.** A `<SlideShow id="…" />` component on any docs page: a browser frame with the page's address, the
  screenshot, a cursor gliding to each click, pulsing highlights, the caption and narration as text, previous / play /
  next, keyboard and swipe, autoplay while in view and never under reduced motion, and a list of every step.
- **Checked.** A hermetic test fails when a page embeds a slideshow that is not published in both themes, when a
  manifest names a file that is missing, or when a published slideshow is embedded nowhere.
- **First slideshows.** Register an upstream server, compose a bundle, publish it through an endpoint, and call a tool
  in the Inspector, each embedded in its manage guide.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `documentation`: adds DOC-23 (slideshows recorded by end-to-end tests), DOC-24 (a variant per color scheme), DOC-25
  (publishing recorded slideshows), DOC-26 (the slideshow player) and DOC-27 (the manage guides show their tasks as
  slideshows).

## Impact

- **Web app tests:** a `slides` fixture and recorder under `apps/web/tests/slideshow/`, three Playwright projects
  (`e2e`, `slides-light`, `slides-dark`) in `apps/web/playwright.config.ts`, four new scenarios (E2E-46 to E2E-49) in
  `tests/slideshows.spec.ts` and `tests/spec-map.json`, a publish script and a vitest unit test of its frame comparison.
  No new dependency: WebP encoding and pixel comparison run in the Chromium that Playwright already ships.
- **Docs:** `SlideShow.vue` and its step logic in `docs/.vitepress/theme/`, published recordings in
  `docs/public/slides/`, embeds in `docs/manage/servers.md`, `bundles.md`, `endpoints.md` and `inspector.md`, and a
  contributor guide on writing a slideshow (`apps/web/tests/slideshow/README.md`).
- **CI:** the integration job uploads `apps/web/slides-output` as the `slides-output` artifact; a new
  `publish-slides.yml` workflow opens or updates the slides pull request from a run on `main`.
- **Gateway:** none. A hermetic test under `packages/bundlemcp/tests/infrastructure/` checks the published slideshows.
- **Decision:** [ADR-0069](../../../docs/adr/0069-docs-slideshows-from-end-to-end-tests.md).
- **Compatibility:** nothing changes for existing tests; `npx playwright test` also runs the slideshow projects.
- **Resolves:** no GitHub issue.
