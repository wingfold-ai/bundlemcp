import { defineConfig } from "@playwright/test";

// UI integration tests against the running compose stack:
//   docker compose -f deploy/docker-compose.yml up -d --build
//   cd apps/web && npx playwright test
//
// Set PW_VIDEO=1 to record a watchable run (video of every test, plus slow
// motion so the steps are followable). Off by default to keep runs fast:
//   PW_VIDEO=1 npx playwright test
//
// Tests tagged @slideshow also record the docs' slideshows (tests/slideshow/README.md). They
// run once per colour scheme, in the slides-light and slides-dark projects, and nowhere else;
// every other test runs in e2e.
const recording = process.env.PW_VIDEO === "1";
const SLIDESHOW = /@slideshow/;
// The docs show slideshows about 1100 px wide; a desktop window a little larger keeps the
// admin app's layout as operators see it.
const SLIDE_VIEWPORT = { width: 1280, height: 800 };

export default defineConfig({
  testDir: "./tests",
  timeout: recording ? 180_000 : 60_000,
  workers: 1, // the stack is stateful; keep flows deterministic
  retries: 0,
  // The HTML report keeps every trace and video of the run under
  // playwright-report/, so a recorded run survives the next run's cleanup of
  // test-results/; stage-recordings.mjs builds the spec-linked gallery from it.
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: process.env.WEB_URL ?? "http://localhost:3000",
    trace: "retain-on-failure",
    viewport: { width: 1280, height: 720 },
    video: recording ? { mode: "on", size: { width: 1280, height: 720 } } : "off",
    launchOptions: recording ? { slowMo: 400 } : {},
  },
  globalSetup: "./tests/global-setup.ts",
  projects: [
    { name: "e2e", grepInvert: SLIDESHOW },
    {
      name: "slides-light",
      grep: SLIDESHOW,
      use: { colorScheme: "light", viewport: SLIDE_VIEWPORT },
    },
    {
      name: "slides-dark",
      grep: SLIDESHOW,
      use: { colorScheme: "dark", viewport: SLIDE_VIEWPORT },
    },
  ],
});
