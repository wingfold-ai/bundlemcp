# Design

## Context

- **End-to-end tests** live in `apps/web/tests/` and run against the compose stack with one worker. A scenario
  is `test(testTitle("E2E-NN"), …)` whose body hands a list of `given`/`when`/`then` steps to `steps.play`
  (`tests/gherkin.ts`). `tests/spec-map.json` gives every scenario its id, slug, title and the requirements it
  verifies. `PW_VIDEO=1` records a video per test for the internal gallery (`stage-recordings.mjs`). That gallery is
  meant for reviewers, not readers, and stays as it is.
- **Docs screenshots** are taken by hand-run specs in `apps/web/docs-screenshots/` into
  `docs/public/screenshots/`. They are light only, and nothing re-takes them.
- **Colour scheme.** The admin app follows the browser's colour scheme: Nuxt UI's colour mode defaults to `system`,
  and `main.css` has a `.dark` palette. The docs site is VitePress, whose theme toggle sets `isDark`.
- **Prior art.** fan-flash (`web/e2e/flows/`) and markoto (`tests/e2e/fixtures/flow.ts`,
  `docs/contributing/flow-docs.md`) record flows the same way. Both use an approach/outcome manifest with chapter and
  narration entries, content-hashed frames, a `.passed` sentinel, a publisher that keeps frames that look the same, and
  a player with a gliding cursor. markoto records light and dark variants as separate Playwright projects. This change
  ports that design. Where the two differ, the choice is noted below.

No layer of the Python package changes. The only Python addition is a hermetic test in
`packages/bundlemcp/tests/infrastructure/`, beside the other docs checks, which reads files only.

## Goals / Non-Goals

**Goals:**

- One test run both proves a task works and renews its slideshow in both colour schemes.
- A slideshow is written into an ordinary end-to-end scenario, inside its gherkin steps, with no second script to
  keep in sync.
- No new npm or Python dependency.

**Non-Goals:**

- Mobile variants. The admin app is a desktop tool; one 1280×800 viewport is enough.
- Replacing `docs-screenshots/` or the video gallery. The README and quickstart screenshots stay as they are.
- Translations. The docs are English only.
- Running slideshow tests on pull requests separately from the e2e suite. They run inside it.

## Decisions

### D1. A tag turns a scenario into a slideshow; a `slides` fixture writes its captions

A slideshow test is an ordinary scenario with `{ tag: "@slideshow" }`. It takes a `slides` fixture next to `steps`
and `page`. Inside its step bodies, the caption calls do the work: `slides.click(caption, locator, { result, ready,
highlights, hero })`, `slides.fill(…)`, `slides.select(…)`, `slides.check(…)`, `slides.shot(caption, …)`,
`slides.heading(text)`, `slides.narrate(text)`, `slides.volatile(locator)` and `slides.expectServerError(pattern)`.

The fixture records only when the running test carries the tag (`testInfo.tags`). In any other test the same calls
click, type and assert, and record nothing, so an error-path test may use them without being published.

*Alternatives.*

- A separate flow spec next to each scenario (fan-flash). It duplicates the steps and drifts.
- Turning every gherkin step into a slide automatically. Gherkin text is written for reviewers ("Given the admin on
  the servers page"), not for operators, and a step usually holds several screens.
- A Playwright annotation instead of a tag. Projects can `grep` tags but not annotations, and D2 needs the grep.

### D2. Three Playwright projects; light and dark are separate runs

`playwright.config.ts` defines three projects:

- `e2e`: every test except `@slideshow`, as today.
- `slides-light`: only `@slideshow` tests, `colorScheme: "light"`.
- `slides-dark`: only `@slideshow` tests, `colorScheme: "dark"`.

The slideshow projects use a 1280×800 viewport. The fixture also seeds `localStorage["nuxt-color-mode"]` with the
project's scheme before any page opens, so a stored preference cannot override it (markoto does the same).
`npx playwright test` runs all three, one worker in sequence. A slideshow test therefore asserts its task twice, and
each run writes its own variant.

*Alternative.* Flip the colour mode mid-test and screenshot each screen twice. That halves the run time, but a dark
variant would never be asserted on its own, and a theme switch with a transition can be caught half-drawn.

### D3. The recording

Each run writes `apps/web/slides-output/<slug>/<theme>/` (git-ignored). A run deletes that directory first.

- `manifest.json`: `version`, `slug`, `id` (E2E-NN), `title` (from the scenario map), `theme`, `viewport`, and
  `entries`. An entry is `chapter` or `narration` (text only), `approach` (`file`, `caption`, `path`, `target` box,
  `volatile` boxes) or `outcome` (`file`, `caption`, `path`, `highlights` with labels, `hero`, `volatile` boxes).
- `NN.png`: PNG screenshots, deduplicated by SHA-256 so each distinct screen is stored once.
- `.passed`: written at teardown only when the test passed and no failure signal fired.

The slug is the scenario's slug in `spec-map.json`, looked up by the E2E id in the title. Scenario titles carry the
id and change wording, so the slug is the stable name. A slideshow test without a map entry fails at its first
caption call.

Before every shot the fixture waits for the network to go idle, fonts to load and visible images to finish. It
scrolls the target to the centre of the viewport, then takes the screenshot with animations disabled and the caret
hidden. Paths have ids replaced by `…`, as in both prior arts.

Failure signals, checked before every shot and at teardown:

- a 5xx from the web or gateway origin that `expectServerError` did not declare;
- a highlight or target that is not visible.

*Alternative.* WebP at capture time. That needs an encoder in the test process; D4 encodes once at publish instead.

### D4. Publishing in Chromium, without an image library

`node tests/slideshow/publish.mjs` (`npm run slides:publish`) does the following:

1. Collects the slugs embedded in `docs/**/*.md` by `<SlideShow id="…" />`.
2. For each embedded slug and theme whose recording has `.passed`, encodes every frame to lossless WebP
   in a headless Chromium page via `canvas.convertToBlob` (quality 1). A lossy encoding was tried first: it smears
   light text on a dark background so much that an unchanged dark frame never compared as the same, and flat admin
   screens are smaller lossless anyway.
3. Compares each new frame with the published frame at the same entry index using the markoto rule. The two frames are
   the same size, and no 16×16 square, on four grids shifted by 8 px, holds 24 or more pixels whose channels moved by
   more than 24. The volatile boxes of both frames are excluded from the comparison. A frame that looks the same keeps
   the published file.
4. Writes the manifest only when it changed beyond file names.
5. Removes slugs that no page embeds and frames that no entry references.

A variant without `.passed` is left untouched. `--summary FILE` writes kept, replaced, added and removed counts for the
pull request body.

The comparison is a pure function over two RGBA arrays, `framesLookSame`. It lives in
`tests/slideshow/frame-compare.ts`, is serialized into the page for the decode, and has its own vitest unit test.

*Alternatives.*

- `sharp` or `pngjs` + `pixelmatch` (fan-flash, markoto). Both are new dependencies, and Playwright's Chromium already
  decodes and encodes both formats.
- Compare by hash. Two runs never paint a screen byte for byte alike, so every frame would be replaced on every run.

### D5. The player is a VitePress theme component

`docs/.vitepress/theme/SlideShow.vue` is registered globally in `theme/index.ts`, so a page writes
`<SlideShow id="register-an-upstream-server" />`.

- **Data.** It fetches `withBase('/slides/<id>/<theme>/manifest.json')`, where the theme follows `useData().isDark`.
  On a switch it refetches and keeps the step index, since both variants record the same entries.
- **Steps.** `slideshow-steps.ts` folds chapter and narration entries into the next shot, as fan-flash's `flowSteps`
  does.
- **Display.** A browser frame with dots and an address bar (markoto's FlowFrame), the screenshot with highlights,
  and a cursor (an SVG arrow) that glides with a CSS transition to the centre of each approach target. A ring pulse
  plays at the target. Highlights, the ring and the labels use the site's teal (`--vp-c-brand-1`).
- **Text and controls.** Caption, chapter and narration in an `aria-live` panel on the screenshot, as in a video's
  subtitles. It sits at the bottom unless that covers more of the click target or the highlights than the top would
  (`captionSide`, the target weighing four times a highlight), and its type scales with the frame (container query
  units). The text types in while the cursor glides; a fill step then types its value into the field, drawn over the
  screenshot in the field's recorded font, colour and background with a blinking caret. Under reduced motion both show
  at once, and autoplay waits for the typing to finish. Password fields record no value. Previous / play / next and a
  step count below the frame. Arrow keys when focused and swipe on the frame. A step list where each step jumps to
  itself.
- **Playback.** Autoplay via `IntersectionObserver` at 50% visibility, never under `prefers-reduced-motion`, and held
  for good after any control is used.
- **Fallback.** The component renders on the client only (`ClientOnly`). A missing manifest shows "This walkthrough
  has not been recorded yet" rather than breaking the page. The hermetic test (D6) keeps that from shipping.

Colours come from the VitePress theme variables, with the brand teal for cursor and highlights, so both themes read.

### D6. The hermetic check

`packages/bundlemcp/tests/infrastructure/test_docs_slideshows.py` scans `docs/**/*.md` (outside `node_modules`,
`.vitepress` and `adr`) for `<SlideShow id="…" />`. It fails when:

- an embedded id lacks `docs/public/slides/<id>/{light,dark}/manifest.json`;
- a manifest's `slug`, `theme` or `version` is wrong, or its `id` is not a scenario of `apps/web/tests/spec-map.json`
  whose slug is the id;
- a manifest names a file that does not exist;
- a published slug is embedded by no page.

It runs in the default `pytest` run, so it is a CI gate without a new tool.

### D7. CI keeps every run's recordings and proposes them from `main`

The integration job already runs `npx playwright test`. It additionally uploads `apps/web/slides-output`
(`if: always()`) as the `slides-output` artifact, so a pull request's reviewer can download the new slides.

A new workflow, `publish-slides.yml`, runs on `workflow_run` of CI on `main` (any conclusion except cancelled) or
by hand with a run id. It does the following:

1. Downloads that artifact.
2. Runs `npm run slides:publish -- --summary`.
3. When `docs/public/slides` changed, force-pushes the branch `docs/slides` and opens or updates one pull request,
   using `GITHUB_TOKEN` with `contents: write` and `pull-requests: write`.
4. Otherwise closes an open slides pull request.

A pull request opened by `GITHUB_TOKEN` does not trigger CI. The workflow says so in the pull request body; a
maintainer re-runs CI by hand or pushes an empty commit. markoto avoids this with a GitHub App, which this repository
does not have.

*Alternative.* Fail CI when the published slides differ from a fresh recording. Rendering differs between a laptop
and the runner (fonts, GPU), so the check would fail with no real change. A proposal pull request records the
difference without blocking anyone.

### D8. The first four slideshows are new scenarios, not rewrites

E2E-46 to E2E-49 go in `tests/slideshows.spec.ts`:

- register an upstream server;
- compose a bundle;
- publish it through an API-key endpoint;
- call a tool in the inspector.

Each uses fixed names (`toolbox`, `assistant-tools`, `assistant`), cleans up before and after, and starts from the
seeded echo upstream. The existing E2E-03 and the others keep their reviewer-facing gherkin and their edge cases.
Numbers 43–45 are left free because the `feat/mcp-mocking` branch uses them.

*Alternative.* Tag the existing E2E-03 and friends. Their names carry `Date.now()` and `e2e-` prefixes, and they
mix edge cases into the happy path, which is exactly what a slideshow must not show.

## Risks / Trade-offs

- **[A slideshow test runs twice, which lengthens the e2e job]** → Four short scenarios, about 20 s each per scheme.
  Edge cases stay in the single `e2e` project.
- **[Rendering differs between machines, so frames churn]** → The tolerant comparison (D4), volatile boxes, and
  publishing only from CI on `main`, so one machine type paints every published frame.
- **[The slides pull request does not trigger CI]** → Documented in its body (D7). It changes only static files,
  which the docs build and the hermetic check (run by any later CI) cover.
- **[The repository grows with screenshots]** → Lossless WebP of a 1280×800 admin screen is 60–200 KB. The first four
  slideshows publish 58 frames in 9.6 MB. Unchanged frames keep their bytes (three recordings in a row republished
  nothing once timestamps, durations and a discovery race were handled), so history grows only with real changes. The
  published site is checked against a 100 MB guard (GitHub Pages, DOC-6), which leaves room for many more slideshows.
- **[A caption claims something the screenshot does not yet show]** → `ready` and `expect` before every outcome
  shot (D1). The contributor page makes it a rule.

## Migration Plan

Additive. Until the first publish, the embedding pages would fail the hermetic check. So the first recordings are
published in the same branch that adds the embeds, recorded against the local compose stack. CI then proposes updates
from `main`. Rollback is deleting the embeds and `docs/public/slides/`.
