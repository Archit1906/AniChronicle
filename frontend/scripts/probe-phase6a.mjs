/** Local real-auth Phase 6A checklist and timeline acceptance. */
import assert from "node:assert/strict";
import { randomUUID,randomBytes } from "node:crypto";
import { mkdir } from "node:fs/promises";
import { resolve } from "node:path";
import { chromium,expect as baseExpect } from "@playwright/test";
const expect=baseExpect.configure({timeout:60000});
if(process.env.ANI_RUN_AUTH_PROOF!=="true"||process.env.APP_ENV!=="local")throw Error("Local proof opt-in required");
const origin="http://127.0.0.1:3304";
const out=resolve(process.env.ANI_SCREENSHOT_DIR??"../docs/phase6a-screenshots");
await mkdir(out,{recursive:true});
const browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||"msedge",headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1000}});
const page=await context.newPage();
page.setDefaultTimeout(60000);
const email="phase6a-"+randomUUID()+"@example.com",password=randomBytes(24).toString("hex");
async function api(path){const res=await page.request.get(origin+"/api/v1"+path);assert.equal(res.status(),200);return res.json();}
async function capture(name){await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:resolve(out,name+".png"),fullPage:true,animations:"disabled"});}
async function register(){
  await page.goto(origin+"/login?mode=register");
  await page.getByLabel("Email address").fill(email);
  await page.getByLabel("Password",{exact:true}).fill(password);
  await page.getByRole("button",{name:"Create account",exact:true}).click();
  await expect(page).toHaveURL(/\/(account|dashboard|onboarding)$/);
}
async function create(title,kind,total){
  await page.goto(origin+"/discover?manual=1");
  await page.getByLabel("Title",{exact:true}).fill(title);
  await page.getByLabel("Media type").selectOption(kind);
  if(total!==null)await page.getByLabel(kind==="anime"?"Episode total (optional)":"Chapter total (optional)").fill(String(total));
  await page.getByLabel("Library status").selectOption("active");
  await page.getByRole("dialog").getByRole("button",{name:"Add to library",exact:true}).click();
  await expect(page).toHaveURL(/\/title\/[a-f0-9-]+$/);
  const id=page.url().split("/").at(-1);
  await page.getByRole("button",{name:"Progress",exact:true}).click();
  return id;
}
async function confirmBatch(){
  await page.getByRole("button",{name:"Review batch change",exact:true}).click();
  await page.getByRole("button",{name:"Confirm batch change",exact:true}).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
async function addUnit(label,order,settings={}){
  await page.getByRole("button",{name:"Add private unit",exact:true}).click();
  await page.getByLabel("Unit label",{exact:true}).fill(label);
  await page.getByLabel("Explicit order").fill(String(order));
  if(settings.category)await page.getByLabel("Unit category").selectOption(settings.category);
  if(settings.edition)await page.getByLabel("Edition (optional)").fill(settings.edition);
  if(!settings.extra&&!settings.edition)await page.getByLabel("Extra or special unit").uncheck();
  await page.getByRole("button",{name:"Save private unit"}).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
}
try{
  await register();
  const anime=await create("Synthetic Advanced Anime","anime",32);
  await page.getByLabel("Select episode 1",{exact:true}).check();
  await page.getByLabel("Select episode 3",{exact:true}).check();
  await page.getByRole("button",{name:"Complete selected",exact:true}).click();
  await page.getByLabel("Date precision").selectOption("instant");
  await page.getByLabel("Historical timestamp").fill("2024-03-01T00:30:00+05:30");
  await page.getByLabel("Personal event note (optional)").fill("Synthetic batch note");
  await confirmBatch();
  await expect(page.getByRole("button",{name:"Log episode 2",exact:true})).toBeVisible();
  await page.getByLabel("Select episode 2",{exact:true}).check();
  await page.getByRole("button",{name:"Skip selected",exact:true}).click();
  await confirmBatch();
  await expect(page.locator(".advanced-unit-row").filter({hasText:"Episode 2"}).filter({hasText:"Skipped"}).first()).toBeVisible();
  await page.getByRole("button",{name:"Next units"}).click();
  await expect(page.getByLabel("Select episode 26",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Jump to next unit"}).click();
  await expect(page.getByLabel("Select episode 4",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Log range",exact:true}).click();
  await page.getByLabel("From unit").selectOption({label:"4"});
  await page.getByLabel("Through unit").selectOption({label:"6"});
  await confirmBatch();
  await page.getByRole("button",{name:"Clear range",exact:true}).click();
  await page.getByLabel("From unit").selectOption({label:"5"});
  await page.getByLabel("Through unit").selectOption({label:"6"});
  await confirmBatch();
  await addUnit("OVA 1",33000,{category:"ova",extra:true});
  await page.getByRole("searchbox",{name:"Search unit labels"}).fill("OVA");
  await expect(page.getByText("Episode OVA 1 · Extra · ova",{exact:true})).toBeVisible();
  await page.getByRole("button",{name:"Log",exact:true}).click();
  await confirmBatch();
  await capture("anime-checklist");
  await page.getByRole("button",{name:"Complete session",exact:true}).click();
  await page.getByRole("button",{name:"Confirm session completion",exact:true}).click();
  await expect(page.getByRole("button",{name:"Start rewatch"})).toBeVisible();
  await page.getByRole("button",{name:"Start rewatch"}).click();
  await page.getByRole("button",{name:"Start session",exact:true}).click();
  await expect(page.getByRole("button",{name:"Log episode 1",exact:true})).toBeVisible();
  await page.getByRole("button",{name:"History",exact:true}).click();
  await expect(page.getByText("Pass 1",{exact:true})).toBeVisible();
  await expect(page.getByText("Pass 2",{exact:true})).toBeVisible();
  await capture("session-history");
  const reading=await create("Synthetic Advanced Manhua","manhua",null);
  await addUnit("0",0,{category:"prologue"});
  await addUnit("12.5",12500);
  await addUnit("12.5",12501,{edition:"Deluxe",category:"bonus"});
  const fractional=page.locator(".advanced-unit-row").filter({hasText:"Chapter 12.5"}).filter({hasNotText:"Deluxe"});
  await fractional.getByRole("button",{name:"Log",exact:true}).click();
  await page.getByLabel("Date precision").selectOption("date");
  await page.getByLabel("Historical date",{exact:true}).fill("2023-12-18");
  await page.getByLabel("Personal event note (optional)").fill("Synthetic reading note");
  await confirmBatch();
  await expect(fractional.getByText("2023-12-18",{exact:true})).toBeVisible();
  await capture("fractional-edition-checklist");
  await page.getByRole("button",{name:"Volumes",exact:true}).click();
  await addUnit("1",1000);
  await page.getByRole("button",{name:"Log",exact:true}).click();
  await confirmBatch();
  const readingEntry=(await api("/library")).items.find(item=>item.title.title_id===reading);
  assert.equal(readingEntry.progress.completed_canonical,1);
  assert.equal(readingEntry.volume_progress.completed_canonical,1);
  assert.equal(readingEntry.volume_progress.percentage,null);
  await capture("independent-volume-checklist");
  await page.goto(origin+"/activity");
  await page.getByRole("combobox",{name:"Title",exact:true}).selectOption(reading);
  await page.getByRole("button",{name:"Apply filters"}).click();
  await expect(page.getByText("Synthetic reading note",{exact:true})).toBeVisible();
  const chapter=page.locator(".activity-row").filter({hasText:"chapter 12.5"});
  await chapter.getByRole("button",{name:"Correct date",exact:true}).click();
  await page.getByLabel("Historical date",{exact:true}).fill("2023-12-19");
  await page.getByRole("button",{name:"Review date correction"}).click();
  await page.getByRole("button",{name:"Confirm date correction"}).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("heading",{name:"2023-12-19",exact:true})).toBeVisible();
  await capture("filtered-activity-timeline");
  await page.getByLabel("Unknown dates only").check();
  await page.getByRole("button",{name:"Apply filters"}).click();
  await expect(page.getByRole("heading",{name:"Unknown Date",exact:true})).toBeVisible();
  await page.setViewportSize({width:390,height:844});
  await page.goto(origin+"/title/"+reading);
  await page.getByRole("button",{name:"Progress",exact:true}).click();
  await expect(page.getByText("Chapter 12.5",{exact:true})).toBeVisible();
  assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=window.innerWidth),true);
  await capture("mobile-checklist");
  assert.ok(anime);
  console.log("PASS: private edition and OVA units, checklist selection, exact and date-only history, skipped units, range preview and corrections, pagination and resume, sessions, volume independence, filtered activity and mobile persistence.");
}catch(error){console.error("Phase 6A proof stopped at",page.url(),(await page.locator("main").innerText().catch(()=>"(main unavailable)")).slice(0,1800));throw error;}
finally{await browser.close();}
