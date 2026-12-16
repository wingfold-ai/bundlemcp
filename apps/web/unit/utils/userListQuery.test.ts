import { describe, expect, it } from "vitest";
import { stableQueryKey, withChange } from "~/utils/listQuery";
import {
  ALL_USERS,
  isFiltered,
  issuerLabel,
  readUserListState,
  userListApiQuery,
  userListUrlQuery,
} from "~/utils/userListQuery";

describe("UI-17 users list query", () => {
  it("returns to the first page when the search, a filter or the order changes", () => {
    const onPage3 = { ...ALL_USERS, status: "inactive" as const, page: 3 };
    expect(withChange(onPage3, { q: "joel" }).page).toBe(1);
    expect(withChange(onPage3, { issuer: "https://idp.example/realms/a" }).page).toBe(1);
    expect(withChange(onPage3, { sort: "-created" }).page).toBe(1);
  });

  it("keeps the page when only the page changes, or a value is set to what it was", () => {
    const onPage3 = { ...ALL_USERS, status: "inactive" as const, page: 3 };
    expect(withChange(onPage3, { page: 4 }).page).toBe(4);
    expect(withChange(onPage3, { status: "inactive" }).page).toBe(3);
  });

  it("writes only what differs from the unfiltered list", () => {
    expect(userListUrlQuery(ALL_USERS)).toEqual({});
    const state = { ...ALL_USERS, q: " joel ", status: "inactive" as const, page: 2 };
    expect(userListUrlQuery(state)).toEqual({ q: "joel", status: "inactive", page: "2" });
  });

  it("reads back what it wrote", () => {
    const state = {
      q: "joel",
      issuer: "https://idp.example/realms/a",
      role: "admin" as const,
      status: "active" as const,
      connected: "no" as const,
      from: "2026-12-01",
      to: "2026-12-15",
      sort: "-created" as const,
      page: 4,
    };
    expect(readUserListState(userListUrlQuery(state))).toEqual(state);
  });

  it("ignores unknown or malformed values in the URL", () => {
    const state = readUserListState({
      role: "owner",
      status: "gone",
      connected: "maybe",
      from: "yesterday",
      sort: "email",
      page: "-1",
    });
    expect(state).toEqual(ALL_USERS);
  });

  it("builds the same key whatever order the parameters came in", () => {
    const a = stableQueryKey("users:list", { status: "inactive", q: "joel" });
    const b = stableQueryKey("users:list", { q: "joel", status: "inactive" });
    expect(a).toBe(b);
    expect(a).toBe("users:list:q=joel&status=inactive");
    expect(stableQueryKey("users:list", { q: "a&b" })).toBe("users:list:q=a%26b");
  });

  it("asks the API for one page, with the filters it understands", () => {
    const state = {
      ...ALL_USERS,
      q: "joel",
      role: "user" as const,
      status: "inactive" as const,
      connected: "yes" as const,
      from: "2026-12-01",
      to: "2026-12-15",
      page: 3,
    };
    expect(userListApiQuery(state)).toEqual({
      q: "joel",
      issuer: undefined,
      is_admin: false,
      is_active: false,
      has_consents: true,
      created_from: new Date("2026-12-01T00:00:00").toISOString(),
      created_to: new Date("2026-12-15T23:59:59.999").toISOString(),
      sort: "created",
      offset: 100,
      limit: 50,
    });
  });

  it("sends no filter for the unfiltered list", () => {
    const query = userListApiQuery(ALL_USERS);
    expect(query.is_admin).toBeUndefined();
    expect(query.is_active).toBeUndefined();
    expect(query.has_consents).toBeUndefined();
    expect(query.q).toBeUndefined();
  });

  it("tells a filtered list from an unfiltered one, ignoring the order", () => {
    expect(isFiltered(ALL_USERS)).toBe(false);
    expect(isFiltered({ ...ALL_USERS, sort: "-created" })).toBe(false);
    expect(isFiltered({ ...ALL_USERS, q: "   " })).toBe(false);
    expect(isFiltered({ ...ALL_USERS, connected: "no" })).toBe(true);
  });

  it("shows an issuer as host and path", () => {
    expect(issuerLabel("https://auth.example.org/realms/users/")).toBe(
      "auth.example.org/realms/users",
    );
    expect(issuerLabel("not a url")).toBe("not a url");
  });
});
