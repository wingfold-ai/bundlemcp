import { describe, expect, it } from "vitest";
import { clampPage, lastPage, pageOffset, parsePage, shownRange } from "~/utils/paging";

describe("UI-17 paging", () => {
  it.each([
    [0, 1],
    [1, 1],
    [50, 1],
    [51, 2],
    [120, 3],
  ])("a list of %i users ends on page %i", (total, last) => {
    expect(lastPage(total)).toBe(last);
  });

  it.each([
    [0, 0, 1],
    [1, 0, 1],
    [1, 120, 1],
    [3, 120, 3],
    [99, 120, 3],
    [99, 0, 1],
    [3, 51, 2],
  ])("page %i of %i users shows page %i", (page, total, shown) => {
    expect(clampPage(page, total)).toBe(shown);
  });

  it("starts each page fifty rows after the last", () => {
    expect(pageOffset(1)).toBe(0);
    expect(pageOffset(3)).toBe(100);
    expect(pageOffset(0)).toBe(0);
  });

  it.each([
    [1, 0, "0 of 0"],
    [1, 1, "1–1 of 1"],
    [1, 50, "1–50 of 50"],
    [2, 51, "51–51 of 51"],
    [2, 120, "51–100 of 120"],
    [3, 120, "101–120 of 120"],
    [99, 120, "101–120 of 120"],
  ])("page %i of %i users reads %s", (page, total, range) => {
    expect(shownRange(page, total)).toBe(range);
  });

  it.each([
    ["3", 3],
    [["2", "5"], 2],
    ["0", 1],
    ["-4", 1],
    ["2.5", 1],
    ["abc", 1],
    [undefined, 1],
  ])("reads page %j from the URL as %i", (raw, page) => {
    expect(parsePage(raw)).toBe(page);
  });
});
