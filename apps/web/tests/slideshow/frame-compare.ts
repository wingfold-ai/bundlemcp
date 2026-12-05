/**
 * Whether two screenshots of the same step look the same to a reader. Two runs never paint a
 * screen byte for byte alike (anti-aliasing, a cursor blink), so a frame counts as changed only
 * when a 16 × 16 square, on four grids shifted by 8 px, holds 24 or more pixels whose red,
 * green, blue or alpha moved by more than 24. That ignores text smoothing and a lossy encoding
 * but catches a changed word, number or icon. Pixels inside the volatile boxes (a generated
 * key, a date) are not compared. Frames of different sizes never look the same.
 *
 * Self-contained on purpose: the publisher serializes this function into a browser page, where
 * the frames are decoded, so it may reference nothing outside its own body.
 */
export type Frame = { width: number; height: number; data: ArrayLike<number> };
export type FrameBox = { x: number; y: number; w: number; h: number };

export function framesLookSame(a: Frame, b: Frame, volatile: FrameBox[] = []): boolean {
  const SQUARE = 16;
  const SHIFT = 8;
  const CHANNEL = 24;
  const PIXELS = 24;
  if (a.width !== b.width || a.height !== b.height) return false;
  const { width, height } = a;
  const masked = (x: number, y: number) =>
    volatile.some((box) => x >= box.x && x < box.x + box.w && y >= box.y && y < box.y + box.h);
  const moved = new Uint8Array(width * height);
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * 4;
      let changed = false;
      for (let c = 0; c < 4 && !changed; c++) {
        changed = Math.abs((a.data[i + c] ?? 0) - (b.data[i + c] ?? 0)) > CHANNEL;
      }
      if (changed && !masked(x, y)) moved[y * width + x] = 1;
    }
  }
  for (const ox of [0, SHIFT]) {
    for (const oy of [0, SHIFT]) {
      for (let top = -oy; top < height; top += SQUARE) {
        for (let left = -ox; left < width; left += SQUARE) {
          let count = 0;
          for (let y = Math.max(0, top); y < Math.min(height, top + SQUARE); y++) {
            for (let x = Math.max(0, left); x < Math.min(width, left + SQUARE); x++) {
              count += moved[y * width + x] ?? 0;
            }
          }
          if (count >= PIXELS) return false;
        }
      }
    }
  }
  return true;
}
