// The published slideshow manifest (written by apps/web/tests/slideshow/publish.mjs) and the
// steps the player shows: one per screenshot, each carrying the chapter heading and narration
// recorded before it.

export type SlideBox = { x: number; y: number; w: number; h: number };
export type SlideHighlight = SlideBox & { label: string };

/** What a fill step types into a field, and the field's inner box and look. */
export type SlideTyping = {
  text: string;
  box: SlideBox;
  font: { family: string; size: number; weight: string };
  color: string;
  background: string;
  padding: { left: number; top: number };
  multiline: boolean;
};

type Shot = { file: string; caption: string; path: string; volatile?: SlideBox[] };

export type SlideEntry =
  | { kind: "chapter"; text: string }
  | { kind: "narration"; text: string }
  | (Shot & { kind: "approach"; target: SlideBox; typing?: SlideTyping })
  | (Shot & { kind: "outcome"; highlights?: SlideHighlight[]; hero?: true });

export type SlideManifest = {
  version: 1;
  slug: string;
  id: string;
  title: string;
  theme: "light" | "dark";
  viewport: { w: number; h: number };
  entries: SlideEntry[];
};

export type SlideStep = {
  kind: "approach" | "outcome";
  file: string;
  caption: string;
  path: string;
  /** Where the cursor goes and the click lands, on an approach step. */
  target?: SlideBox;
  /** The text a fill step types into its field once the cursor is there. */
  typing?: SlideTyping;
  highlights: SlideHighlight[];
  hero: boolean;
  chapter?: string;
  narration?: string;
};

export function slideSteps(manifest: SlideManifest): SlideStep[] {
  const steps: SlideStep[] = [];
  let chapter: string | undefined;
  let narration: string[] = [];
  for (const entry of manifest.entries) {
    if (entry.kind === "chapter") {
      chapter = entry.text;
    } else if (entry.kind === "narration") {
      narration.push(entry.text);
    } else {
      steps.push({
        kind: entry.kind,
        file: entry.file,
        caption: entry.caption,
        path: entry.path,
        ...(entry.kind === "approach" ? { target: entry.target } : {}),
        ...(entry.kind === "approach" && entry.typing ? { typing: entry.typing } : {}),
        highlights: entry.kind === "outcome" ? (entry.highlights ?? []) : [],
        hero: entry.kind === "outcome" && entry.hero === true,
        ...(chapter ? { chapter } : {}),
        ...(narration.length > 0 ? { narration: narration.join(" ") } : {}),
      });
      chapter = undefined;
      narration = [];
    }
  }
  return steps;
}

/** Milliseconds per character as the explanation types in. */
export const TEXT_TYPE_MS = 18;
/** Milliseconds per character as a field's text types in: slower, like a person typing. */
export const FIELD_TYPE_MS = 55;
/** The cursor's glide to the target; a field starts typing once it has arrived. */
export const GLIDE_MS = 700;

/** The explanation of a step as it types in: the narration first, then the caption. */
export function explanation(step: SlideStep): string {
  return step.narration ? `${step.narration} ${step.caption}` : step.caption;
}

/** How long a step takes to type in, its explanation and its field together. */
export function typingTime(step: SlideStep): number {
  const text = explanation(step).length * TEXT_TYPE_MS;
  const field = step.typing ? GLIDE_MS + step.typing.text.length * FIELD_TYPE_MS : 0;
  return Math.max(text, field);
}

/** How long a step stays while playing, after it has typed in: long enough to read its text. */
export function dwell(step: SlideStep): number {
  const text = step.caption.length + (step.narration?.length ?? 0) + (step.chapter?.length ?? 0);
  return (step.kind === "approach" ? 2200 : 3000) + Math.max(0, text - 60) * 35;
}

/** The share of the screen's height the caption panel may cover, at the top or the bottom. */
export const CAPTION_BAND = 0.3;

/**
 * Where the caption sits on the screenshot: at the bottom, unless that would cover more of what
 * the step points at than the top would. The click target counts more than a highlight, since
 * the cursor lands there.
 */
export function captionSide(step: SlideStep, viewport: { w: number; h: number }): "top" | "bottom" {
  const band = viewport.h * CAPTION_BAND;
  const covered = (from: number, to: number) => {
    const overlap = (b: SlideBox) => Math.max(0, Math.min(b.y + b.h, to) - Math.max(b.y, from)) * b.w;
    return (step.target ? overlap(step.target) * 4 : 0) + step.highlights.reduce((sum, h) => sum + overlap(h), 0);
  };
  return covered(viewport.h - band, viewport.h) > covered(0, band) ? "top" : "bottom";
}
