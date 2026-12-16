/** Rows on one page of a paged list. */
export const PAGE_SIZE = 50;

/** The last page of a list of `total` rows; an empty list still has page 1. */
export function lastPage(total: number, size = PAGE_SIZE): number {
  return Math.max(1, Math.ceil(total / size));
}

/** A page number read from the URL: anything below 1 or not a whole number is page 1. */
export function parsePage(raw: unknown): number {
  const page = Number(Array.isArray(raw) ? raw[0] : raw);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

/** The page to show for a requested page: a page beyond the last shows the last. */
export function clampPage(page: number, total: number, size = PAGE_SIZE): number {
  return Math.min(Math.max(1, page), lastPage(total, size));
}

/** The offset of the first row of a page. */
export function pageOffset(page: number, size = PAGE_SIZE): number {
  return (Math.max(1, page) - 1) * size;
}

/** Which rows a page shows, as "51–100 of 120", or "0 of 0" for an empty list. */
export function shownRange(page: number, total: number, size = PAGE_SIZE): string {
  if (total === 0) return "0 of 0";
  const shown = clampPage(page, total, size);
  const first = pageOffset(shown, size) + 1;
  const last = Math.min(shown * size, total);
  return `${first}–${last} of ${total}`;
}
