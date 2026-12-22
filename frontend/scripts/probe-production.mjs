import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { readFile,readdir } from "node:fs/promises";
import { join } from "node:path";
import { chromium,expect } from "@playwright/test";

const origin="http://127.0.0.1:8305";
const connected=process.env.ANI_RUN_AUTH_PROOF==="true"&&process.env.APP_ENV==="local";
const env={...process.env,APP_ENV:"local",DEV_FIXTURE_MODE:"false",APP_ORIGIN:origin,
  BACKEND_API_BASE_URL:connected?"http://127.0.0.1:8304":"http://127.0.0.1:8306"};
if(!connected){
  env.NEXT_PUBLIC_SUPABASE_URL="";
  env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY="";
}
const server=spawn(process.execPath,["node_modules/next/dist/bin/next","start","--hostname","127.0.0.1","--port","8305"],{env,stdio:"ignore"});
let browser;
async function waitForServer(){
  for(let n=0;n<60;n++){
    if(server.exitCode!==null)throw new Error("Production server failed to start");
    try{if((await fetch(origin+"/login")).ok)return;}catch{/* startup in progress */}
    await new Promise(r=>setTimeout(r,500));
  }
  throw new Error("Production server startup timed out");
}
async function scan(dir){
  for(const file of await readdir(dir,{withFileTypes:true})){
    const path=join(dir,file.name);
    if(file.isDirectory())await scan(path);
    else if(file.name.endsWith(".js")){
      const content=await readFile(path,"utf8");
      assert.doesNotMatch(content,/Violet Observatory|Lantern Orbit|Paper Moon Archive|Silver Comet Sketchbook|Synthetic Kitsu Celestial|Synthetic Garden/,"Fictional title leaked into a client bundle");
    }
  }
}
try{
  await scan(".next/static");
  console.log("Production client bundles contain no fictional fixture titles: PASS");
  await waitForServer();
  browser=await chromium.launch({channel:process.env.PLAYWRIGHT_CHANNEL||undefined,headless:true});
  const page=await browser.newPage();
  await page.goto(origin+"/dashboard",{waitUntil:"networkidle"});
  await expect(page).toHaveURL(/\/login/);
  await expect(page.getByRole("heading",{name:"Sign in to AniChronicles"})).toBeVisible();
  if(connected){
    const {randomUUID,randomBytes}=await import("node:crypto");
    await page.goto(origin+"/login?mode=register",{waitUntil:"networkidle"});
    await page.getByLabel("Email address").fill("phase4-prod-"+randomUUID()+"@example.com");
    await page.getByLabel("Password",{exact:true}).fill(randomBytes(24).toString("hex"));
    await page.getByRole("button",{name:"Create account",exact:true}).click();
    await expect(page).toHaveURL(/\/account$/);
    await page.getByRole("link",{name:"Open dashboard"}).click();
    await expect(page.getByRole("heading",{name:"Your library is empty"})).toBeVisible();
    await expect(page.getByText("Lantern Orbit",{exact:true})).toHaveCount(0);
    console.log("Real authenticated production build with fixture mode disabled: PASS");
  }else{
    await expect(page.getByText("Authentication setup is pending.",{exact:false})).toBeVisible();
    await page.goto(origin+"/",{waitUntil:"networkidle"});
    await expect(page.getByRole("heading",{name:"Welcome to AniChronicles"})).toBeVisible();
    await expect(page.getByText("Manual tracking is available after sign-in. Automatic catalogue discovery is unavailable.",{exact:false})).toBeVisible();
    console.log("Production landing, protected route rejection and disabled Auth: PASS");
  }
}finally{
  if(browser)await browser.close();
  server.kill();
}
