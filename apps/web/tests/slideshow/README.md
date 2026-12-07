# Slideshows: end-to-end tests that explain

A slideshow test is an end-to-end scenario that, while it drives the admin app and asserts each step, records the task
as captioned screenshots. The manage guides on the docs site play those recordings with `<SlideShow id="…" />`, in the
reader's light or dark theme. One run proves the task works and renews its explanation. The idea comes from markoto's
flow docs and fan-flash's help flows; ADR-0069 records the decision.

## Running

Slideshow tests run against the compose stack like every other UI test (`deploy/TESTING.md`):

```sh
TUNNEL=none deploy/stack.sh up            # or: docker compose -f deploy/docker-compose.yml up -d --build
cd apps/web
npm run test:slides                       # the @slideshow tests, once in light and once in dark
npx playwright test                       # everything: the e2e project and both slideshow projects
npm run slides:publish                    # copy passed recordings that a page embeds into docs/public/slides
```

`playwright.config.ts` has three projects. `e2e` runs every test except those tagged `@slideshow`; `slides-light` and
`slides-dark` run only those, at 1280×800, with the browser in that colour scheme. Each run writes
`apps/web/slides-output/<slug>/<theme>/` (git-ignored): `manifest.json`, one PNG per distinct screen, and `.passed`
if the test passed. A run deletes its previous output first.

`npm run slides:publish` then, for every slideshow a docs page embeds and each theme whose run passed:

- encodes the screenshots as lossless WebP into `docs/public/slides/<slug>/<theme>/`;
- keeps a published screenshot byte for byte when the new one looks the same, ignoring the volatile boxes,
  anti-aliasing and a few stray pixels, so a republish changes only what a reader would see change;
- leaves a theme whose run failed as it was published;
- removes slideshows no page embeds any more.

`--summary FILE` writes the kept, replaced, added and removed counts as a Markdown table.

Look at the recording before you hand in a slideshow: `npm run docs:dev` at the repository root, then open the page
that embeds it, in both themes.

## Where the docs get them

The integration job in CI runs the whole suite, so every run records the slideshows. It uploads
`apps/web/slides-output` as the `slides-output` artifact, so a reviewer can download what a pull request recorded.
After a run on `main`, `publish-slides.yml` publishes that artifact and opens or updates one pull request on the branch
`docs/slides`. When nothing looks different, it opens none and closes a stale one.

That pull request is opened with `GITHUB_TOKEN`, which does not start CI: re-run CI on it by hand before merging.

The hermetic test `packages/bundlemcp/tests/infrastructure/test_docs_slideshows.py` fails when:

- a page embeds a slideshow that is not published in both themes;
- a manifest names a missing file, or belongs to no scenario of `tests/spec-map.json`;
- a published slideshow is embedded by no page.

## Writing a slideshow

Add the scenario to `tests/spec-map.json` like any other (its `slug` names the slideshow), tag the test, and write the
captions into its steps through the `slides` fixture:

```ts
import { SLIDESHOW_TAG, expect, given, test, then, when } from "./slideshow/fixture";

test(testTitle("E2E-47"), { tag: SLIDESHOW_TAG }, async ({ page, steps, slides }) => {
  await steps.play([
    given("the admin on the Bundles page", { req: "BND-6" }, async () => {
      await page.goto("/bundles");
      slides.heading("Create the bundle");
      slides.narrate("A bundle is the set of tools one client sees.");
    }),
    when("creating a bundle", { req: "BND-6" }, async () => {
      await slides.fill("Name the bundle", page.getByTestId("create-name"), "assistant-tools");
      await slides.click("Click Create", page.getByTestId("create-submit"), {
        ready: page.getByTestId("row-assistant-tools"),
        result: "The bundle is listed.",
        highlights: [{ label: "New bundle", locator: page.getByTestId("row-assistant-tools") }],
      });
    }),
  ]);
});
```

| Call | Does | Records (tagged tests only) |
|---|---|---|
| `slides.heading(text)` | nothing | a chapter heading |
| `slides.narrate(text)` | nothing | prose before the next shot |
| `slides.click(caption, locator, options?)` | waits for the target, clicks, waits for `ready` | an approach shot with the target; with `result`, an outcome shot |
| `slides.fill(caption, locator, text, options?)` | the same, typing `text` | the same, with `text` and the field's look, which the player types in (never a password field's) |
| `slides.select(caption, locator, value, options?)` | the same, choosing `value` | the same |
| `slides.check(caption, locator, options?)` | the same, checking a box | the same |
| `slides.step(caption, action, options?)` | runs `action` | an outcome shot |
| `slides.shot(caption, options?)` | asserts the highlights are visible | an outcome shot |
| `slides.volatile(locator)` | nothing | that part's boxes with every later shot (timestamps and `… ms` durations always are) |
| `slides.expectServerError(pattern)` | lets a 5xx matching `"STATUS METHOD /path"` pass | nothing |

`options` takes `result` (the outcome's caption), `ready` (what the outcome describes; the step waits for it),
`highlights` (`{ label, locator }`, each must be visible) and `hero` (the tangible result of the task).

In a test without the tag, every call acts and asserts exactly as above and records nothing. Edge cases and error
paths stay ordinary tests in the `e2e` project. They may use `slides` too, and are never published.

The rules:

- **Every caption is backed by an assertion.** Give an outcome its `ready`, or `expect` before a `shot`. A screenshot
  taken a moment too early shows a loading state under a caption that describes the loaded one.
- **Locators by test id or role**, never CSS. A target or highlight that is not on screen fails the test.
- **Failures are loud.** A 5xx from the web app or the gateway fails a slideshow unless declared with
  `expectServerError`.
- **Presentable, fixed data.** Name what the test creates as an operator would (`assistant-tools`, not
  `e2e-bundle-1733`), remove it before and after through `adminApi()`, and declare anything that changes from run to
  run by itself (a generated key, a duration) with `slides.volatile`, or every run would re-publish that frame.
- **One task per slideshow**, ending at a tangible result marked `hero`. Setup a reader does not need to see goes
  through the API.
- **Renaming the slug renames the slideshow**: change the page that embeds it in the same pull request.

## Captions

Captions, narration and headings are documentation for an operator:

- Name buttons and pages as the app labels them ("Click **Create**", "the **API keys** page"), never a test id,
  component or requirement code.
- An approach caption says what to do; an outcome caption says what happened or where to look.
- Leave out steps that do not move the reader toward the result.
- Don't promise what the app does not do, and don't quote what changes from run to run.

## Embedding

```md
<SlideShow id="compose-a-bundle" />
```

The player shows the recording in a browser frame with the page's address, a cursor gliding to each click, outlines
on the highlights in the site's teal, and the caption, chapter and narration on the screenshot, at the bottom or, when
that would cover what the step points at, at the top. The text types in while the cursor glides, and a fill step
types its value into the field. It has previous, play and next, the arrow keys, a
swipe, and a list of every step. It plays by itself while in view, never under reduced motion, and switches recordings
with the site's theme.
