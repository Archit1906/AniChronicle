/** Real local Auth, persistent PostgreSQL and Phase 5 browser acceptance proof. */
import assert from "node:assert/strict";
import { randomUUID, randomBytes } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium, expect as baseExpect } from "@playwright/test";
const expect = baseExpect.configure({timeout:60000});
if (process.env.ANI_RUN_AUTH_PROOF !== "true" || process.env.APP_ENV !== "local") throw Error("Local proof opt-in required");
const origin="http://127.0.0.1:3304";
const out=resolve(process.env.ANI_SCREENSHOT_DIR ?? "../docs/phase5-acceptance-screenshots");
await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||"msedge",headless:true});
const email="phase5-audit-"+randomUUID()+"@example.com", password=randomBytes(24).toString("hex");
const first=await browser.newContext({viewport:{width:1440,height:1000}});
const page=await first.newPage();
page.setDefaultTimeout(60000);
async function signIn(p,register,email,password){
  await p.goto(origin+"/login"+(register?"?mode=register":""));
  await p.getByLabel("Email address").fill(email);
  await p.getByLabel("Password",{exact:true}).fill(password);
  await p.getByRole("button",{name:register?"Create account":"Sign in",exact:true}).click();
  await expect(p).toHaveURL(/\/(account|dashboard|onboarding)$/, {timeout:60000});
  await p.goto(origin+"/dashboard");
  await expect(p.getByRole("heading",{name:"Dashboard",exact:true})).toBeVisible();
}
async function capture(p,name){
  await p.screenshot({path:resolve(out,name+".png"),fullPage:true,animations:"disabled"});
}
async function manualForm(p,title,type,total,settings={}){
  await p.goto(origin+"/discover?manual=1");
  const dialog=p.getByRole("dialog");
  await expect(dialog).toBeVisible({timeout:60000});
  await p.getByLabel("Title",{exact:true}).fill(title);
  await p.getByLabel("Media type").selectOption(type);
  if(total!==null) await p.getByLabel(type==="anime"?"Episode total (optional)":"Chapter total (optional)").fill(String(total));
  if(settings.volumes) await p.getByLabel("Volume total (optional)").fill(String(settings.volumes));
  if(settings.catalogueOnly) await p.getByLabel("Add to my library").uncheck();
  else await p.getByLabel("Library status").selectOption(settings.status??"active");
  return dialog.getByRole("button",{name:settings.catalogueOnly?"Create catalogue title":"Add to library",exact:true});
}
async function createTitle(p,title,type,total,settings={}){
  await (await manualForm(p,title,type,total,settings)).click();
  await expect(p).toHaveURL(/\/title\/[a-f0-9-]+$/,{timeout:60000});
  await expect(p.getByRole("heading",{name:title,exact:true}).first()).toBeVisible({timeout:60000});
  return p.url().split("/").at(-1);
}
async function openProgress(p){
  await p.getByRole("button",{name:"Edit progress",exact:true}).first().click();
  return p.getByRole("dialog");
}
async function confirmProgress(p){
  await p.getByRole("button",{name:"Review change",exact:true}).click();
  await p.getByRole("button",{name:"Confirm change",exact:true}).click();
  await expect(p.getByRole("dialog")).toHaveCount(0,{timeout:60000});
}
async function entryEditor(p){
  await p.getByRole("button",{name:"Status and rating",exact:true}).click();
  return p.getByRole("dialog");
}
async function api(p,path){
  const response=await p.request.get(origin+"/api/v1"+path);
  assert.equal(response.status(),200);
  return response.json();
}
try {
  // Genuine registration and empty state.
  await page.goto(origin+"/dashboard");
  await expect(page).toHaveURL(/\/login/);
  await signIn(page,true,email,password);
  await expect(page.getByText("Your library is empty",{exact:true})).toBeVisible({timeout:60000});
  await capture(page,"empty-dashboard");

  // A committed response lost in transit must remain one logical manual creation.
  const retrySubmit=await manualForm(page,"Synthetic Retry Title","anime",3);
  const operationIds=[];
  await page.route("**/api/v1/catalog/manual",async route=>{
    operationIds.push(route.request().postDataJSON().operation_id);
    if(operationIds.length===1){
      const response=await route.fetch();
      assert.equal(response.status(),201);
      await route.abort("failed");
    }else await route.continue();
  });
  await retrySubmit.click();
  await expect(page.getByText(/Could not contact the service/)).toBeVisible({timeout:60000});
  await retrySubmit.click();
  await expect(page).toHaveURL(/\/title\/[a-f0-9-]+$/,{timeout:60000});
  await page.unroute("**/api/v1/catalog/manual");
  assert.equal(operationIds.length,2);
  assert.equal(operationIds[0],operationIds[1]);
  assert.equal((await api(page,"/catalog/search?query=Synthetic%20Retry%20Title")).items.length,1);
  const anime=page.url().split("/").at(-1);

  // Nonsequential logging, separate extra, per-unit undo and confirmed completion.
  await page.getByRole("button",{name:"Log episode 1",exact:true}).click();
  await expect(page.getByRole("button",{name:"Log episode 2",exact:true})).toBeVisible({timeout:60000});
  await openProgress(page);
  await page.getByLabel("Episode label").selectOption({label:"3 · unlogged"});
  await confirmProgress(page);
  await expect(page.getByRole("button",{name:"Log episode 2",exact:true})).toBeVisible({timeout:60000});
  await openProgress(page);
  await page.getByLabel("Log an extra or special unit").check();
  await page.getByLabel("Episode label").fill("Special Prologue");
  await confirmProgress(page);
  await expect(page.getByText(/1 extra/).first()).toBeVisible();
  await page.getByRole("button",{name:"History",exact:true}).click();
  const firstEvent=page.locator(".activity-row").filter({hasText:"episode 1"});
  await firstEvent.getByRole("button",{name:"Undo event",exact:true}).click();
  await page.getByRole("button",{name:"Confirm undo",exact:true}).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button",{name:"Log episode 1",exact:true})).toBeVisible();
  await openProgress(page);
  await page.getByRole("button",{name:"Through a unit",exact:true}).click();
  await page.getByLabel("Episode label").selectOption({label:"3 · completed"});
  await confirmProgress(page);
  await expect(page.getByText(/3 of 3 episodes/).first()).toBeVisible();
  await page.getByRole("button",{name:"Overview",exact:true}).click();
  await capture(page,"completed-progress");
  await entryEditor(page);
  await page.getByLabel("Status",{exact:true}).selectOption("completed");
  await page.getByLabel("Personal rating (optional)").selectOption("8.5");
  await page.getByLabel("Started on").fill("2024-01-01");
  await page.getByLabel("Finished on").fill("2024-01-04");
  await page.getByRole("button",{name:"Save changes",exact:true}).click();
  await page.getByRole("button",{name:"Confirm completion",exact:true}).click();
  await expect(page.getByRole("button",{name:"Start rewatch",exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Notes",exact:true}).click();
  await page.getByLabel("Notes",{exact:true}).fill("Synthetic private notes");
  await page.getByRole("button",{name:"Save notes",exact:true}).click();
  await expect(page.getByText("Library entry saved.",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Start rewatch",exact:true}).click();
  await page.getByRole("button",{name:"Start session",exact:true}).click();
  await expect(page.getByRole("button",{name:"Log episode 1",exact:true})).toBeVisible({timeout:60000});
  await page.getByRole("button",{name:"History",exact:true}).click();
  await expect(page.getByText("Pass 1",{exact:true})).toBeVisible();
  await expect(page.getByText("Pass 2",{exact:true})).toBeVisible();
  await capture(page,"separate-passes");

  // Title-only creation, followed by canonical library addition and chapter logging.
  const manga=await createTitle(page,"Synthetic Catalogue Manga","manga",4,{catalogueOnly:true});
  await expect(page.getByText("Not in your library.",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Add to library",exact:true}).click();
  await expect(page.getByRole("button",{name:"Status and rating",exact:true})).toBeVisible();
  await entryEditor(page);
  await page.getByLabel("Status",{exact:true}).selectOption("active");
  await page.getByRole("button",{name:"Save changes",exact:true}).click();
  await page.getByRole("button",{name:"Log chapter 1",exact:true}).click();
  await expect(page.getByRole("button",{name:"Log chapter 2",exact:true})).toBeVisible();

  // Fractional unknown-total chapter and independent volume completion.
  const reading=await createTitle(page,"Synthetic Fractional Manhwa","manhwa",null,{volumes:2});
  await openProgress(page);
  await page.getByLabel("Chapter label").fill("12.5");
  await page.getByLabel("Activity date").selectOption("date");
  await page.getByLabel("Activity calendar date").fill("2024-02-03");
  await confirmProgress(page);
  await openProgress(page);
  await page.getByLabel("Unit type").selectOption("volume");
  await page.getByLabel("Volume label").selectOption({label:"1 · unlogged"});
  await confirmProgress(page);
  await page.getByRole("button",{name:"Progress",exact:true}).click();
  await expect(page.getByText("Chapter 12.5",{exact:true})).toBeVisible();
  await capture(page,"fractional-reading");
  const savedReading=(await api(page,"/library")).items.find(entry=>entry.title.title_id===reading);
  assert.equal(savedReading.progress.completed_canonical,1);
  assert.equal(savedReading.progress.percentage,null);
  assert.equal(savedReading.volume_progress.completed_canonical,1);
  assert.equal(savedReading.volume_progress.percentage,50);

  // Account preferences including media, genres and theme persist.
  await page.goto(origin+"/settings");
  await page.getByRole("textbox",{name:"Display name",exact:true}).fill("Synthetic Reader");
  await page.getByRole("combobox",{name:"Theme",exact:true}).selectOption("dark");
  await page.getByLabel("Manhwa",{exact:true}).check();
  await page.getByLabel("Favorite genres (comma separated)").fill("Adventure, Fantasy");
  await page.getByRole("button",{name:"Save preferences",exact:true}).click();
  await expect(page.getByText("Account preferences saved.",{exact:true})).toBeVisible();
  await page.reload();
  await expect(page.getByRole("textbox",{name:"Display name",exact:true})).toHaveValue("Synthetic Reader",{timeout:60000});
  await expect(page.getByLabel("Manhwa",{exact:true})).toBeChecked();
  await expect(page.locator("html")).toHaveAttribute("data-theme","dark");
  await capture(page,"persisted-preferences");

  // Another browser changes a rating while this browser has an older revision.
  await page.goto(origin+"/title/"+anime);
  await entryEditor(page);
  await page.getByLabel("Personal rating (optional)").selectOption("7");
  const second=await browser.newContext({viewport:{width:390,height:844}});
  const other=await second.newPage();
  await signIn(other,false,email,password);
  await other.goto(origin+"/title/"+anime);
  await expect(other.getByRole("button",{name:"Log episode 1",exact:true})).toBeVisible();
  await entryEditor(other);
  await other.getByLabel("Personal rating (optional)").selectOption("9");
  await other.getByRole("button",{name:"Save changes",exact:true}).click();
  await expect(other.getByRole("dialog")).toHaveCount(0);
  await page.getByRole("button",{name:"Save changes",exact:true}).click();
  await expect(page.getByText("This record changed. Review the refreshed values before saving again.",{exact:true})).toBeVisible();
  await expect(page.getByLabel("Personal rating (optional)")).toHaveValue("9");
  await page.getByRole("button",{name:"Cancel",exact:true}).click();
  await other.getByRole("button",{name:"Log episode 1",exact:true}).click();
  await expect(other.getByRole("button",{name:"Log episode 2",exact:true})).toBeVisible();
  await capture(other,"independent-mobile");
  await page.reload();
  await expect(page.getByRole("button",{name:"Log episode 2",exact:true})).toBeVisible();

  // Sign-out/sign-in retains the same account's data.
  await page.goto(origin+"/settings");
  await page.getByRole("button",{name:"Sign out",exact:true}).click();
  await expect(page).toHaveURL(/\/login/);
  await signIn(page,false,email,password);
  await page.goto(origin+"/title/"+anime);
  await page.getByRole("button",{name:"Notes",exact:true}).click();
  await expect(page.getByRole("textbox",{name:"Notes",exact:true})).toHaveValue("Synthetic private notes",{timeout:60000});
  const entry=(await api(page,"/library")).items.find(item=>item.title.title_id===anime);
  assert.equal(entry.rating,9);
  const session=(await api(page,"/library/"+entry.entry_id+"/sessions")).items.at(-1);
  const caps=await page.request.get("http://127.0.0.1:8304/v1/capabilities");
  assert.equal((await caps.json()).automatic_discovery,false);

  // Foreign account cannot access the title, entry or session.
  const outsider=await browser.newContext();
  const outsiderPage=await outsider.newPage();
  await signIn(outsiderPage,true,"phase5-outsider-"+randomUUID()+"@example.com",randomBytes(24).toString("hex"));
  await expect(outsiderPage.getByText("Your library is empty",{exact:true})).toBeVisible({timeout:60000});
  for(const path of ["/catalog/titles/"+anime,"/library/"+entry.entry_id,"/sessions/"+session.session_id+"/progress"]){
    assert.equal((await outsiderPage.request.get(origin+"/api/v1"+path)).status(),404);
  }
  assert.equal((await outsiderPage.request.post(origin+"/api/v1/sessions/"+session.session_id+"/progress",{
    headers:{"Origin":origin,"X-Ani-CSRF":"1"},
    data:{operation_id:randomUUID(),expected_revision:session.revision,action:"complete_label",unit_kind:"episode",unit_label:"2"}
  })).status(),404);
  assert.ok(manga);
  await page.goto(origin+"/dashboard");
  await expect(page.getByText("Synthetic Retry Title").first()).toBeVisible({timeout:60000});
  await capture(page,"dashboard");
  console.log("PASS: real Auth, lost-response retry, manual catalogue-only and library addition, episodes/chapters/volumes/extras, undo and range, separate passes, preferences/notes/ratings, stale browser conflict, sign-out/sign-in, independent mobile persistence and cross-account denial.");
} catch (error) {
  console.error("Acceptance stopped at",page.url(), (await page.locator("main").innerText().catch(()=>"(main unavailable)")).slice(0,2000));
  throw error;
} finally {await browser.close();}
