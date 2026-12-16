import type { LocationQuery } from "vue-router";

/** A list view's state as the URL holds it: its filters, its order and its page. */
export interface ListState {
  page: number;
}

/**
 * The state after a change: any change other than the page returns to the first page,
 * because the old page number means nothing in a differently filtered list.
 */
export function withChange<S extends ListState>(state: S, change: Partial<S>): S {
  const next = { ...state, ...change };
  const refiltered = (Object.keys(change) as (keyof S)[]).some(
    (key) => key !== "page" && change[key] !== state[key],
  );
  return refiltered ? { ...next, page: 1 } : next;
}

/** One value of a URL query: the first when repeated, "" when absent. */
export function queryText(query: LocationQuery, key: string): string {
  const value = query[key];
  const first = Array.isArray(value) ? value[0] : value;
  return typeof first === "string" ? first : "";
}

/** A query key built from a URL query, the same whatever order its parameters came in. */
export function stableQueryKey(resource: string, query: Record<string, string>): string {
  const sorted = Object.keys(query)
    .sort()
    .map((key) => [key, query[key]] as [string, string]);
  return `${resource}:${new URLSearchParams(sorted).toString()}`;
}
