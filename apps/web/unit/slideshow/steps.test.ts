import { describe, expect, it } from "vitest";
import {
  FIELD_TYPE_MS,
  GLIDE_MS,
  type SlideManifest,
  type SlideStep,
  TEXT_TYPE_MS,
  captionSide,
  dwell,
  explanation,
  slideSteps,
  typingTime,
} from "../../../../docs/.vitepress/theme/slideshow-steps";

const manifest: SlideManifest = {
  version: 1,
  slug: "compose-a-bundle",
  id: "E2E-47",
  title: "Compose a bundle",
  theme: "light",
  viewport: { w: 1280, h: 800 },
  entries: [
    { kind: "chapter", text: "Create the bundle" },
    { kind: "narration", text: "A bundle groups upstream servers." },
    { kind: "narration", text: "Start on the Bundles page." },
    { kind: "approach", file: "01.webp", caption: "Click Create", path: "/bundles", target: { x: 1, y: 2, w: 3, h: 4 } },
    { kind: "outcome", file: "02.webp", caption: "It is listed", path: "/bundles", hero: true, highlights: [{ label: "New", x: 0, y: 0, w: 1, h: 1 }] },
  ],
};

describe("DOC-26 slideSteps", () => {
  it("makes one step per screenshot, carrying the chapter and narration recorded before it", () => {
    const [first, second] = slideSteps(manifest);
    expect(first).toMatchObject({
      kind: "approach",
      chapter: "Create the bundle",
      narration: "A bundle groups upstream servers. Start on the Bundles page.",
      target: { x: 1, y: 2, w: 3, h: 4 },
      highlights: [],
      hero: false,
    });
    expect(second).toMatchObject({ kind: "outcome", hero: true, highlights: [{ label: "New" }] });
    expect(second?.chapter).toBeUndefined();
    expect(second?.narration).toBeUndefined();
  });

  it("holds a step with more text longer", () => {
    const [first, second] = slideSteps(manifest);
    expect(dwell(first!)).toBeGreaterThan(dwell({ ...first!, chapter: undefined, narration: undefined }));
    expect(dwell(second!)).toBeGreaterThanOrEqual(3000);
  });
});

describe("DOC-26 captionSide", () => {
  const view = { w: 1280, h: 800 };
  const step = (over: Partial<SlideStep>): SlideStep => ({
    kind: "outcome", file: "01.webp", caption: "", path: "/", highlights: [], hero: false, ...over,
  });

  it("puts the caption at the bottom when nothing is pointed at there", () => {
    expect(captionSide(step({}), view)).toBe("bottom");
    expect(captionSide(step({ target: { x: 100, y: 100, w: 80, h: 30 } }), view)).toBe("bottom");
  });

  it("moves it to the top when the click target is in the bottom band", () => {
    expect(captionSide(step({ kind: "approach", target: { x: 265, y: 731, w: 57, h: 28 } }), view)).toBe("top");
  });

  it("keeps the side that covers less of a highlight spanning both bands", () => {
    const tall = { label: "Tools", x: 0, y: 100, w: 1000, h: 600 };
    expect(captionSide(step({ highlights: [tall] }), view)).toBe("bottom");
  });
});

describe("DOC-26 typing in", () => {
  const typing = {
    text: "assistant-tools",
    box: { x: 10, y: 20, w: 300, h: 30 },
    font: { family: "Noto Sans", size: 14, weight: "400" },
    color: "rgb(0, 0, 0)",
    background: "rgb(255, 255, 255)",
    padding: { left: 8, top: 4 },
    multiline: false,
  };
  const step = (over: Partial<SlideStep>): SlideStep => ({
    kind: "approach", file: "01.webp", caption: "Name the bundle", path: "/", highlights: [], hero: false, ...over,
  });

  it("carries what a fill step types into its step", () => {
    const [first] = slideSteps({
      ...manifest,
      entries: [{ kind: "approach", file: "01.webp", caption: "Name it", path: "/", target: typing.box, typing }],
    });
    expect(first?.typing).toEqual(typing);
  });

  it("types the narration before the caption", () => {
    expect(explanation(step({ narration: "A bundle groups servers." }))).toBe("A bundle groups servers. Name the bundle");
    expect(explanation(step({}))).toBe("Name the bundle");
  });

  it("takes as long as the slower of the explanation and the field, the field after the cursor's glide", () => {
    expect(typingTime(step({}))).toBe("Name the bundle".length * TEXT_TYPE_MS);
    expect(typingTime(step({ typing }))).toBe(GLIDE_MS + typing.text.length * FIELD_TYPE_MS);
  });
});
