# Tasks

## 1. Recording slideshows from end-to-end tests

- [x] 1.1 Add `apps/web/tests/slideshow/recorder.ts`: the manifest types, the content-hashed PNG store, the id-free
  path, and `finish(passed)` writing `manifest.json` and `.passed`. Covered by a vitest unit test under
  `apps/web/unit/slideshow/` (dedup, path, manifest shape).
- [x] 1.2 Add `apps/web/tests/slideshow/fixture.ts`: a `test` that extends the gherkin `test` with a `slides` fixture
  (`click`, `fill`, `select`, `check`, `shot`, `heading`, `narrate`, `volatile`, `expectServerError`). It records only
  for `@slideshow` tests, settles the page before each shot, checks the 5xx signal, and resolves the slug from
  `spec-map.json`. Verify: `npx playwright test --list` lists the slideshow tests in the slideshow projects only.
- [x] 1.3 Split `apps/web/playwright.config.ts` into the `e2e`, `slides-light` and `slides-dark` projects, seed the
  colour mode, git-ignore `apps/web/slides-output/`, and add the `slides:publish` script. Verify: `--list` shows each
  existing test once, in `e2e`.

## 2. Publishing

- [x] 2.1 Add `apps/web/tests/slideshow/frame-compare.ts` (`framesLookSame` with volatile boxes), with a vitest unit
  test: anti-aliasing noise and a change inside a volatile box count as the same; a changed word or a different size
  do not.
- [x] 2.2 Add `apps/web/tests/slideshow/publish.mjs`: collect embedded ids, encode to WebP and compare in Chromium,
  keep same-looking frames, rewrite changed manifests, remove orphans, skip variants without `.passed`, and write
  `--summary`. Verify on a recorded run: a second publish of the same output reports every frame as kept.
- [x] 2.3 Add `packages/bundlemcp/tests/infrastructure/test_docs_slideshows.py`, with test names citing DOC-25.
  Cases: an embed without both variants, a manifest naming a missing file, a manifest whose id is not in the scenario
  map, and an unembedded published slug, each checked against temporary trees as well as the real `docs/`. Verify:
  `uv run pytest -q packages/bundlemcp/tests/infrastructure/test_docs_slideshows.py`.

## 3. The player

- [x] 3.1 Add `docs/.vitepress/theme/slideshow-steps.ts` (entries to steps) and `SlideShow.vue` (browser frame,
  gliding cursor, highlights, captions, controls, keys, swipe, step list, autoplay in view, reduced motion, theme
  switch, not-recorded fallback). Register it in `theme/index.ts`. Verify: `npm run build` in `docs/` passes, and the
  page plays in `vitepress dev` in both themes.

## 4. The first slideshows and their guides

- [x] 4.1 Write `apps/web/tests/slideshows.spec.ts` with E2E-46 (register an upstream server), E2E-47 (compose a
  bundle), E2E-48 (publish it through an API-key endpoint) and E2E-49 (call a tool in the inspector), each tagged
  `@slideshow` and with operator-facing captions. Add them to `tests/spec-map.json` and run `npm run test:map`.
  Verify: `npx playwright test --project=slides-light --project=slides-dark` passes against the compose stack.
- [x] 4.2 Run `npm run slides:publish`, commit `docs/public/slides/`, and embed each slideshow in
  `docs/manage/servers.md`, `bundles.md`, `endpoints.md` and `inspector.md`. Verify: the hermetic test from 2.3
  passes, and the docs build shows each slideshow.
- [x] 4.3 Document writing, running and publishing a slideshow test in `apps/web/tests/slideshow/README.md` and
  link it from `CONTRIBUTING.md`. Add ADR-0069 with its
  index and arc42 rows. Verify: `rumdl check`, `check_docs_links.py` and `check_adr_graph.py` pass.

## 5. CI

- [x] 5.1 Upload `apps/web/slides-output` as the `slides-output` artifact from the integration job, and add
  `.github/workflows/publish-slides.yml` (D7). Verify: `actionlint`, if installed, or a YAML parse, and a dry read of
  the workflow against D7.

## 6. Gates

- [x] 6.1 Run and pass `uv run pytest -q`, `uv run ruff check .`, `uv run rumdl check .`, `uv run lint-imports`, the
  four `tools/check_*.py` docs scripts, `python3 tools/check_spec_ids.py`, `openspec validate --all --strict`,
  `npx likec4 validate docs/likec4`, and in `apps/web` `npm run typecheck` and `npm test`.
