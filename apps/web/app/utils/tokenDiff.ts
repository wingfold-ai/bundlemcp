/** One run of a diff: text both sides share, or text only the old or only the new side has. */
export type DiffPart = { kind: "same" | "removed" | "added"; text: string };

/**
 * The difference between two token lists, as runs in reading order.
 *
 * A longest-common-subsequence diff: enough for a tool's description or a pretty-printed
 * schema, which stay short. Neighbouring tokens of one kind are joined into one run.
 */
export function diffTokens(before: string[], after: string[]): DiffPart[] {
  const rows = before.length;
  const cols = after.length;
  // common[i][j]: length of the longest common subsequence of before[i..] and after[j..]
  const common = Array.from({ length: rows + 1 }, () => new Array<number>(cols + 1).fill(0));
  for (let i = rows - 1; i >= 0; i--) {
    for (let j = cols - 1; j >= 0; j--) {
      common[i]![j] =
        before[i] === after[j]
          ? common[i + 1]![j + 1]! + 1
          : Math.max(common[i + 1]![j]!, common[i]![j + 1]!);
    }
  }
  const parts: DiffPart[] = [];
  const push = (kind: DiffPart["kind"], text: string) => {
    const last = parts.at(-1);
    if (last && last.kind === kind) last.text += text;
    else parts.push({ kind, text });
  };
  let i = 0;
  let j = 0;
  while (i < rows && j < cols) {
    if (before[i] === after[j]) {
      push("same", before[i]!);
      i++;
      j++;
    } else if (common[i + 1]![j]! >= common[i]![j + 1]!) {
      push("removed", before[i++]!);
    } else {
      push("added", after[j++]!);
    }
  }
  while (i < rows) push("removed", before[i++]!);
  while (j < cols) push("added", after[j++]!);
  return parts;
}

/** Words with the whitespace after each, so the runs read back as the original text. */
export function words(text: string | null | undefined): string[] {
  return (text ?? "").match(/\S+\s*|\s+/g) ?? [];
}

/** A JSON value pretty-printed with sorted keys, one token per line, for a structural diff. */
export function jsonLines(value: unknown): string[] {
  if (value === null || value === undefined) return [];
  const sorted = (v: unknown): unknown =>
    Array.isArray(v)
      ? v.map(sorted)
      : v && typeof v === "object"
        ? Object.fromEntries(
            Object.keys(v as object)
              .sort()
              .map((k) => [k, sorted((v as Record<string, unknown>)[k])]),
          )
        : v;
  return JSON.stringify(sorted(value), null, 2)
    .split("\n")
    .map((line) => `${line}\n`);
}
