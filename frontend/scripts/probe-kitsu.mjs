/** Browser proof with disposable Auth and strictly synthetic provider results. */
import assert from "node:assert/strict";
import { randomUUID, randomBytes } from "node:crypto";
import { chromium, expect } from "@playwright/test";

if (process.env.ANI_RUN_KITSU_UI_PROOF !== "true" || process.env.APP_ENV !== "local") {
  throw Error("Explicit isolated Kitsu UI proof opt-in required");
}
const origin = "http://127.0.0.1:3304";
const browser = await chromium.launch({ channel: process.env.PLAYWRIGHT_CHANNEL || "msedge", headless: true });
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  page.setDefaultTimeout(30000);
  const externalRequests = [];
  page.on("request", request => {
    if (new URL(request.url()).hostname.endsWith("kitsu.io") || new URL(request.url()).hostname.endsWith("kitsu.app")) {
      externalRequests.push(request.url());
    }
  });
  await page.goto(origin + "/login?mode=register");
  await page.getByLabel("Email address").fill("kitsu-proof-" + randomUUID() + "@example.com");
  await page.getByLabel("Password", { exact: true }).fill(randomBytes(24).toString("hex"));
  await page.getByRole("button", { name: "Create account", exact: true }).click();
  await expect(page).toHaveURL(/\/account$/, { timeout: 30000 });
  await page.goto(origin + "/discover?q=Synthetic+Kitsu");
  await expect(page.getByRole("heading", {name:"Synthetic Kitsu Celestial Anime"})).toBeVisible({timeout:30000});
  const anime = page.locator("article").filter({ hasText: "Synthetic Kitsu Celestial Anime" });
  await expect(anime.getByText("Community rating: 82.25 / 100", {exact:true})).toBeVisible();
  await expect(anime.getByText(/12 episodes/)).toBeVisible();
  await expect(anime.getByRole("button", { name: "Add to library" })).toBeDisabled();
  await anime.getByRole("button", { name: "View details" }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByText("Original fictional metadata for the isolated UI proof.")).toBeVisible();
  await expect(dialog.getByRole("button", { name:"Add to library" })).toBeDisabled();
  await dialog.getByRole("button", { name: "Close", exact: true }).click();
  await expect(page.getByRole("heading", {name:"Synthetic Kitsu Celestial Manga"})).toBeVisible();
  await page.goto(origin + "/discover?manual=1");
  await page.getByLabel("Title", {exact:true}).fill("Synthetic Manual Tracking");
  await page.getByLabel("Episode total (optional)").fill("3");
  await page.getByLabel("Library status").selectOption("active");
  await page.getByRole("dialog").getByRole("button", {name:"Add to library",exact:true}).click();
  await expect(page).toHaveURL(/\/title\/[a-f0-9-]+$/, {timeout:30000});
  await page.getByRole("button", {name:"Log episode 1",exact:true}).click();
  await expect(page.getByRole("button", {name:"Log episode 2",exact:true})).toBeVisible({timeout:30000});
  await page.goto(origin + "/discover?q=Synthetic+outage");
  await expect(page.getByRole("heading", {name:"External catalogue unavailable"})).toBeVisible({timeout:30000});
  await page.goto(origin + "/dashboard");
  await expect(page.getByText("Synthetic Manual Tracking").first()).toBeVisible({timeout:30000});
  assert.deepEqual(externalRequests, []);
  console.log("PASS: synthetic authenticated search, source metadata, distinct community rating, protected import, details, provider outage and persisted manual tracking; no provider browser requests.");
} finally {
  await browser.close();
}
