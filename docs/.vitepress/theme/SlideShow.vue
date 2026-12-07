<script setup lang="ts">
// A slideshow recorded by an end-to-end test of the admin app (apps/web/tests/slideshow/):
// the screenshots in a browser frame, a cursor gliding to each click, outlines on what to look
// at, and every caption as text. It shows the recording of the site's theme and follows the
// theme toggle. It plays by itself while in view, never under reduced motion, and any control,
// key or swipe stops that for good.
import { useData, withBase } from "vitepress";
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import {
  FIELD_TYPE_MS,
  GLIDE_MS,
  type SlideBox,
  type SlideManifest,
  type SlideTyping,
  TEXT_TYPE_MS,
  captionSide,
  dwell,
  slideSteps,
  typingTime,
} from "./slideshow-steps";

const props = defineProps<{ id: string }>();

const { isDark } = useData();
const theme = computed(() => (isDark.value ? "dark" : "light"));
const base = computed(() => withBase(`/slides/${props.id}/${theme.value}/`));

const manifest = ref<SlideManifest | null>(null);
const missing = ref(false);
const steps = computed(() => (manifest.value ? slideSteps(manifest.value) : []));
const index = ref(0);
const playing = ref(false);
const held = ref(false);
const reduced = ref(false);
const root = ref<HTMLElement | null>(null);
const list = ref<HTMLOListElement | null>(null);

async function load(): Promise<void> {
  try {
    const response = await fetch(`${base.value}manifest.json`);
    if (!response.ok) throw new Error(String(response.status));
    manifest.value = (await response.json()) as SlideManifest;
    missing.value = false;
    // Both schemes record the same steps, so a theme switch keeps the reader's place.
    index.value = Math.min(index.value, steps.value.length - 1);
  } catch {
    missing.value = true;
  }
}
watch(theme, load);

const step = computed(() => steps.value[index.value]);
const view = computed(() => manifest.value?.viewport ?? { w: 1280, h: 800 });
const side = computed(() => (step.value ? captionSide(step.value, view.value) : "bottom"));
const pct = (value: number, of: number) => `${(value / of) * 100}%`;
const boxStyle = (b: SlideBox) => ({
  left: pct(b.x, view.value.w),
  top: pct(b.y, view.value.h),
  width: pct(b.w, view.value.w),
  height: pct(b.h, view.value.h),
});

// Time since the step appeared, which decides how much has typed in. Infinity shows it all:
// before the first frame, once typing is done, and always under reduced motion.
const elapsed = ref(Number.POSITIVE_INFINITY);
let frame: number | undefined;
function typeIn(): void {
  if (frame !== undefined) cancelAnimationFrame(frame);
  frame = undefined;
  const current = step.value;
  if (reduced.value || !current || typeof requestAnimationFrame === "undefined") {
    elapsed.value = Number.POSITIVE_INFINITY;
    return;
  }
  const total = typingTime(current);
  const start = performance.now();
  const tick = (now: number) => {
    elapsed.value = now - start;
    if (elapsed.value < total) frame = requestAnimationFrame(tick);
    else elapsed.value = Number.POSITIVE_INFINITY;
  };
  elapsed.value = 0;
  frame = requestAnimationFrame(tick);
}
watch(index, typeIn);

// The narration types in first, then the caption.
const typedChars = computed(() => Math.floor(elapsed.value / TEXT_TYPE_MS));
const narrationShown = computed(() => step.value?.narration?.slice(0, typedChars.value) ?? "");
const captionShown = computed(() => {
  const current = step.value;
  if (!current) return "";
  const before = current.narration ? current.narration.length + 1 : 0;
  return current.caption.slice(0, Math.max(0, typedChars.value - before));
});

// A field's text types in once the cursor has arrived at it.
const fieldStarted = computed(() => elapsed.value >= GLIDE_MS);
const fieldShown = computed(() => {
  const text = step.value?.typing?.text ?? "";
  return text.slice(0, Math.max(0, Math.floor((elapsed.value - GLIDE_MS) / FIELD_TYPE_MS)));
});
// Sizes recorded in screen pixels, scaled with the frame (the screen is the size container).
const cqi = (value: number) => `${(value / view.value.w) * 100}cqi`;
const fieldStyle = (t: SlideTyping) => ({
  ...boxStyle(t.box),
  background: t.background,
  color: t.color,
  fontFamily: t.font.family,
  fontWeight: t.font.weight,
  fontSize: cqi(t.font.size),
  paddingLeft: cqi(t.padding.left),
  paddingTop: t.multiline ? cqi(t.padding.top) : 0,
});

// The cursor stays where it was until the next click target, so it glides there.
const cursor = ref<{ x: number; y: number } | null>(null);
watch(
  step,
  (s) => {
    if (s?.target) cursor.value = { x: s.target.x + s.target.w / 2, y: s.target.y + s.target.h / 2 };
  },
  { immediate: true },
);
const cursorStyle = computed(() =>
  cursor.value
    ? { left: pct(cursor.value.x, view.value.w), top: pct(cursor.value.y, view.value.h) }
    : {},
);

let timer: ReturnType<typeof setTimeout> | undefined;
function schedule(): void {
  clearTimeout(timer);
  const current = step.value;
  if (!playing.value || !current) return;
  if (index.value >= steps.value.length - 1) {
    playing.value = false;
    return;
  }
  timer = setTimeout(() => {
    index.value++;
    schedule();
  }, typingTime(current) + dwell(current));
}
watch(playing, schedule);

function go(to: number): void {
  held.value = true;
  playing.value = false;
  index.value = Math.min(steps.value.length - 1, Math.max(0, to));
}

function toggle(): void {
  held.value = true;
  if (!playing.value && index.value >= steps.value.length - 1) index.value = 0;
  playing.value = !playing.value;
}

function onKey(event: KeyboardEvent): void {
  if (event.key === "ArrowRight") go(index.value + 1);
  else if (event.key === "ArrowLeft") go(index.value - 1);
  else return;
  event.preventDefault();
}

let startX: number | null = null;
function onDown(event: PointerEvent): void {
  startX = event.clientX;
}
function onUp(event: PointerEvent): void {
  if (startX === null) return;
  const dx = event.clientX - startX;
  startX = null;
  if (Math.abs(dx) > 40) go(index.value + (dx < 0 ? 1 : -1));
}

// The next screenshot loads while this one shows, so stepping never waits on the network.
watch(index, (i) => {
  const next = steps.value[i + 1];
  if (next && typeof Image !== "undefined") new Image().src = base.value + next.file;
  // Keep the current step in sight in the list, without moving the page.
  const box = list.value;
  if (!box || box.scrollHeight <= box.clientHeight) return;
  void nextTick(() => {
    const item = box.querySelector<HTMLElement>(".is-current");
    if (item) box.scrollTop = item.offsetTop - box.clientHeight / 3;
  });
});

let observer: IntersectionObserver | undefined;
onMounted(async () => {
  reduced.value = window.matchMedia?.("(prefers-reduced-motion: reduce)").matches ?? false;
  await load();
  typeIn();
  if (reduced.value || typeof IntersectionObserver === "undefined" || !root.value) return;
  observer = new IntersectionObserver(
    ([entry]) => {
      if (!held.value) playing.value = entry?.isIntersecting === true;
    },
    { threshold: 0.5 },
  );
  observer.observe(root.value);
});
onBeforeUnmount(() => {
  observer?.disconnect();
  clearTimeout(timer);
  if (frame !== undefined) cancelAnimationFrame(frame);
});
</script>

<template>
  <figure
    ref="root"
    class="slides"
    tabindex="0"
    :aria-label="manifest ? `Walkthrough: ${manifest.title}, ${steps.length} steps` : 'Walkthrough'"
    :data-slideshow="id"
    @keydown="onKey"
  >
    <p v-if="missing" class="slides__missing">This walkthrough has not been recorded yet.</p>
    <template v-else-if="step">
      <div class="slides__frame" @pointerdown="onDown" @pointerup="onUp">
        <div class="slides__bar" aria-hidden="true">
          <span class="slides__dots"><i /><i /><i /></span>
          <span class="slides__address">{{ step.path }}</span>
        </div>
        <div class="slides__screen" :style="{ aspectRatio: `${view.w} / ${view.h}` }">
          <img
            class="slides__shot"
            :src="base + step.file"
            :width="view.w"
            :height="view.h"
            :alt="step.caption"
            draggable="false"
          />
          <span
            v-for="h in step.highlights"
            :key="`${step.file}-${h.label}`"
            class="slides__highlight"
            :style="boxStyle(h)"
          >
            <em>{{ h.label }}</em>
          </span>
          <span
            v-if="step.typing && fieldStarted"
            :key="`field-${index}`"
            class="slides__field"
            :class="{ 'slides__field--multiline': step.typing.multiline }"
            :style="fieldStyle(step.typing)"
            aria-hidden="true"
            ><span>{{ fieldShown }}</span><i class="slides__caret"
          /></span>
          <span
            v-if="step.target"
            :key="`ring-${index}`"
            class="slides__ring"
            :style="cursorStyle"
            aria-hidden="true"
          />
          <svg
            v-if="cursor"
            class="slides__cursor"
            :class="{ 'slides__cursor--hidden': !step.target }"
            :style="cursorStyle"
            viewBox="0 0 24 24"
            aria-hidden="true"
          >
            <path d="M4 2 L4 19 L8.5 14.5 L11.5 21.5 L14.5 20.2 L11.6 13.4 L18 13.4 Z" />
          </svg>
          <figcaption class="slides__text" :class="`slides__text--${side}`" aria-live="polite">
            <p v-if="step.chapter" class="slides__chapter">{{ step.chapter }}</p>
            <!-- The full text holds the panel's size and is what a screen reader reads; the typed
                 text is drawn over it. -->
            <p v-if="step.narration" class="slides__narration">
              <span class="slides__full">{{ step.narration }}</span>
              <span class="slides__typed" aria-hidden="true">{{ narrationShown }}</span>
            </p>
            <p class="slides__caption">
              <span class="slides__full">{{ step.caption }}</span>
              <span class="slides__typed" aria-hidden="true">{{ captionShown }}</span>
            </p>
          </figcaption>
        </div>
      </div>

      <div class="slides__controls">
          <button type="button" aria-label="Previous step" :disabled="index === 0" @click="go(index - 1)">
            ‹
          </button>
          <button type="button" :aria-label="playing ? 'Pause' : 'Play'" @click="toggle">
            <!-- U+FE0E asks for the text form, not the coloured emoji -->
            {{ playing ? "❚❚" : "▶\uFE0E" }}
          </button>
          <button
            type="button"
            aria-label="Next step"
            :disabled="index === steps.length - 1"
            @click="go(index + 1)"
          >
            ›
          </button>
          <span class="slides__count">{{ index + 1 }} / {{ steps.length }}</span>
      </div>

      <details class="slides__all">
        <summary>All steps</summary>
        <ol ref="list">
          <li v-for="(s, i) in steps" :key="`${i}-${s.file}`" :class="{ 'is-current': i === index }">
            <button type="button" @click="go(i)">{{ s.caption }}</button>
          </li>
        </ol>
      </details>
    </template>
  </figure>
</template>

<style scoped>
.slides {
  /* The theme's teal: the darker one on light screenshots, the lighter one on dark. */
  --slides-accent: var(--vp-c-brand-1);
  margin: 24px 0 32px;
  outline: none;
}

.slides:focus-visible .slides__frame {
  outline: 2px solid var(--vp-c-brand-1);
  outline-offset: 3px;
}

.slides__missing {
  padding: 16px;
  border: 1px dashed var(--vp-c-divider);
  border-radius: 8px;
  color: var(--vp-c-text-2);
}

.slides__frame {
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  overflow: hidden;
  background: var(--vp-c-bg-alt);
  box-shadow: var(--vp-shadow-3);
  touch-action: pan-y;
  user-select: none;
}

.slides__bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 7px 12px;
  border-bottom: 1px solid var(--vp-c-divider);
}

.slides__dots {
  display: flex;
  gap: 6px;
}

.slides__dots i {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: var(--vp-c-divider);
}

.slides__address {
  flex: 1;
  padding: 2px 10px;
  border-radius: 6px;
  background: var(--vp-c-bg);
  color: var(--vp-c-text-2);
  font-family: var(--vp-font-family-mono);
  font-size: 12px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.slides__screen {
  position: relative;
}

.slides__shot {
  display: block;
  width: 100%;
  height: 100%;
}

.slides__highlight {
  position: absolute;
  border: 2px solid var(--slides-accent);
  border-radius: 6px;
  box-shadow: 0 0 14px color-mix(in srgb, var(--slides-accent) 55%, transparent);
  animation: slides-pulse 1.6s ease-in-out infinite;
  pointer-events: none;
}

.slides__highlight em {
  position: absolute;
  top: -22px;
  left: -2px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--slides-accent);
  color: var(--vp-c-bg);
  font-size: 11px;
  font-style: normal;
  font-weight: 600;
  white-space: nowrap;
}

.slides__cursor {
  position: absolute;
  width: 26px;
  height: 26px;
  margin: -3px 0 0 -5px;
  fill: #fff;
  stroke: #1b1b1f;
  stroke-width: 1.4;
  filter: drop-shadow(0 1px 2px rgb(0 0 0 / 40%));
  transition:
    left 0.7s ease-in-out,
    top 0.7s ease-in-out,
    opacity 0.3s;
  pointer-events: none;
}

.slides__cursor--hidden {
  opacity: 0;
}

.slides__ring {
  position: absolute;
  width: 34px;
  height: 34px;
  margin: -17px 0 0 -17px;
  border: 2px solid var(--slides-accent);
  border-radius: 50%;
  opacity: 0;
  animation: slides-click 1.4s ease-out 0.8s infinite;
  pointer-events: none;
}

@keyframes slides-click {
  0% {
    opacity: 0.9;
    transform: scale(0.4);
  }
  70%,
  100% {
    opacity: 0;
    transform: scale(1.4);
  }
}

@keyframes slides-pulse {
  50% {
    box-shadow: 0 0 22px color-mix(in srgb, var(--slides-accent) 80%, transparent);
  }
}

@media (prefers-reduced-motion: reduce) {
  .slides__highlight,
  .slides__ring,
  .slides__caret {
    animation: none;
  }
  .slides__ring {
    opacity: 0.9;
  }
  .slides__cursor {
    transition: none;
  }
}

/* The caption sits on the screenshot; its type scales with the frame, not the page. */
.slides__screen {
  container-type: inline-size;
}

.slides__text {
  position: absolute;
  left: 2.5%;
  right: 2.5%;
  max-height: 30%;
  overflow: hidden;
  padding: clamp(6px, 1.4cqi, 14px) clamp(8px, 1.8cqi, 18px);
  border-radius: 8px;
  border: 1px solid var(--vp-c-divider);
  border-left: 3px solid var(--slides-accent);
  background: color-mix(in srgb, var(--vp-c-bg) 88%, transparent);
  backdrop-filter: blur(6px);
  box-shadow: var(--vp-shadow-2);
  color: var(--vp-c-text-1);
  font-size: clamp(14px, 2.2cqi, 22px);
  line-height: 1.4;
  pointer-events: none;
}

.slides__text--bottom {
  bottom: 3%;
}

.slides__text--top {
  top: 3%;
}

.slides__text p {
  margin: 0;
  /* VitePress sets a fixed paragraph line height for body text; this one scales with the type. */
  line-height: 1.4;
}

.slides__text p + p {
  margin-top: 0.3em;
}

.slides__narration,
.slides__caption {
  display: grid;
}

.slides__full,
.slides__typed {
  grid-area: 1 / 1;
}

.slides__full {
  color: transparent;
}

.slides__field {
  position: absolute;
  display: flex;
  align-items: center;
  overflow: hidden;
  white-space: nowrap;
  pointer-events: none;
}

.slides__field--multiline {
  align-items: flex-start;
  white-space: pre-wrap;
}

.slides__caret {
  width: 1px;
  height: 1.2em;
  margin-left: 1px;
  background: currentColor;
  animation: slides-blink 1s steps(1) infinite;
}

@keyframes slides-blink {
  50% {
    opacity: 0;
  }
}

.slides__chapter {
  color: var(--slides-accent);
  font-weight: 600;
  font-size: 0.8em;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

.slides__narration {
  color: var(--vp-c-text-2);
  font-size: 0.9em;
}

.slides__caption {
  font-weight: 500;
}

.slides__controls {
  margin-top: 12px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.slides__controls button {
  min-width: 36px;
  height: 32px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 6px;
  background: var(--vp-c-bg-soft);
  color: var(--vp-c-text-1);
  font-size: 15px;
  cursor: pointer;
}

.slides__controls button:hover:not(:disabled) {
  border-color: var(--vp-c-brand-1);
}

.slides__controls button:disabled {
  opacity: 0.4;
  cursor: default;
}

.slides__count {
  margin-left: 4px;
  color: var(--vp-c-text-2);
  font-size: 13px;
  font-variant-numeric: tabular-nums;
}

.slides__all {
  margin-top: 10px;
  font-size: 14px;
}

.slides__all summary {
  cursor: pointer;
  color: var(--vp-c-text-2);
}

.slides__all ol {
  max-height: 260px;
  overflow-y: auto;
  margin: 8px 0 0;
}

.slides__all li.is-current button {
  color: var(--vp-c-brand-1);
  font-weight: 600;
}

.slides__all button {
  text-align: left;
  color: var(--vp-c-text-1);
}
</style>
