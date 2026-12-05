import { describe, expect, it } from "vitest";
import { type Frame, framesLookSame } from "../../tests/slideshow/frame-compare";

function frame(width = 64, height = 64, value = 200): Frame & { data: Uint8ClampedArray } {
  return { width, height, data: new Uint8ClampedArray(width * height * 4).fill(value) };
}

/** Paints a w × h block of dark pixels at (x, y), as a word or icon would. */
function paint(f: Frame & { data: Uint8ClampedArray }, x: number, y: number, w: number, h: number) {
  for (let row = y; row < y + h; row++) {
    for (let col = x; col < x + w; col++) {
      const i = (row * f.width + col) * 4;
      f.data[i] = f.data[i + 1] = f.data[i + 2] = 20;
    }
  }
  return f;
}

describe("DOC-25 framesLookSame", () => {
  it("counts identical frames as the same", () => {
    expect(framesLookSame(frame(), frame())).toBe(true);
  });

  it("ignores a small shift of every channel, as a lossy encoding causes", () => {
    expect(framesLookSame(frame(64, 64, 200), frame(64, 64, 215))).toBe(true);
  });

  it("ignores a few scattered changed pixels, as text smoothing causes", () => {
    const b = frame();
    for (const [x, y] of [[3, 3], [40, 9], [20, 50], [60, 60]]) paint(b, x!, y!, 1, 1);
    expect(framesLookSame(frame(), b)).toBe(true);
  });

  it("catches a changed word: a dense block of changed pixels", () => {
    expect(framesLookSame(frame(), paint(frame(), 10, 10, 12, 6))).toBe(false);
  });

  it("catches a block that straddles the squares of the first grid", () => {
    expect(framesLookSame(frame(), paint(frame(), 13, 13, 6, 6))).toBe(false);
  });

  it("does not compare pixels inside a volatile box", () => {
    const changed = paint(frame(), 10, 10, 12, 6);
    expect(framesLookSame(frame(), changed, [{ x: 8, y: 8, w: 20, h: 10 }])).toBe(true);
  });

  it("never counts frames of different sizes as the same", () => {
    expect(framesLookSame(frame(64, 64), frame(64, 48))).toBe(false);
  });
});
