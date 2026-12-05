import type { APIRequestContext } from "@playwright/test";
import { adminApi, STORAGE } from "./flows";
import { SLIDESHOW_TAG, expect, given, test, then, when } from "./slideshow/fixture";
import { testTitle } from "./spec-map";

// The docs' slideshows of the everyday tasks (tests/slideshow/README.md). Each records in
// light and dark while it asserts its task, with captions for an operator reading the guide.
// The names are fixed and presentable, and every scenario removes what it made before and after.

test.use({ storageState: STORAGE });

const ECHO_URL = "http://echo-mcp:9000/mcp";
const SERVER = "toolbox";
const BUNDLE = "assistant-tools";
const ENDPOINT = "assistant";
const KEY = "assistant-script";

/** Removes what these slideshows create; a missing resource is not an error. */
async function cleanUp(api: APIRequestContext): Promise<void> {
  const keys = (await (await api.get("api-keys?limit=200")).json()) as {
    items: { id: string; name: string }[];
  };
  for (const key of keys.items.filter((k) => k.name === KEY)) await api.delete(`api-keys/${key.id}`);
  await api.delete(`endpoints/${ENDPOINT}`);
  await api.delete(`bundles/${BUNDLE}`);
  await api.delete(`upstreams/${SERVER}`);
}

/** The bundle the later slideshows start from: the seeded echo server as its member. */
async function bundleWithEcho(api: APIRequestContext): Promise<void> {
  const created = await api.put(`bundles/${BUNDLE}`, {
    data: { name: BUNDLE, description: "Tools for the support assistant" },
  });
  expect(created.ok()).toBeTruthy();
  expect((await api.put(`bundles/${BUNDLE}/upstreams/echo`, { data: { enabled: true } })).ok()).toBeTruthy();
}

test(testTitle("E2E-46"), { tag: SLIDESHOW_TAG }, async ({ page, steps, slides }) => {
  const api = await adminApi();
  await cleanUp(api);

  await steps.play([
    given("the admin on the Upstream servers page", { req: "UPS-2" }, async () => {
      await page.goto("/upstreams");
      await expect(page.getByTestId("register-server")).toBeVisible();
      slides.heading("Register an upstream server");
      slides.narrate(
        "An upstream server is an MCP server bundlemcp forwards calls to. Register it once; every bundle can then use it.",
      );
    }),
    when("checking the server's URL", { req: "UPS-11" }, async () => {
      await slides.fill("Enter the server's MCP address", page.getByTestId("create-url"), ECHO_URL);
      await slides.click("Click Check to connect to it before registering", page.getByTestId("create-inspect"), {
        ready: page.getByTestId("inspection-state").getByText("ready"),
        result: "bundlemcp connected and shows what the server offers, and whether it needs credentials.",
        highlights: [{ label: "Inspection", locator: page.getByTestId("inspection") }],
      });
    }),
    when("registering it under a name", { req: "UPS-2" }, async () => {
      await slides.fill(
        "Give it a short name; tools are presented as name__tool",
        page.getByTestId("create-name"),
        SERVER,
      );
      await slides.click("Click Register", page.getByTestId("create-submit"));
      await page.waitForURL(new RegExp(`/upstreams/${SERVER}$`));
    }),
    then("its tools are discovered", { req: "UPS-17" }, async () => {
      // Registering starts discovery in the background; the page shows the tools once it is
      // done, so the screenshot waits for that rather than racing it.
      await expect(async () => {
        await page.reload();
        await expect(page.getByTestId("tool-echo")).toBeVisible({ timeout: 2_000 });
      }).toPass({ timeout: 30_000 });
      await page.getByTestId("tools-table").scrollIntoViewIfNeeded();
      await slides.shot(
        "bundlemcp discovers the server's tools by itself. Refresh tools fetches them again after the server changes.",
        {
          highlights: [{ label: "Discovered tools", locator: page.getByTestId("tools-table") }],
          hero: true,
        },
      );
    }),
  ]);

  await cleanUp(api);
});

test(testTitle("E2E-47"), { tag: SLIDESHOW_TAG }, async ({ page, steps, slides }) => {
  const api = await adminApi();
  await cleanUp(api);

  await steps.play([
    given("the admin on the Bundles page", { req: "BND-6" }, async () => {
      await page.goto("/bundles");
      await expect(page.getByTestId("bundles-table")).toBeVisible();
      slides.heading("Create the bundle");
      slides.narrate("A bundle is the set of tools one client sees, drawn from one or more upstream servers.");
    }),
    when("creating a bundle", { req: "BND-6" }, async () => {
      await slides.fill("Name the bundle", page.getByTestId("create-name"), BUNDLE);
      await slides.fill(
        "Describe who it is for",
        page.getByTestId("create-description"),
        "Tools for the support assistant",
      );
      await slides.click("Click Create", page.getByTestId("create-submit"), {
        ready: page.getByTestId(`row-${BUNDLE}`),
        result: "The bundle is listed. It holds no tools yet.",
        highlights: [{ label: "New bundle", locator: page.getByTestId(`row-${BUNDLE}`) }],
      });
      await slides.click("Open it", page.getByTestId(`open-${BUNDLE}`));
      await page.waitForURL(new RegExp(`/bundles/${BUNDLE}$`));
    }),
    when("adding the echo server as a member", { req: "BND-4" }, async () => {
      slides.heading("Add upstream servers");
      await slides.select("Choose an upstream server", page.getByTestId("member-select"), "echo");
      await slides.click("Click Add", page.getByTestId("member-add"), {
        ready: page.getByTestId("member-echo"),
        result: "echo is a member of the bundle.",
        highlights: [{ label: "Members", locator: page.getByTestId("members-table") }],
      });
    }),
    then("its tools appear, each named server__tool", { req: "BND-12" }, async () => {
      const row = page.getByTestId("curation-echo__echo");
      await expect(row).toContainText("echo__echo");
      await row.scrollIntoViewIfNeeded();
      await slides.shot(
        "Its tools are in the bundle, each named after its server. Switch off any the client should not see.",
        { highlights: [{ label: "Tools", locator: page.getByTestId("curation-table") }], hero: true },
      );
    }),
  ]);

  await cleanUp(api);
});

test(testTitle("E2E-48"), { tag: SLIDESHOW_TAG }, async ({ page, steps, slides }) => {
  const api = await adminApi();
  await cleanUp(api);
  await bundleWithEcho(api);

  await steps.play([
    given("the admin on the page of a bundle without an endpoint", { req: "EP-7" }, async () => {
      await page.goto(`/bundles/${BUNDLE}`);
      await expect(page.getByTestId("create-endpoint-name")).toBeVisible();
      slides.heading("Create the endpoint");
      slides.narrate("An endpoint is the URL a client connects to. It serves one bundle, and decides who may use it.");
    }),
    when("creating an endpoint for API keys", { req: "EP-7" }, async () => {
      await page.getByTestId("create-endpoint-name").scrollIntoViewIfNeeded();
      await slides.fill("Name the endpoint; it becomes part of its URL", page.getByTestId("create-endpoint-name"), ENDPOINT);
      await slides.check("Allow API keys", page.getByTestId("auth-mode-api_key"));
      await page.getByTestId("auth-mode-oauth").uncheck();
      await slides.click("Click Create", page.getByTestId("create-endpoint-submit"), {
        ready: page.getByTestId(`bundle-endpoint-${ENDPOINT}`),
      });
      await slides.click("Open the new endpoint", page.getByTestId(`bundle-endpoint-${ENDPOINT}`));
    }),
    then("the endpoint shows the URL to connect to", { req: "EP-7" }, async () => {
      await expect(page.getByTestId("connection-url")).toContainText(`/${ENDPOINT}/mcp`);
      await slides.shot("The endpoint's page shows the URL a client connects to.", {
        highlights: [{ label: "Connection URL", locator: page.getByTestId("connection-url") }],
      });
    }),
    when("creating a key for this endpoint only", { req: "AUTH-23" }, async () => {
      slides.heading("Give a script a key");
      await page.goto("/api-keys");
      await expect(page.getByTestId("keys-table")).toBeVisible();
      await slides.fill("On the API keys page, name the key after who uses it", page.getByTestId("key-name"), KEY);
      await slides.select("Choose an endpoint key", page.getByTestId("key-kind"), "endpoint");
      await slides.check("Limit it to the new endpoint", page.getByTestId(`scope-${ENDPOINT}`));
      slides.volatile(page.getByTestId("created-key-value"));
      // The new key's prefix, shown in its row, is as random as the key.
      slides.volatile(page.getByTestId(`key-${KEY}`).getByRole("cell").nth(1));
      await slides.click("Click Create", page.getByTestId("key-create"), {
        ready: page.getByTestId("created-key-value"),
        result: "The key is shown once. Copy it now: a client sends it as a bearer token to the endpoint's URL.",
        highlights: [{ label: "Copy it now", locator: page.getByTestId("created-key-banner") }],
        hero: true,
      });
      await expect(page.getByTestId("created-key-value")).toContainText("bmcp_");
      await expect(page.getByTestId(`scope-cell-${KEY}`)).toHaveText(ENDPOINT);
    }),
  ]);

  await cleanUp(api);
});

test(testTitle("E2E-49"), { tag: SLIDESHOW_TAG }, async ({ page, steps, slides }) => {
  await steps.play([
    given("the admin on the Inspector page", { req: "UI-9" }, async () => {
      await page.goto("/inspector");
      await expect(page.getByTestId("inspector-page")).toBeVisible();
      slides.heading("Connect to a server");
      slides.narrate("The Inspector calls a server's tools by hand, to see what a client would get back.");
    }),
    when("connecting to the echo upstream server", { req: "UI-9" }, async () => {
      await slides.check("Choose to inspect a registered upstream server", page.getByTestId("inspector-kind-upstream"));
      await slides.select("Pick the server", page.getByTestId("inspector-upstream"), "echo");
      await slides.click("Click Connect", page.getByTestId("inspector-connect"), {
        ready: page.getByTestId("inspector-tool-echo"),
        result: "The Inspector shows the server's name, protocol version and capabilities, and lists its tools.",
        highlights: [{ label: "Tools", locator: page.getByTestId("inspector-tools") }],
      });
    }),
    when("calling the echo tool with a text", { req: "UI-9" }, async () => {
      slides.heading("Call a tool");
      await slides.click("Choose a tool", page.getByTestId("inspector-tool-echo"), {
        ready: page.getByTestId("inspector-arg-text"),
      });
      await slides.fill(
        "Fill in its arguments; the form follows the tool's input schema",
        page.getByTestId("inspector-arg-text"),
        "Hello from the docs",
      );
      // "Result in 15 ms (connecting: 11 ms)": both timings differ in every run.
      slides.volatile(page.getByText(/^Result in \d+ ms/));
      await slides.click("Click Call", page.getByTestId("inspector-call"), {
        ready: page.getByTestId("inspector-result"),
      });
    }),
    then("the result and the call's duration are shown", { req: "UI-9" }, async () => {
      await expect(page.getByTestId("inspector-result")).toContainText("Hello from the docs");
      await expect(page.getByTestId("inspector-outcome")).toHaveAttribute("data-error", "false");
      await page.getByTestId("inspector-result").scrollIntoViewIfNeeded();
      await slides.shot("The tool's result is shown as the server returned it, with how long the call took.", {
        highlights: [{ label: "Result", locator: page.getByTestId("inspector-result") }],
        hero: true,
      });
    }),
  ]);
});
