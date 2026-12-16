import type { LocationQuery } from "vue-router";
import type { ListState } from "./listQuery";
import { queryText } from "./listQuery";
import { PAGE_SIZE, pageOffset, parsePage } from "./paging";

/** The *Users* page's search, filters, order and page, as its URL holds them. */
export interface UserListState extends ListState {
  q: string;
  issuer: string;
  role: "" | "admin" | "user";
  status: "" | "active" | "inactive";
  connected: "" | "yes" | "no";
  /** First sign-up day included, as YYYY-MM-DD. */
  from: string;
  /** Last sign-up day included, as YYYY-MM-DD. */
  to: string;
  sort: "created" | "-created";
}

export const ALL_USERS: UserListState = {
  q: "",
  issuer: "",
  role: "",
  status: "",
  connected: "",
  from: "",
  to: "",
  sort: "created",
  page: 1,
};

const DAY = /^\d{4}-\d{2}-\d{2}$/;

function oneOf<T extends string>(value: string, allowed: readonly T[]): T | "" {
  return (allowed as readonly string[]).includes(value) ? (value as T) : "";
}

/** Read the state from the URL; an unknown or malformed value means no narrowing. */
export function readUserListState(query: LocationQuery): UserListState {
  const day = (key: string) => (DAY.test(queryText(query, key)) ? queryText(query, key) : "");
  return {
    q: queryText(query, "q"),
    issuer: queryText(query, "issuer"),
    role: oneOf(queryText(query, "role"), ["admin", "user"] as const),
    status: oneOf(queryText(query, "status"), ["active", "inactive"] as const),
    connected: oneOf(queryText(query, "connected"), ["yes", "no"] as const),
    from: day("from"),
    to: day("to"),
    sort: queryText(query, "sort") === "-created" ? "-created" : "created",
    page: parsePage(query.page),
  };
}

/** Write the state to the URL, leaving out every value that is the default. */
export function userListUrlQuery(state: UserListState): Record<string, string> {
  const query: Record<string, string> = {};
  for (const key of ["q", "issuer", "role", "status", "connected", "from", "to"] as const) {
    const value = key === "q" ? state.q.trim() : state[key];
    if (value) query[key] = value;
  }
  if (state.sort !== ALL_USERS.sort) query.sort = state.sort;
  if (state.page > 1) query.page = String(state.page);
  return query;
}

/** Whether any search or filter narrows the list; the order alone does not. */
export function isFiltered(state: UserListState): boolean {
  return Boolean(
    state.q.trim() || state.issuer || state.role || state.status || state.connected ||
      state.from || state.to,
  );
}

/** Midnight at the start of a local calendar day, as an ISO instant. */
function startOfDay(day: string): string {
  return new Date(`${day}T00:00:00`).toISOString();
}

/** The last instant of a local calendar day, as an ISO instant. */
function endOfDay(day: string): string {
  return new Date(`${day}T23:59:59.999`).toISOString();
}

/** The query parameters of `GET /api/v1/users` for this state, sign-up days read as local days. */
export function userListApiQuery(state: UserListState, size = PAGE_SIZE) {
  const yesNo = (value: string, yes: string) => (value ? value === yes : undefined);
  return {
    q: state.q.trim() || undefined,
    issuer: state.issuer || undefined,
    is_admin: yesNo(state.role, "admin"),
    is_active: yesNo(state.status, "active"),
    has_consents: yesNo(state.connected, "yes"),
    created_from: state.from ? startOfDay(state.from) : undefined,
    created_to: state.to ? endOfDay(state.to) : undefined,
    sort: state.sort,
    offset: pageOffset(state.page, size),
    limit: size,
  };
}

/** An identity provider's issuer as people read it: host and path, without the scheme. */
export function issuerLabel(issuer: string): string {
  try {
    const url = new URL(issuer);
    return `${url.host}${url.pathname.replace(/\/$/, "")}`;
  } catch {
    return issuer;
  }
}
