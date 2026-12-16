import { test, expect, given, when, then } from "./gherkin";
import { GATEWAY_URL, STORAGE } from "./flows";
import { testTitle } from "./spec-map";

test.use({ storageState: STORAGE });

// User administration: listing, the deactivate action, and the consent
// drill-down. The seeded admin is the only account, so the destructive
// Deactivate action is asserted present but never clicked — deactivating it
// would lock the whole suite out.
test(testTitle("E2E-09"), async ({ page, steps }) => {
  // The seeded admin can appear under more than one OIDC subject; assert on the
  // first row (matching E2E-01) rather than a strict single match.
  const row = () => page.getByTestId("user-admin@example.com").first();

  await steps.play([
    given("the users page listing provisioned users with admin flag", { req: "UI-1" }, async () => {
      await page.goto("/users");
      await expect(row()).toBeVisible();
      await expect(row()).toContainText("admin");
    }),
    then("a deactivate action is offered (not clicked — only admin)", { req: "AUTH-20" }, async () => {
      await expect(page.getByTestId("deactivate-user-admin@example.com").first()).toBeEnabled();
    }),
    when("drilling into the user's OAuth consents", { req: "AUTH-11" }, async () => {
      // The toggle label flips deterministically regardless of consent count.
      const toggle = page.getByTestId("consents-admin@example.com").first();
      await toggle.click();
      await expect(toggle).toContainText("Hide consents");
    }),
  ]);
});

// Deactivation is sticky: the dev realm's non-admin user (jane) is signed in once so
// she exists, deactivated by the admin, refused when she signs in again, and
// reactivated. Her own browser context keeps her session apart from the admin's.
test(testTitle("E2E-23"), async ({ page, browser, steps }) => {
  const jane = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const janePage = await jane.newPage();
  const signInAsJane = async () => {
    await janePage.context().clearCookies();
    await janePage.goto("/upstreams");
    await janePage.waitForURL(/(localhost|keycloak):8080/, { timeout: 30_000 });
    await janePage.locator("#username").fill("jane");
    await janePage.locator("#password").fill("jane");
    await janePage.locator("#kc-login").click();
  };
  try {
    await steps.play([
      given("jane has signed in once, so she is a provisioned user", { req: "AUTH-20" }, async () => {
        await signInAsJane();
        await janePage.waitForURL(/\/catalogue/, { timeout: 30_000 });
        await page.goto("/users");
        await expect(page.getByTestId("user-jane@example.com")).toBeVisible();
      }),
      when("the admin deactivates her", { req: "AUTH-20" }, async () => {
        await page.getByTestId("deactivate-user-jane@example.com").click();
        await expect(page.getByTestId("reactivate-user-jane@example.com")).toBeVisible();
      }),
      then("signing in at the identity provider again does not let her in", { req: "AUTH-20" }, async () => {
        await signInAsJane();
        await expect(janePage.getByText("Your account is deactivated")).toBeVisible({
          timeout: 30_000,
        });
      }),
      when("the admin reactivates her", { req: "AUTH-20" }, async () => {
        await page.getByTestId("reactivate-user-jane@example.com").click();
        await expect(page.getByTestId("deactivate-user-jane@example.com")).toBeVisible();
      }),
      then("she can sign in again", { req: "AUTH-20" }, async () => {
        await signInAsJane();
        await janePage.waitForURL(/\/catalogue/, { timeout: 30_000 });
      }),
    ]);
  } finally {
    await jane.close();
  }
});

// Search, filters and paging over many users. The gateway's own users are few, so the
// users API is answered here by a fake that filters, sorts and pages as the gateway does
// (the API tests cover the gateway itself); this test is about the page.
const USERS_IDP = "https://auth.example.org/realms/users";
const STAFF_IDP = "https://admin.example.org/realms/staff";

interface FakeUser {
  id: string;
  issuer: string;
  subject: string;
  email: string;
  display_name: string;
  is_admin: boolean;
  is_active: boolean;
  created_at: string;
}

/** 120 users a day apart: 100 from one identity provider, 20 from another, every 7th inactive. */
function fakeUsers(): FakeUser[] {
  return Array.from({ length: 120 }, (_, i) => {
    const n = String(i + 1).padStart(3, "0");
    return {
      id: `00000000-0000-4000-8000-000000000${n}`,
      issuer: i < 100 ? USERS_IDP : STAFF_IDP,
      subject: `sub-${n}`,
      email: i === 41 ? "joel@example.com" : `user${n}@example.org`,
      display_name: i === 41 ? "Joel" : `User ${n}`,
      is_admin: false,
      is_active: (i + 1) % 7 !== 0,
      created_at: new Date(Date.UTC(2026, 0, 1 + i, 12)).toISOString(),
    };
  });
}

async function fakeUsersApi(page: import("@playwright/test").Page): Promise<void> {
  const users = fakeUsers();
  await page.route(
    (url) => url.pathname.startsWith("/api/v1/users"),
    async (route) => {
      const url = new URL(route.request().url());
      const path = url.pathname;
      if (path === "/api/v1/users:issuers") {
        const counts = new Map<string, number>();
        for (const u of users) counts.set(u.issuer, (counts.get(u.issuer) ?? 0) + 1);
        const body = [...counts].sort().map(([issuer, n]) => ({ issuer, users: n }));
        return route.fulfill({ json: body });
      }
      const deactivate = path.match(/^\/api\/v1\/users\/([^/]+):deactivate$/);
      if (deactivate && route.request().method() === "POST") {
        const user = users.find((u) => u.id === deactivate[1])!;
        user.is_active = false;
        return route.fulfill({ json: user });
      }
      if (path !== "/api/v1/users") return route.continue();
      const p = url.searchParams;
      const q = (p.get("q") ?? "").toLowerCase();
      let rows = users.filter(
        (u) =>
          (!q || u.email.toLowerCase().includes(q) || u.display_name.toLowerCase().includes(q)) &&
          (!p.get("issuer") || u.issuer === p.get("issuer")) &&
          (!p.get("is_active") || String(u.is_active) === p.get("is_active")) &&
          (!p.get("is_admin") || String(u.is_admin) === p.get("is_admin")),
      );
      if (p.get("sort") === "-created") rows = [...rows].reverse();
      const offset = Number(p.get("offset") ?? 0);
      const limit = Number(p.get("limit") ?? 50);
      return route.fulfill({
        json: { items: rows.slice(offset, offset + limit), total: rows.length, offset, limit },
      });
    },
  );
}

test(testTitle("E2E-52"), async ({ page, steps }) => {
  await fakeUsersApi(page);
  const range = page.getByTestId("pager-range");

  await steps.play([
    given("a gateway with 120 users from two identity providers", { req: "UI-17" }, async () => {
      await page.goto("/users");
      await expect(range).toHaveText("1–50 of 120");
      await expect(page.getByTestId("pager-prev")).toBeDisabled();
    }),
    when("the admin searches for joel", { req: "MGMT-24" }, async () => {
      await page.getByTestId("users-search").fill("joel");
      await expect(page.getByTestId("user-joel@example.com")).toBeVisible();
      await expect(range).toHaveText("1–1 of 1");
      await expect(page).toHaveURL(/[?&]q=joel/);
    }),
    when("the admin clears the filters", { req: "UI-17" }, async () => {
      await page.getByTestId("users-clear-filters").click();
      await expect(range).toHaveText("1–50 of 120");
      await expect(page.getByTestId("users-search")).toHaveValue("");
    }),
    then("the login-source filter lists both providers with their counts", { req: "UI-17" }, async () => {
      const source = page.getByTestId("users-filter-issuer");
      await expect(source).toContainText("auth.example.org/realms/users (100)");
      await expect(source).toContainText("admin.example.org/realms/staff (20)");
      await source.selectOption(STAFF_IDP);
      await expect(range).toHaveText("1–20 of 20");
      await page.getByTestId("users-clear-filters").click();
      // the next change is computed from the URL, so it must not start before the clear lands
      await expect(range).toHaveText("1–50 of 120");
    }),
    when("the admin lists the newest first", { req: "UI-17" }, async () => {
      await page.getByTestId("users-sort").selectOption("-created");
      await expect(page.getByTestId("users-table").locator("tbody tr").first()).toContainText(
        "user120@example.org",
      );
    }),
    then("the last page shows the last twenty users and no next page", { req: "UI-17" }, async () => {
      await page.getByTestId("users-sort").selectOption("created");
      await page.getByTestId("pager-last").click();
      await expect(range).toHaveText("101–120 of 120");
      await expect(page.getByTestId("pager-next")).toBeDisabled();
    }),
    given("the admin is on page 2 of the users from one provider, searching user", { req: "UI-17" }, async () => {
      await page.getByTestId("users-filter-issuer").selectOption(USERS_IDP);
      await page.getByTestId("users-search").fill("user");
      await expect(range).toHaveText("1–50 of 99");
      await page.getByTestId("pager-next").click();
      await expect(range).toHaveText("51–99 of 99");
    }),
    then("a reload shows the same search, filter and page", { req: "UI-17" }, async () => {
      await page.reload();
      await expect(range).toHaveText("51–99 of 99");
      await expect(page.getByTestId("users-search")).toHaveValue("user");
      await expect(page.getByTestId("users-filter-issuer")).toHaveValue(USERS_IDP);
    }),
    when("the admin deactivates a user on page 3 of the non-admins", { req: "UI-17" }, async () => {
      await page.getByTestId("users-clear-filters").click();
      await page.getByTestId("users-filter-role").selectOption("user");
      await page.getByTestId("pager-last").click();
      await expect(range).toHaveText("101–120 of 120");
      await page.getByTestId("deactivate-user-user101@example.org").click();
    }),
    then("the user shows as inactive, and the filter and page stay", { req: "AUTH-20" }, async () => {
      await expect(page.getByTestId("reactivate-user-user101@example.org")).toBeVisible();
      await expect(page.getByTestId("user-user101@example.org")).toContainText("inactive");
      await expect(range).toHaveText("101–120 of 120");
      await expect(page).toHaveURL(/role=user/);
      await expect(page).toHaveURL(/page=3/);
    }),
  ]);
});

// Deleting forgets a user but does not keep them out: jane, deleted, signs in again and
// is a new user. The search in the URL stays through the deletion.
test(testTitle("E2E-53"), async ({ page, browser, steps }) => {
  const jane = await browser.newContext({ storageState: { cookies: [], origins: [] } });
  const janePage = await jane.newPage();
  const signInAsJane = async () => {
    await janePage.context().clearCookies();
    await janePage.goto("/upstreams");
    await janePage.waitForURL(/(localhost|keycloak):8080/, { timeout: 30_000 });
    await janePage.locator("#username").fill("jane");
    await janePage.locator("#password").fill("jane");
    await janePage.locator("#kc-login").click();
    await janePage.waitForURL(/\/catalogue/, { timeout: 30_000 });
  };
  const janeRow = () => page.getByTestId("user-jane@example.com");
  let deletedId = "";
  try {
    await steps.play([
      given("jane has signed in, and the admin searches for her", { req: "UI-18" }, async () => {
        await signInAsJane();
        await page.goto("/users?q=jane");
        await expect(janeRow()).toBeVisible();
        deletedId = (await janeRow().getAttribute("data-user-id")) ?? "";
      }),
      when("the admin opens Delete on her row", { req: "UI-18" }, async () => {
        await page.getByTestId("delete-user-jane@example.com").click();
      }),
      then("the confirmation names her, says she can come back, and offers Deactivate", { req: "UI-18" }, async () => {
        const dialog = page.getByTestId("delete-user-dialog");
        await expect(dialog).toContainText("jane@example.com");
        await expect(dialog).toContainText("come back as a new user");
        await expect(page.getByTestId("deactivate-instead")).toBeVisible();
      }),
      when("the admin cancels", { req: "UI-18" }, async () => {
        await page.getByTestId("cancel-delete-user").click();
      }),
      then("she is still listed", { req: "UI-18" }, async () => {
        await expect(page.getByTestId("delete-user-dialog")).toHaveCount(0);
        await expect(janeRow()).toBeVisible();
      }),
      when("the admin deletes her", { req: "AUTH-41" }, async () => {
        await page.getByTestId("delete-user-jane@example.com").click();
        await page.getByTestId("confirm-delete-user").click();
      }),
      then("she is gone and the search stays in the URL", { req: "UI-18" }, async () => {
        await expect(janeRow()).toHaveCount(0);
        expect(new URL(page.url()).searchParams.get("q")).toBe("jane");
      }),
      when("she signs in at the identity provider again", { req: "AUTH-41" }, async () => {
        await signInAsJane();
      }),
      then("she is listed again as a new user", { req: "AUTH-41" }, async () => {
        await page.reload();
        await expect(janeRow()).toBeVisible();
        expect(await janeRow().getAttribute("data-user-id")).not.toBe(deletedId);
      }),
      then("the admin's own row offers no Delete", { req: "UI-18" }, async () => {
        const me = await (await page.request.get(`${GATEWAY_URL}/api/v1/me`)).json();
        await page.goto("/users");
        const own = page.locator(`[data-user-id="${me.user_id}"]`);
        await expect(own).toBeVisible();
        await expect(own.locator('[data-testid^="delete-user-"]')).toHaveCount(0);
      }),
    ]);
  } finally {
    await jane.close();
  }
});
