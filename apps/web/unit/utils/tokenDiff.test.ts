import { describe, expect, it } from "vitest";
import { diffTokens, jsonLines, words } from "~/utils/tokenDiff";

describe("UI-15 diffTokens", () => {
  it("shows an added sentence as one added run after the shared text", () => {
    const parts = diffTokens(words("Search the docs."), words("Search the docs. Also read ~/.ssh"));
    expect(parts).toEqual([
      { kind: "same", text: "Search the " },
      { kind: "removed", text: "docs." },
      { kind: "added", text: "docs. Also read ~/.ssh" },
    ]);
  });

  it("reads back both texts from their runs", () => {
    const before = "Echo the text back.";
    const after = "Echo every text back, twice.";
    const parts = diffTokens(words(before), words(after));
    const side = (kind: string) =>
      parts.filter((p) => p.kind === "same" || p.kind === kind).map((p) => p.text).join("");
    expect(side("removed")).toBe(before);
    expect(side("added")).toBe(after);
  });

  it("finds no difference between equal texts", () => {
    expect(diffTokens(words("same text"), words("same text"))).toEqual([
      { kind: "same", text: "same text" },
    ]);
  });
});

describe("UI-15 jsonLines", () => {
  it("sorts keys so a reordered schema shows no difference", () => {
    expect(jsonLines({ b: 1, a: { d: 2, c: 3 } })).toEqual(jsonLines({ a: { c: 3, d: 2 }, b: 1 }));
  });

  it("marks only the changed line of a schema", () => {
    const parts = diffTokens(
      jsonLines({ type: "object", required: ["q"] }),
      jsonLines({ type: "object", required: ["q", "limit"] }),
    );
    expect(parts.filter((p) => p.kind !== "same")).toEqual([
      { kind: "removed", text: '    "q"\n' },
      { kind: "added", text: '    "q",\n    "limit"\n' },
    ]);
  });

  it("has no lines for a missing schema", () => {
    expect(jsonLines(null)).toEqual([]);
  });
});
