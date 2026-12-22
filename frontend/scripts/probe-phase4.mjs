/** Local, opt-in browser verification using genuine disposable Supabase Auth. */
import assert from "node:assert/strict";
import { randomUUID, randomBytes } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium, expect as baseExpect } from "@playwright/test";
const expect = baseExpect.configure({ timeout: 15000 });

if (
  process.env.ANI_RUN_AUTH_PROOF !== "true" ||
  process.env.APP_ENV !== "local" ||
  process.env.DEV_FIXTURE_MODE !== "true"
) {
  throw new Error("Explicit local fixture/auth proof opt-in required");
}
const origin = "http://127.0.0.1:3304";
const output = resolve(
  process.env.ANI_SCREENSHOT_DIR ?? "../docs/phase4-screenshots",
);
await mkdir(output, { recursive: true });
const browser = await chromium.launch({
  channel: process.env.PLAYWRIGHT_CHANNEL || "msedge",
  headless: true,
});
const context = await browser.newContext({
  viewport: { width: 1440, height: 1000 },
  reducedMotion: "reduce",
});
const page = await context.newPage();
page.setDefaultTimeout(25000);
const errors = [];
page.on("pageerror", (error) => {
  errors.push(error.name);
});
const visit = async (path) => {
  await page.goto(origin + path, { waitUntil: "networkidle" });
};
const capture = async (name) => {
  await page.screenshot({
    path: resolve(output, name + ".png"),
    fullPage: true,
    animations: "disabled",
    caret: "initial",
  });
};
async function theme(value) {
  await page.evaluate((value) => {
    localStorage.setItem("ani-theme", value);
    document.documentElement.dataset.preference = value;
    document.documentElement.dataset.theme = value;
    window.dispatchEvent(new Event("ani-theme"));
  }, value);
  await expect(page.locator("html")).toHaveAttribute("data-theme", value);
  await page.evaluate(() => document.fonts.ready);
}
async function widthCheck(width, path) {
  await page.setViewportSize({ width, height: 900 });
  await visit(path);
  await expect(page.getByRole("main")).toBeVisible();
  const size = await page.evaluate(() => ({
    viewport: innerWidth,
    document: document.documentElement.scrollWidth,
  }));
  assert.ok(
    size.document <= size.viewport + 2,
    `Horizontal overflow at ${width}px on ${path}: ${size.document} > ${size.viewport}`,
  );
}
try {
  await visit("/dashboard");
  await expect(page).toHaveURL(/\/login/);
  await expect(
    page.getByRole("heading", { name: "Sign in to AniChronicles" }),
  ).toBeVisible();
  for (const value of ["light", "dark"]) {
    await theme(value);
    await capture(`signin-${value}`);
  }
  const email = "phase4-" + randomUUID() + "@example.com";
  const password = randomBytes(24).toString("hex");
  await visit("/login?mode=register");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page).toHaveURL(/\/account$/);
  await expect(
    page.getByRole("heading", { name: "Your account" }),
  ).toBeVisible();
  await expect(page.getByText("Display name", { exact: true })).toBeVisible();
  await page.getByRole("link", { name: "Optional onboarding" }).click();
  await expect(page.getByRole("heading", { name: "Set up your library" })).toBeVisible();
  await page.getByRole("button", { name: "Start with an empty library" }).click();
  await expect(page.getByRole("heading", { name: "Your library is empty" })).toBeVisible();
  await visit("/dashboard");
  await expect(
    page.getByRole("heading", { name: "Dashboard", exact: true }),
  ).toBeVisible();
  await expect(
    page.getByText("Development preview", { exact: false }).first(),
  ).toBeVisible();
  console.log(
    "Protected redirect, real registration, typed profile bootstrap and dashboard: PASS",
  );

  const pages = [
    ["dashboard", "/dashboard"],
    ["discover", "/discover"],
    ["anime-library", "/library/anime"],
    ["reading-library", "/library/reading"],
    ["anime-detail", "/title/00000000-0000-0000-0000-000000000001"],
    ["reading-detail", "/title/00000000-0000-0000-0000-000000000003"],
    ["settings", "/settings"],
    ["onboarding", "/onboarding"],
  ];
  for (const mode of ["light", "dark"]) {
    for (const [name, path] of pages) {
      await visit(path);
      await theme(mode);
      await expect(
        page.getByRole("main").getByRole("heading", { level: 1 }),
      ).toBeVisible();
      await capture(`${name}-${mode}`);
      if (name === "reading-detail") {
        await page.getByRole("button", { name: "Edit progress", exact: true }).click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await capture(`progress-editor-${mode}`);
        await page.getByRole("button", { name: "Cancel", exact: true }).click();
      }
    }
  }
  await visit("/discover");
  await page
    .getByRole("textbox", { name: "Search titles and aliases" })
    .fill("Observatory of Violet");
  await page
    .getByRole("textbox", { name: "Search titles and aliases" })
    .press("Enter");
  await expect(page.getByText("Search results · 1")).toBeVisible();
  await page.getByRole("button", { name: "Add manually", exact: true }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page
    .getByLabel("Title", { exact: true })
    .fill("Fictional Paper Chronicle");
  await page.getByLabel("Media type", { exact: true }).selectOption("manga");
  await page.getByLabel("Library status").selectOption("active");
  await page.getByRole("button", { name: "Preview add", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Fictional Paper Chronicle" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Edit progress", exact: true })
    .click();
  await page.getByLabel("Chapter label").fill("0");
  await page.getByRole("button", { name: "Review change" }).click();
  await expect(
    page.getByText("Preview: Log chapter 0", { exact: false }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Confirm preview change" }).click();
  await expect(page.getByText(/1 chapters completed/).first()).toBeVisible();
  await page.getByRole("button", { name: "Status and rating" }).click();
  await page.getByLabel("Personal rating (optional)").selectOption("8.5");
  await page.getByRole("button", { name: "Preview update" }).click();
  await expect(
    page.getByText("Personal rating: 8.5 / 10", { exact: false }),
  ).toBeVisible();
  await page.getByRole("link", { name: "My Manga", exact: true }).click();
  await page
    .getByRole("textbox", { name: "Search library" })
    .fill("Fictional Paper Chronicle");
  await expect(
    page.getByRole("heading", { name: "Fictional Paper Chronicle" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "List view" }).click();
  await expect(page.locator(".list-row")).toHaveCount(1);
  console.log(
    "Alias search, manual preview addition, chapter zero, rating and library filter/list: PASS",
  );

  await page.getByRole("link", { name: "Discover", exact: true }).click();
  await page
    .getByRole("textbox", { name: "Search titles and aliases" })
    .fill("Silver Comet Sketchbook");
  await page
    .getByRole("textbox", { name: "Search titles and aliases" })
    .press("Enter");
  await page.getByRole("button", { name: "Preview add", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Silver Comet Sketchbook" }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "Edit progress", exact: true })
    .click();
  await page.getByLabel("Chapter label").fill("12.5");
  await page.getByRole("button", { name: "Review change" }).click();
  await page.getByRole("button", { name: "Confirm preview change" }).click();
  await page
    .getByRole("button", { name: "Edit progress", exact: true })
    .click();
  await page.getByLabel("Unit type").selectOption("volume");
  await page.getByLabel("Volume label").fill("1");
  await page.getByRole("button", { name: "Review change" }).click();
  await page.getByRole("button", { name: "Confirm preview change" }).click();
  await expect(page.getByText("1 read", { exact: true })).toBeVisible();
  console.log(
    "Untracked catalogue addition, fractional chapter and independent volume preview: PASS",
  );

  await visit("/dashboard");
  const selector = page.getByLabel("Preview state");
  await selector.selectOption("empty");
  await expect(
    page.getByRole("heading", { name: "Your library is empty" }),
  ).toBeVisible();
  await capture("dashboard-empty");
  await selector.selectOption("loading");
  await expect(page.getByRole("status", { name: "Loading" })).toBeVisible();
  await selector.selectOption("error");
  await expect(
    page.getByRole("heading", { name: "Service unavailable" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Retry", exact: true }).click();
  await expect(selector).toHaveValue("ready");
  console.log("Empty, loading, error and retry preview states: PASS");

  for (const width of [320, 375, 390, 768, 1024, 1440, 1920]) {
    for (const path of [
      "/dashboard",
      "/discover",
      "/library/reading",
      "/title/00000000-0000-0000-0000-000000000003",
    ])
      await widthCheck(width, path);
    console.log(`Responsive checks ${width}px: PASS`);
  }
  await page.setViewportSize({ width: 390, height: 844 });
  for (const mode of ["light", "dark"]) {
    for (const [name, path] of [
      ["dashboard", "/dashboard"],
      ["reading-library", "/library/reading"],
      ["reading-detail", "/title/00000000-0000-0000-0000-000000000003"],
    ]) {
      await visit(path);
      await theme(mode);
      await capture(`mobile-${name}-${mode}`);
      if (name === "reading-library") {
        await page.getByRole("button", { name: "Filters", exact: true }).click();
        await expect(page.getByRole("dialog")).toBeVisible();
        await capture(`mobile-filters-${mode}`);
        await page.keyboard.press("Escape");
        await expect(page.getByRole("dialog")).toBeHidden();
      }
    }
  }
  await page.getByRole("button", { name: "Open menu" }).click();
  await expect(
    page.getByRole("navigation", { name: "Mobile navigation" }),
  ).toBeVisible();
  await capture("mobile-navigation-dark");
  await page
    .getByRole("navigation", { name: "Mobile navigation" })
    .getByRole("link", { name: "Dashboard", exact: true })
    .focus();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("navigation", { name: "Mobile navigation" }),
  ).toBeHidden();
  await expect(page.getByRole("button", { name: "Open menu" })).toBeFocused();
  await page.getByRole("button", { name: "Open menu" }).click();
  await page
    .getByRole("navigation", { name: "Mobile navigation" })
    .getByRole("link", { name: "Settings", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Settings", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Light", exact: true }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await page.getByRole("button", { name: "Open menu" }).click();
  await page
    .getByRole("navigation", { name: "Mobile navigation" })
    .getByRole("button", { name: "Sign out", exact: true })
    .click();
  await expect(page).toHaveURL(/\/login\?status=signed-out/);
  await visit("/library/reading");
  await expect(page).toHaveURL(/\/login/);
  console.log(
    "Mobile navigation, theme switch, real logout and protected route: PASS",
  );
  assert.deepEqual(errors, [], "No uncaught browser exceptions");
  console.log("All Phase 4 browser proof checks passed.");
} finally {
  await context.close();
  await browser.close();
}
