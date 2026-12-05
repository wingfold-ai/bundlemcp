// The published slideshow manifest (written by apps/web/tests/slideshow/publish.mjs) and the
// steps the player shows: one per screenshot, each carrying the chapter heading and narration
// recorded before it.

export type SlideBox = { x: number; y: number; w: number; h: number };
export type SlideHighlight = SlideBox & { label: string };

type Shot = { file: string; caption: string; path: string; volatile?: SlideBox[] };

export type SlideEntry =
  | { kind: "chapter"; text: string }
  | { kind: "narration"; text: string }
  | (Shot & { kind: "approach"; target: SlideBox })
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

/** How long a step stays while playing: long enough to read its text. */
export function dwell(step: SlideStep): number {
  const text = step.caption.length + (step.narration?.length ?? 0) + (step.chapter?.length ?? 0);
  return (step.kind === "approach" ? 2200 : 3000) + Math.max(0, text - 60) * 35;
}
