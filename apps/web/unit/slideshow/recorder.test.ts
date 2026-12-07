import { existsSync, mkdtempSync, readFileSync, readdirSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { Recording, stablePath } from "../../tests/slideshow/recorder";

const HEAD = {
  slug: "compose-a-bundle",
  id: "E2E-47",
  title: "Compose a bundle",
  theme: "dark" as const,
  viewport: { w: 1280, h: 800 },
};

function recording(): Recording {
  return new Recording(join(mkdtempSync(join(tmpdir(), "slides-")), "out"), HEAD);
}

describe("DOC-23 Recording", () => {
  it("stores each distinct screen once and numbers files in order", () => {
    const rec = recording();
    expect(rec.image(Buffer.from("a"))).toBe("01.png");
    expect(rec.image(Buffer.from("b"))).toBe("02.png");
    expect(rec.image(Buffer.from("a"))).toBe("01.png");
    expect(readdirSync(rec.dir).sort()).toEqual(["01.png", "02.png"]);
  });

  it("writes the manifest in entry order, and .passed only for a passing test", () => {
    const rec = recording();
    rec.chapter("Create the bundle");
    rec.narrate("A bundle groups upstream servers.");
    const file = rec.image(Buffer.from("screen"));
    rec.approach({ file, caption: "Click Create", path: "/bundles", target: { x: 1, y: 2, w: 3, h: 4 } });
    rec.outcome({ file, caption: "The bundle is listed", path: "/bundles", hero: true });
    rec.finish(false);
    const manifest = JSON.parse(readFileSync(join(rec.dir, "manifest.json"), "utf8"));
    expect(manifest).toMatchObject({ version: 1, ...HEAD });
    expect(manifest.entries.map((e: { kind: string }) => e.kind)).toEqual([
      "chapter",
      "narration",
      "approach",
      "outcome",
    ]);
    expect(existsSync(join(rec.dir, ".passed"))).toBe(false);
    rec.finish(true);
    expect(existsSync(join(rec.dir, ".passed"))).toBe(true);
  });

  it("replaces identifiers in paths so a screen reads the same in every run", () => {
    expect(stablePath("http://localhost:3000/endpoints/assistant")).toBe("/endpoints/assistant");
    expect(stablePath("http://localhost:3000/users/3f2b1c4d-0000-4000-8000-000000000001")).toBe("/users/…");
    expect(stablePath("http://localhost:3000/audit/1234")).toBe("/audit/…");
  });
});
