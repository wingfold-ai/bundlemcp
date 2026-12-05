import { describe, expect, it } from "vitest";
import { type SlideManifest, dwell, slideSteps } from "../../../../docs/.vitepress/theme/slideshow-steps";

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
