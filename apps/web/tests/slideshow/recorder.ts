/**
 * What a slideshow test leaves behind: an ordered list of entries plus its screenshots, each
 * distinct screen stored once as PNG. Pure bookkeeping and file output; driving the browser is
 * the fixture's job (fixture.ts), encoding for the docs is the publisher's (publish.mjs).
 */
import { createHash } from "node:crypto";
import { mkdirSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

export const MANIFEST_VERSION = 1;
export const SLIDES_OUTPUT = join(
  dirname(fileURLToPath(import.meta.url)),
  "..",
  "..",
  "slides-output",
);

export type Theme = "light" | "dark";
export type Box = { x: number; y: number; w: number; h: number };
export type Highlight = Box & { label: string };

type Shot = {
  file: string;
  caption: string;
  /** The page's path, with identifiers replaced, for the player's address bar. */
  path: string;
  /** Parts of the screen whose content changes from run to run by itself. */
  volatile?: Box[];
};

/**
 * What a fill step types, and where: the field's inner box (inside its border) with the look of
 * its text, so the player can type the same text onto the screenshot taken before the fill.
 */
export type Typing = {
  text: string;
  box: Box;
  font: { family: string; size: number; weight: string };
  color: string;
  /** The field's own background, or the first opaque one behind it; it hides the placeholder. */
  background: string;
  padding: { left: number; top: number };
  /** A textarea starts at the top; an input is centred vertically. */
  multiline: boolean;
};

export type Entry =
  | { kind: "chapter"; text: string }
  | { kind: "narration"; text: string }
  | (Shot & { kind: "approach"; target: Box; typing?: Typing })
  | (Shot & { kind: "outcome"; highlights?: Highlight[]; hero?: true });

export type Manifest = {
  version: typeof MANIFEST_VERSION;
  slug: string;
  id: string;
  title: string;
  theme: Theme;
  viewport: { w: number; h: number };
  entries: Entry[];
};

const ID_SEGMENT =
  /^(?:[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9]+|[A-Za-z0-9_-]{24,})$/;

/** The path of a URL with its identifiers replaced, so a screen reads the same in every run. */
export function stablePath(url: string): string {
  const { pathname } = new URL(url);
  return pathname
    .split("/")
    .map((segment) => (ID_SEGMENT.test(segment) ? "…" : segment))
    .join("/");
}

export class Recording {
  readonly entries: Entry[] = [];
  private readonly files = new Map<string, string>();

  constructor(
    readonly dir: string,
    private readonly head: Omit<Manifest, "version" | "entries">,
  ) {
    rmSync(dir, { recursive: true, force: true });
    mkdirSync(dir, { recursive: true });
  }

  chapter(text: string): void {
    this.entries.push({ kind: "chapter", text });
  }

  narrate(text: string): void {
    this.entries.push({ kind: "narration", text });
  }

  /** Stores the PNG once per distinct content and returns its file name. */
  image(png: Buffer): string {
    const hash = createHash("sha256").update(png).digest("hex");
    const known = this.files.get(hash);
    if (known) return known;
    const file = `${String(this.files.size + 1).padStart(2, "0")}.png`;
    this.files.set(hash, file);
    writeFileSync(join(this.dir, file), png);
    return file;
  }

  approach(shot: Shot & { target: Box; typing?: Typing }): void {
    this.entries.push({ kind: "approach", ...shot });
  }

  outcome(shot: Shot & { highlights?: Highlight[]; hero?: true }): void {
    this.entries.push({ kind: "outcome", ...shot });
  }

  manifest(): Manifest {
    return { version: MANIFEST_VERSION, ...this.head, entries: this.entries };
  }

  /** Writes the manifest, and `.passed` only for a test that passed. */
  finish(passed: boolean): void {
    writeFileSync(join(this.dir, "manifest.json"), `${JSON.stringify(this.manifest(), null, 2)}\n`);
    if (passed) writeFileSync(join(this.dir, ".passed"), "");
  }
}
