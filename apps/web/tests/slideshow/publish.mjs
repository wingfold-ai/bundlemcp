// Publish recorded slideshows into the documentation site.
//
// Copies every recorded variant (slides-output/<slug>/<theme>/) whose test passed and whose
// slideshow a docs page embeds with <SlideShow id="<slug>" /> into docs/public/slides/, with
// its screenshots as WebP. A screenshot that looks the same as the one published for the same
// step keeps the published bytes (frame-compare.ts), so a republish changes only what a reader
// would see change. A variant whose test failed keeps what is published; a slideshow no page
// embeds, and a screenshot no step uses any more, is removed. Decoding, encoding and comparing
// run in Playwright's Chromium, so no image library is needed.
//
// Usage, from apps/web:  node tests/slideshow/publish.mjs [--summary FILE] [--output DIR] [--docs DIR]

import { chromium } from "@playwright/test";
import {
  existsSync,
  mkdirSync,
  readFileSync,
  readdirSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { dirname, join, relative } from "node:path";
import { fileURLToPath } from "node:url";
import { framesLookSame } from "./frame-compare.ts";

const HERE = dirname(fileURLToPath(import.meta.url));
const WEB = join(HERE, "..", "..");
const THEMES = ["light", "dark"];
// Chromium encodes WebP losslessly at quality 1. A lossy encoding smears light text on a dark
// background enough that an unchanged dark frame would never look the same; and screens of an
// admin app, mostly flat colour, come out smaller lossless than lossy anyway.
const QUALITY = 1;
// Folders of the docs tree that hold no page (snippets count: pages include them).
const NOT_PAGES = new Set(["node_modules", ".vitepress", "public", "adr"]);

function argument(name, fallback) {
  const at = process.argv.indexOf(name);
  return at > 0 ? process.argv[at + 1] : fallback;
}

const OUTPUT = argument("--output", join(WEB, "slides-output"));
const DOCS = argument("--docs", join(WEB, "..", "..", "docs"));
const PUBLISHED = join(DOCS, "public", "slides");
const SUMMARY = argument("--summary", undefined);

/** The slugs docs pages embed, each with the pages that embed it. */
function embeddedSlideshows() {
  const found = new Map();
  const walk = (dir) => {
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (entry.isDirectory()) {
        if (!NOT_PAGES.has(entry.name)) walk(join(dir, entry.name));
      } else if (entry.name.endsWith(".md")) {
        const text = readFileSync(join(dir, entry.name), "utf8");
        for (const match of text.matchAll(/<SlideShow\s+id="([a-z0-9-]+)"/g)) {
          const pages = found.get(match[1]) ?? [];
          pages.push(relative(DOCS, join(dir, entry.name)));
          found.set(match[1], pages);
        }
      }
    }
  };
  walk(DOCS);
  return found;
}

const readJson = (file) => JSON.parse(readFileSync(file, "utf8"));
const shots = (manifest) => manifest.entries.filter((entry) => "file" in entry);

/**
 * In the page: decode the new PNG and, if there is one, the published WebP; when they look the
 * same, say so, otherwise encode the new frame as WebP.
 */
async function encodeUnlessSame({ fresh, published, volatile, compare, quality }) {
  const decode = async (base64, type) => {
    const blob = await (await fetch(`data:${type};base64,${base64}`)).blob();
    const bitmap = await createImageBitmap(blob);
    const canvas = new OffscreenCanvas(bitmap.width, bitmap.height);
    const context = canvas.getContext("2d");
    context.drawImage(bitmap, 0, 0);
    const { data } = context.getImageData(0, 0, bitmap.width, bitmap.height);
    return { canvas, frame: { width: bitmap.width, height: bitmap.height, data } };
  };
  const next = await decode(fresh, "image/png");
  if (published) {
    const looksSame = new Function(`return (${compare})`)();
    const before = await decode(published, "image/webp");
    if (looksSame(next.frame, before.frame, volatile)) return { same: true };
  }
  const blob = await next.canvas.convertToBlob({ type: "image/webp", quality });
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let binary = "";
  for (let i = 0; i < bytes.length; i += 0x8000) {
    binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  }
  return { same: false, webp: btoa(binary) };
}

/** Publishes one passed variant; returns its kept / replaced / added / removed counts. */
async function publishVariant(page, source, target) {
  const manifest = readJson(join(source, "manifest.json"));
  const before = existsSync(join(target, "manifest.json")) ? readJson(join(target, "manifest.json")) : null;
  const oldShots = before ? shots(before) : [];
  const oldFiles = new Map(
    existsSync(target)
      ? readdirSync(target)
          .filter((name) => name.endsWith(".webp"))
          .map((name) => [name, readFileSync(join(target, name))])
      : [],
  );

  // Each distinct recorded file becomes one WebP, compared with the frame published for the
  // first step that shows it.
  const outputs = new Map();
  shots(manifest).forEach((shot, index) => {
    if (outputs.has(shot.file)) return;
    outputs.set(shot.file, { name: shot.file.replace(/\.png$/, ".webp"), shot, index });
  });

  const written = new Map();
  for (const [file, { name, shot, index }] of outputs) {
    const previous = oldShots[index];
    const previousBytes = previous ? oldFiles.get(previous.file) : undefined;
    const volatile = [...(shot.volatile ?? []), ...(previous?.volatile ?? [])];
    const result = await page.evaluate(encodeUnlessSame, {
      fresh: readFileSync(join(source, file)).toString("base64"),
      published: previousBytes?.toString("base64"),
      volatile,
      compare: framesLookSame.toString(),
      quality: QUALITY,
    });
    written.set(name, result.same ? previousBytes : Buffer.from(result.webp, "base64"));
  }

  const counts = { kept: 0, replaced: 0, added: 0, removed: 0 };
  mkdirSync(target, { recursive: true });
  for (const [name, bytes] of written) {
    const old = oldFiles.get(name);
    if (old && old.equals(bytes)) counts.kept++;
    else {
      counts[old ? "replaced" : "added"]++;
      writeFileSync(join(target, name), bytes);
    }
  }
  for (const name of oldFiles.keys()) {
    if (!written.has(name)) {
      rmSync(join(target, name));
      counts.removed++;
    }
  }

  const published = {
    ...manifest,
    entries: manifest.entries.map((entry) =>
      "file" in entry ? { ...entry, file: outputs.get(entry.file).name } : entry,
    ),
  };
  const text = `${JSON.stringify(published, null, 2)}\n`;
  if (!before || `${JSON.stringify(before, null, 2)}\n` !== text) {
    writeFileSync(join(target, "manifest.json"), text);
  }
  return counts;
}

async function main() {
  if (!existsSync(OUTPUT)) {
    throw new Error(`no ${OUTPUT}: run the slideshow tests first (npm run test:slides)`);
  }
  const embedded = embeddedSlideshows();
  const report = [];
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    for (const slug of [...embedded.keys()].sort()) {
      for (const theme of THEMES) {
        const source = join(OUTPUT, slug, theme);
        const target = join(PUBLISHED, slug, theme);
        if (!existsSync(join(source, ".passed"))) {
          report.push({ slug, theme, status: existsSync(source) ? "failed, kept" : "not recorded, kept" });
          continue;
        }
        report.push({ slug, theme, status: "published", ...(await publishVariant(page, source, target)) });
      }
    }
  } finally {
    await browser.close();
  }

  if (existsSync(PUBLISHED)) {
    for (const slug of readdirSync(PUBLISHED)) {
      if (!embedded.has(slug)) {
        rmSync(join(PUBLISHED, slug), { recursive: true });
        report.push({ slug, theme: "all", status: "removed, embedded by no page" });
      }
    }
  }

  const rows = report.map(
    (r) =>
      `| ${r.slug} | ${r.theme} | ${r.status} | ${r.kept ?? ""} | ${r.replaced ?? ""} | ${r.added ?? ""} | ${r.removed ?? ""} |`,
  );
  const table = [
    "| Slideshow | Theme | Status | Kept | Replaced | Added | Removed |",
    "|---|---|---|---|---|---|---|",
    ...rows,
  ].join("\n");
  console.log(table);
  if (SUMMARY) writeFileSync(SUMMARY, `${table}\n`);
}

await main();
