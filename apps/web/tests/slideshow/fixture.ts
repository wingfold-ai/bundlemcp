/**
 * The `slides` fixture: caption calls that act, assert and, in a test tagged `@slideshow`,
 * record the task as a captioned slideshow for the docs. In any other test the same calls only
 * act and assert, so an edge-case test is written the same way and is never published.
 *
 *   test(testTitle("E2E-46"), { tag: "@slideshow" }, async ({ page, steps, slides }) => {
 *     await steps.play([
 *       when("registering the server", async () => {
 *         slides.heading("Register the server");
 *         await slides.fill("Enter the server's URL", page.getByTestId("create-url"), url);
 *         await slides.click("Check it", page.getByTestId("create-inspect"), {
 *           result: "bundlemcp connects and shows what the server offers.",
 *           ready: page.getByTestId("inspection-state").getByText("ready"),
 *         });
 *       }),
 *     ]);
 *   });
 */
import type { Locator, Page, TestInfo } from "@playwright/test";
import { join } from "node:path";
import { GATEWAY_URL } from "../flows";
import { test as gherkinTest, expect } from "../gherkin";
import { scenario } from "../spec-map";
import {
  type Box,
  type Highlight,
  Recording,
  SLIDES_OUTPUT,
  type Theme,
  type Typing,
  stablePath,
} from "./recorder";

export { expect };
export { and, given, then, when } from "../gherkin";

export const SLIDESHOW_TAG = "@slideshow";

export type HighlightSpec = { label: string; locator: Locator };
type ShotOptions = {
  /** Outlined with their label on the outcome shot; each must be on screen. */
  highlights?: HighlightSpec[];
  /** The tangible result of the task. */
  hero?: boolean;
};
type ActionOptions = ShotOptions & {
  /** The outcome's caption; without it the action records no outcome shot. */
  result?: string;
  /** What the outcome caption describes: the step waits until it is visible. */
  ready?: Locator;
};

export type Slides = {
  /** Whether this test records (it carries the `@slideshow` tag). */
  readonly recording: boolean;
  heading: (text: string) => void;
  narrate: (text: string) => void;
  /** A part of the screen whose content changes from run to run by itself (a key, a date). */
  volatile: (locator: Locator) => void;
  /** A 5xx the story provokes on purpose, matched against "STATUS METHOD /path". */
  expectServerError: (pattern: RegExp) => void;
  click: (caption: string, target: Locator, options?: ActionOptions) => Promise<void>;
  fill: (caption: string, target: Locator, text: string, options?: ActionOptions) => Promise<void>;
  select: (caption: string, target: Locator, value: string, options?: ActionOptions) => Promise<void>;
  check: (caption: string, target: Locator, options?: ActionOptions) => Promise<void>;
  /** Runs `action` (wait and assert in it), then the outcome shot. */
  step: (caption: string, action: () => Promise<void>, options?: ShotOptions) => Promise<void>;
  /** An outcome shot without an action. */
  shot: (caption: string, options?: ShotOptions) => Promise<void>;
};

function boxOf(box: { x: number; y: number; width: number; height: number }): Box {
  return {
    x: Math.round(box.x),
    y: Math.round(box.y),
    w: Math.round(box.width),
    h: Math.round(box.height),
  };
}

async function boxOfLocator(locator: Locator, what: string): Promise<Box> {
  const box = await locator.first().boundingBox();
  if (!box) throw new Error(`[slides] ${what}: not on screen (${String(locator)})`);
  return boxOf(box);
}

/**
 * How `text` would look typed into `field`, for the player to replay: nothing for an element
 * that is not a text field, and nothing for a password field, whose value must never be published.
 */
async function typingOf(field: Locator, text: string): Promise<Typing | undefined> {
  const look = await field.first().evaluate((element) => {
    const isInput = element instanceof HTMLInputElement;
    if (!(isInput || element instanceof HTMLTextAreaElement)) return null;
    if (isInput && element.type === "password") return null;
    const style = getComputedStyle(element);
    const px = (value: string) => Number.parseFloat(value) || 0;
    // A field may draw no background of its own; the first opaque one behind it shows instead.
    const clear = /^transparent$|,\s*0\)$|\/\s*0\)$/;
    let background = "rgba(0, 0, 0, 0)";
    for (let node: Element | null = element; node && clear.test(background); node = node.parentElement) {
      background = getComputedStyle(node).backgroundColor;
    }
    const rect = element.getBoundingClientRect();
    const left = px(style.borderLeftWidth);
    const top = px(style.borderTopWidth);
    return {
      box: {
        x: rect.x + left,
        y: rect.y + top,
        width: rect.width - left - px(style.borderRightWidth),
        height: rect.height - top - px(style.borderBottomWidth),
      },
      font: { family: style.fontFamily, size: px(style.fontSize), weight: style.fontWeight },
      color: style.color,
      background,
      padding: { left: px(style.paddingLeft), top: px(style.paddingTop) },
      multiline: !isInput,
    };
  });
  if (!look) return undefined;
  return { text, ...look, box: boxOf(look.box) };
}

/** Waits until the screen is still: requests done, fonts and visible images loaded. */
async function settle(page: Page): Promise<void> {
  await page.waitForLoadState("networkidle", { timeout: 3_000 }).catch(() => undefined);
  await page.evaluate(async () => {
    await document.fonts.ready;
    const deadline = Date.now() + 5_000;
    const pending = () =>
      [...document.images].filter((img) => img.checkVisibility() && !img.complete).length;
    while (pending() > 0 && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 100));
    }
    await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  });
}

/** The scheme the running project renders in. */
function themeOf(testInfo: TestInfo): Theme {
  return testInfo.project.use.colorScheme === "dark" ? "dark" : "light";
}

/** The recording a slideshow test writes, named by its scenario's slug. */
function recordingFor(testInfo: TestInfo): Recording {
  const id = testInfo.title.match(/E2E-\d+/)?.[0];
  if (!id) throw new Error(`[slides] "${testInfo.title}" has no E2E id; a slideshow needs one`);
  const { slug, title } = scenario(id);
  const theme = themeOf(testInfo);
  const viewport = testInfo.project.use.viewport ?? { width: 1280, height: 800 };
  return new Recording(join(SLIDES_OUTPUT, slug, theme), {
    slug,
    id,
    title,
    theme,
    viewport: { w: viewport.width, h: viewport.height },
  });
}

export const test = gherkinTest.extend<{ slides: Slides }>({
  slides: async ({ page, baseURL }, use, testInfo) => {
    const recording = testInfo.tags.includes(SLIDESHOW_TAG) ? recordingFor(testInfo) : null;
    const origins = new Set([new URL(baseURL ?? "http://localhost:3000").origin, new URL(GATEWAY_URL).origin]);
    // What differs in every run by itself, on any page: timestamps (rendered as <time>) and
    // the durations the Inspector reports. A slideshow adds its own with slides.volatile.
    const volatile: Locator[] = [page.locator("time"), page.getByText(/\b\d+(\.\d+)? ?ms\b/)];
    const expected: RegExp[] = [];
    const failures: string[] = [];

    if (recording) {
      // The admin app follows the browser's scheme unless a choice is stored; store the
      // project's, so an earlier session cannot paint the other scheme.
      const scheme = themeOf(testInfo);
      await page.addInitScript((value) => {
        localStorage.setItem("nuxt-color-mode", value);
      }, scheme);
      page.on("response", (response) => {
        const url = new URL(response.url());
        if (response.status() < 500 || !origins.has(url.origin)) return;
        const seen = `${response.status()} ${response.request().method()} ${stablePath(response.url())}`;
        if (!expected.some((pattern) => pattern.test(seen))) failures.push(seen);
      });
    }

    function check(where: string): void {
      if (failures.length > 0) throw new Error(`[slides] at "${where}": ${failures.join("; ")}`);
    }

    async function highlights(specs: HighlightSpec[] = []): Promise<Highlight[]> {
      const marks: Highlight[] = [];
      for (const spec of specs) {
        await expect(spec.locator.first(), `highlight "${spec.label}"`).toBeVisible();
        marks.push({ label: spec.label, ...(await boxOfLocator(spec.locator, spec.label)) });
      }
      return marks;
    }

    async function volatileBoxes(): Promise<Box[]> {
      const boxes: Box[] = [];
      for (const locator of volatile) {
        for (const element of await locator.all()) {
          if (!(await element.isVisible())) continue;
          const box = await element.boundingBox();
          if (box && box.width > 0 && box.height > 0) boxes.push(boxOf(box));
        }
      }
      return boxes;
    }

    async function capture(where: string): Promise<{ file: string; path: string; volatile?: Box[] }> {
      if (!recording) throw new Error("[slides] capture without a recording");
      await settle(page);
      check(where);
      const boxes = await volatileBoxes();
      const png = await page.screenshot({ animations: "disabled", caret: "hide" });
      return {
        file: recording.image(png),
        path: stablePath(page.url()),
        ...(boxes.length > 0 ? { volatile: boxes } : {}),
      };
    }

    async function outcome(caption: string, options: ShotOptions = {}): Promise<void> {
      const marks = await highlights(options.highlights);
      if (!recording) return;
      recording.outcome({
        ...(await capture(caption)),
        caption,
        ...(marks.length > 0 ? { highlights: marks } : {}),
        ...(options.hero ? { hero: true as const } : {}),
      });
    }

    async function approach(caption: string, target: Locator, typed?: string): Promise<void> {
      await expect(target.first(), caption).toBeVisible();
      if (!recording) return;
      // Let late content land first: scrolling while a card above still grows would put the
      // target somewhere else in every run.
      await settle(page);
      // To the middle, where no sticky header or footer can cover it.
      await target.first().evaluate((element) => element.scrollIntoView({ block: "center" }));
      const box = await boxOfLocator(target, caption);
      const typing = typed === undefined ? undefined : await typingOf(target, typed);
      recording.approach({
        ...(await capture(caption)),
        caption,
        target: box,
        ...(typing ? { typing } : {}),
      });
    }

    async function act(
      caption: string,
      target: Locator,
      action: () => Promise<void>,
      options: ActionOptions,
      typed?: string,
    ): Promise<void> {
      await approach(caption, target, typed);
      await action();
      if (options.ready) await expect(options.ready.first()).toBeVisible();
      if (options.result) await outcome(options.result, options);
      else await highlights(options.highlights);
    }

    const slides: Slides = {
      recording: recording !== null,
      heading: (text) => recording?.chapter(text),
      narrate: (text) => recording?.narrate(text),
      volatile: (locator) => {
        volatile.push(locator);
      },
      expectServerError: (pattern) => {
        expected.push(pattern);
      },
      click: (caption, target, options = {}) =>
        act(caption, target, () => target.first().click(), options),
      fill: (caption, target, text, options = {}) =>
        act(caption, target, () => target.first().fill(text), options, text),
      select: (caption, target, value, options = {}) =>
        act(caption, target, async () => void (await target.first().selectOption(value)), options),
      check: (caption, target, options = {}) =>
        act(caption, target, () => target.first().check(), options),
      async step(caption, action, options = {}) {
        await action();
        await outcome(caption, options);
      },
      shot: (caption, options = {}) => outcome(caption, options),
    };

    let signal: unknown;
    await use(slides);
    if (recording) {
      try {
        check("the end of the slideshow");
      } catch (error) {
        signal = error;
      }
      recording.finish(testInfo.status === "passed" && signal === undefined);
    }
    if (signal !== undefined) throw signal;
  },
});
