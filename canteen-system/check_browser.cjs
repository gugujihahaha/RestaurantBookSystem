const {spawn} = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const assert = require("node:assert/strict");
const {chromium} = require("playwright");

async function main() {
  if (process.env.CHECK_MYSQL_DATABASE && !process.env.CHECK_MYSQL_DATABASE.startsWith("canteen_test_")) throw new Error("Unsafe test database");
  const database = path.join(__dirname, "data", "browser-check-" + Date.now() + ".sqlite3");
  const child = spawn("python", ["-u", "-c",
    "import os,server; from pathlib import Path; server.DB=Path(os.environ['CHECK_DB']); server.init_db(); s=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler); print(s.server_port,flush=True); s.serve_forever()"],
    {cwd:__dirname, env:{...process.env,DB_BACKEND:process.env.CHECK_MYSQL_DATABASE ? "mysql" : "sqlite",...(process.env.CHECK_MYSQL_DATABASE ? {MYSQL_DATABASE:process.env.CHECK_MYSQL_DATABASE} : {}),CHECK_DB:database},windowsHide:true});
  let browser;
  try {
    const port = await new Promise((resolve,reject) => {
      child.stdout.once("data",chunk => resolve(Number(String(chunk).trim())));
      child.once("error",reject);
      child.once("exit",code => reject(new Error("Test server exited " + code)));
    });
    browser = await chromium.launch({executablePath:process.env.BROWSER_PATH || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",headless:true});
    const errors = [];
    async function login(username) {
      const context = await browser.newContext({viewport:{width:1440,height:1000}});
      const page = await context.newPage();
      page.on("pageerror",error => errors.push(error.message));
      await page.goto("http://127.0.0.1:" + port);
      await page.locator('[name=username]').fill(username);
      await page.locator('[name=password]').fill("12345");
      await page.locator('[data-form=login] button').click();
      await page.locator(".workspace-nav").waitFor();
      return page;
    }
    const student = await login("student");
    await student.locator(".home-feature img").first().waitFor();
    const heart = student.locator(".favorite-heart").first();
    const dish = await heart.getAttribute("data-dish");
    const selector = '.favorite-heart[data-dish="' + dish + '"]';
    const original = await heart.getAttribute("aria-pressed");
    await heart.click();
    await student.locator(selector + '[aria-pressed="' + (original === "true" ? "false" : "true") + '"]').waitFor();
    assert.ok(await student.locator(".home-food-grid").count());
    await student.reload();
    await student.locator(selector + '[aria-pressed="' + (original === "true" ? "false" : "true") + '"]').waitFor();
    await student.locator(selector).click();
    await student.locator(selector + '[aria-pressed="' + original + '"]').waitFor();
    await student.evaluate(() => document.querySelectorAll("img").forEach(image => {image.loading="eager";}));
    await student.waitForFunction(() => [...document.images].every(image => image.complete));
    await student.screenshot({path:path.join(__dirname,"data","home-desktop.png"),fullPage:true});
    await student.setViewportSize({width:390,height:844});
    await student.screenshot({path:path.join(__dirname,"data","home-mobile.png"),fullPage:true});
    assert.ok(await student.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await student.setViewportSize({width:1440,height:1000});
    await student.locator('[data-tab="account"]').click();
    await student.locator(".account-profile").waitFor();
    await student.locator('[data-account-orders="ready"]').click();
    await student.locator('.order-filters [data-status="ready"][aria-pressed="true"]').waitFor();
    await student.locator('[data-tab="account"]').click();
    await student.locator(".account-profile").waitFor();
    await student.setViewportSize({width:390,height:844});
    assert.ok(await student.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await student.screenshot({path:path.join(__dirname,"data","account-mobile.png"),fullPage:true});
    await student.setViewportSize({width:1440,height:1000});
    for(const tab of ["favorites","stalls","complaints","orders","menu"]) {
      if (["favorites","stalls","complaints"].includes(tab)) await student.locator('[data-tab="account"]').click();
      await student.locator('[data-tab="' + tab + '"]').click();
      await student.locator("#view > :first-child").waitFor();
      await student.waitForFunction(() => !document.querySelector("#view").innerText.includes("正在加载"));
    }
    await student.locator('[data-canteen="小时代食堂"]').click();
    await student.locator('[data-discover="茶饮"]').click();
    await student.locator(".menu-row").first().waitFor();
    for (const meal of ["早餐","午餐","晚餐"]) {
      await student.locator("#filter-meal").selectOption(meal);
      assert.ok(await student.locator(".menu-row").count());
    }
    await student.locator("#filter-meal").selectOption("午餐");
    assert.ok((await student.locator(".menu-row").count()) >= 12);
    await student.locator("[data-add]").first().click();
    await student.locator("[data-cart-open]").click();
    await student.locator("#cart-drawer[open]").waitFor();
    await student.keyboard.press("Escape");
    await student.locator("[data-cart-open]").click();
    await student.locator('[data-adjust][data-delta="1"]').first().click();
    await student.waitForFunction(() => document.querySelector(".cart-heading > span")?.textContent === "2 份");
    await student.locator('[data-adjust][data-delta="-1"]').first().click();
    await student.waitForFunction(() => document.querySelector(".cart-heading > span")?.textContent === "1 份");
    await student.setViewportSize({width:390,height:844});
    assert.ok(await student.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    await student.screenshot({path:path.join(__dirname,"data","cart-mobile.png"),fullPage:false});
    await student.setViewportSize({width:1440,height:1000});
    await student.locator(".cart-customize summary").first().click();
    await student.screenshot({path:path.join(__dirname,"data","cart-desktop.png"),fullPage:false});
    await student.locator('[data-pref=sweetness]').selectOption("五分糖");
    await student.locator('[data-pref=ice]').selectOption("少冰");
    student.once("dialog",dialog => dialog.accept());
    await student.locator('[data-form=order] button').click();
    await student.locator(".order-progress").waitFor();
    assert.ok((await student.locator("#view").innerText()).includes("五分糖"));
    const manager = await login("ywj");
    await manager.locator("#manager-window").selectOption({index:1});
    await manager.locator('[data-tab=offers]').click();
    await manager.locator("[data-form=publish]").waitFor();
    const admin = await login("admin");
    await admin.locator('[data-tab=stalls]').click();
    const create = admin.locator('[data-form=stall]:not([data-id])');
    await create.locator('[name=name]').fill("Browser new window");
    await create.locator('[name=canteen]').selectOption("小时代食堂");
    await create.locator('[name=floor]').selectOption("1");
    await create.locator("button").click();
    await admin.locator('input[value="Browser new window"]').waitFor();
    await admin.locator('[data-tab=staff]').click();
    await admin.locator('[name=managed_canteen]').first().waitFor();
    await student.setViewportSize({width:390,height:844});
    await student.locator('[data-tab=menu]').click();
    await student.locator(".menu-row").first().waitFor();
    assert.ok(await student.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    for (const width of [768,1280,1920]) {
      await student.setViewportSize({width,height:1000});
      assert.ok(await student.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1));
    }
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(__dirname,"data",process.env.BROWSER_PATH ? "browser-chrome.json" : "browser-edge.json"), JSON.stringify({version:browser.version(),browser:process.env.BROWSER_PATH || "Edge",backend:process.env.CHECK_MYSQL_DATABASE ? "mysql" : "sqlite",viewports:[390,768,1280,1440,1920],pageErrors:errors,passed:true,checkedAt:new Date().toISOString()},null,2));
    console.log("PASS: browser navigation, milk-tea checkout, manager switch, admin forms, mobile overflow and zero page errors");
  } finally {
    if (browser) await browser.close();
    const exited = new Promise(resolve => child.once("close",resolve));
    if (child.exitCode === null) { child.kill(); await exited; }
    for (const suffix of ["","-wal","-shm"]) {
      try { fs.unlinkSync(database + suffix); } catch(error) { if (error.code !== "ENOENT") throw error; }
    }
  }
}
main().catch(error => {console.error(error);process.exitCode=1;});

