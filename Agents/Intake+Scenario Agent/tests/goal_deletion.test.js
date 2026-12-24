// Browser test: a deleted goal is gone everywhere — My goals, the profile overview, /dashboard, the explained month —
// and stays gone after a refresh and after logging out and back in. A failed save says so and changes nothing.
// Synthetic FinBank statement and demo accounts only. Run from this folder's parent:  python3 serve.py &
//   then  node tests/goal_deletion.test.js
const {chromium} = require("playwright");
const assert = require("assert");
const path = require("path");
const BASE = process.env.FS_URL || "http://localhost:8000";
const PDF = path.join(__dirname, "..", "01 Intake Agent", "tests", "data", "finbank", "S01_young_salaried.pdf");
const TRAVEL = {name: "Travel / international vacation", target_amount: 100000, target_date: "2027-03"};
const CAR = {name: "Car", target_amount: 400000, target_date: "2028-06"};

// seeded once per browser context: later navigations (and logging out) must not re-create the account
const seed = (email, goals) => `if (!localStorage.getItem("fs_seeded")) { localStorage.setItem("fs_seeded", "1");
  localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"}));
  localStorage.setItem("fs_demo_data:${email}", JSON.stringify(${JSON.stringify({setup_done: true, name: "Test", take_home: 68500, goals})}));
  localStorage.setItem("fs_motion", "off"); }`;

const stats = pg => pg.$$eval("#stats .stat", s => Object.fromEntries(s.map(x => [x.querySelector("small").textContent, [x.querySelector("strong").textContent, x.querySelector("span").textContent]])));
const stored = (pg, email) => pg.evaluate(e => JSON.parse(localStorage.getItem("fs_demo_data:" + e)).goals.map(g => g.name), email);

async function start(b, viewport, email, goals) {
  const ctx = await b.newContext({viewport, deviceScaleFactor: 1});
  const pg = await ctx.newPage(); pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
  await pg.addInitScript(seed(email, goals));
  // upload and confirm a statement first, so stale copies of the goals exist in the saved snapshot and in this tab
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", PDF);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
  await pg.click("#confirm"); await pg.waitForURL("**/future#whatif");
  return {ctx, pg};
}
async function removeGoal(pg, name) {
  await pg.goto(BASE + "/profile#goals"); await pg.waitForFunction(() => document.querySelectorAll("#goals .goal").length > 0);
  const row = pg.locator("#goals .goal").filter({has: pg.locator(`.gn[value="${name}"]`)});
  assert.equal(await row.count(), 1, "goal row for " + name);
  await row.locator(".x").click(); await pg.click("#saveGoals");
}
async function noTravelOnDashboard(pg) {
  await pg.goto(BASE + "/dashboard"); await pg.waitForSelector("#dash .card");
  const card = await pg.locator("#dash section.card", {has: pg.locator("h2", {hasText: "Financial goals"})}).innerText();
  assert.doesNotMatch(card, /Travel|1,00,000|March 2027/, "deleted goal in the goals card: " + card);
  // the goal's name nowhere on the page (a transaction may still be in the Travel category: that is spending, not the goal)
  assert.doesNotMatch(await pg.innerText("main"), /international vacation/);
  return card;
}
const noOverflow = async pg => assert.equal(await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0);

const cases = {
  async "the last goal deleted: 0 goals, empty state, gone from /dashboard, refresh and log out/in, not in the month"(b, vp) {
    const email = `del-one-${vp.width}@test.local`, {ctx, pg} = await start(b, vp, email, [TRAVEL]);
    await removeGoal(pg, TRAVEL.name);
    await pg.waitForFunction(() => document.querySelector("#savedG").textContent.includes("Saved"));
    assert.equal(await pg.isVisible("#errG"), false);
    let s = await stats(pg);
    assert.deepEqual(s["Goals"], ["0", "Add one in My goals"]); assert.deepEqual(s["Next goal"], ["No goals added", "Add one in My goals"]);
    assert.deepEqual(await stored(pg, email), []);   // persisted to the account, not just removed from the form
    assert.match(await noTravelOnDashboard(pg), /No goals yet/);
    if (vp.width < 500) await noOverflow(pg);
    // refresh
    await noTravelOnDashboard(pg);   // opened again (a fresh load of /dashboard)
    // log out, log back in
    await pg.goto(BASE + "/profile"); await pg.waitForSelector("#stats .stat"); await pg.click("#signout"); await pg.waitForURL("**/login**");
    await pg.evaluate(e => localStorage.setItem("fs_demo_session", JSON.stringify({email: e})), email);
    await pg.goto(BASE + "/profile"); await pg.waitForSelector("#stats .stat");
    s = await stats(pg); assert.equal(s["Goals"][0], "0"); assert.equal(s["Next goal"][0], "No goals added");
    assert.equal(await pg.locator("#goals .goal .gn").count(), 0);
    await noTravelOnDashboard(pg);
    // the month: nothing set aside for a deleted goal; income, fixed costs and SIP as confirmed
    await pg.goto(BASE + "/future"); await pg.click("#x-go");
    await pg.waitForFunction(() => document.querySelector("#x-answer").textContent.trim() !== "", null, {timeout: 30000});
    const month = await pg.innerText("#x-res");
    assert.match(month, /Money in ₹68,500\. Fixed costs ₹17,500 \(rent ₹17,500\), SIP ₹5,000\./);
    assert.match(month, /Safe to spend ₹46,000/);   // 68,500 − 17,500 − 5,000, no goal saving
    assert.doesNotMatch(month, /Travel|international vacation/);
    if (vp.width < 500) await noOverflow(pg);
    assert.deepEqual(pg.errors, []); await ctx.close();
  },
  async "one of two goals deleted: the other stays everywhere"(b, vp) {
    const email = `del-two-${vp.width}@test.local`, {ctx, pg} = await start(b, vp, email, [TRAVEL, CAR]);
    await removeGoal(pg, TRAVEL.name);
    await pg.waitForFunction(() => document.querySelector("#savedG").textContent.includes("Saved"));
    const s = await stats(pg);
    assert.equal(s["Goals"][0], "1"); assert.deepEqual(s["Next goal"], ["Car", "₹4,00,000 by June 2028"]);
    assert.deepEqual(await stored(pg, email), ["Car"]);
    assert.match(await noTravelOnDashboard(pg), /Car/);
    await pg.goto(BASE + "/future"); await pg.click("#x-go");
    await pg.waitForFunction(() => document.querySelector("#x-answer").textContent.trim() !== "", null, {timeout: 30000});
    assert.doesNotMatch(await pg.innerText("#x-res"), /Travel/); assert.match(await pg.innerText("#x-goals"), /Car/);
    assert.deepEqual(pg.errors, []); await ctx.close();
  },
  async "a failed save says so, shows no success, and the goal is still there after a refresh"(b, vp) {
    const email = `del-fail-${vp.width}@test.local`, {ctx, pg} = await start(b, vp, email, [TRAVEL]);
    await pg.goto(BASE + "/profile#goals"); await pg.waitForFunction(() => document.querySelectorAll("#goals .goal").length > 0);
    await pg.evaluate(() => { const set = Storage.prototype.setItem;   // the store refuses the write
      Storage.prototype.setItem = function (k, v) { if (k.startsWith("fs_demo_data:")) throw new Error("Storage is full."); return set.call(this, k, v); }; });
    await pg.locator("#goals .goal .x").click(); await pg.click("#saveGoals");
    await pg.waitForSelector("#errG:not([hidden])");
    assert.equal(await pg.textContent("#errG"), "Couldn't save your goals, so nothing was changed. Storage is full.");
    assert.equal(await pg.textContent("#savedG"), "");
    assert.equal((await stats(pg))["Goals"][0], "1");   // the overview still shows what is stored
    await pg.reload(); await pg.waitForFunction(() => document.querySelectorAll("#goals .goal").length > 0);
    assert.deepEqual(await stored(pg, email), [TRAVEL.name]);
    assert.equal((await stats(pg))["Next goal"][0], TRAVEL.name);
    await ctx.close();
  },
};

(async () => {
  const b = await chromium.launch(); let failed = 0, n = 0;
  for (const [size, vp] of [["desktop", {width: 1440, height: 900}], ["phone 390px", {width: 390, height: 844}]])
    for (const [name, fn] of Object.entries(cases)) {
      n++;
      try { await fn(b, vp); console.log("ok  ", size, "·", name); }
      catch (e) { failed++; console.log("FAIL", size, "·", name, "\n     ", e.message.split("\n").slice(0, 6).join("\n      ")); }
    }
  await b.close(); console.log(failed ? `${failed} failed` : `all ${n} passed`); process.exit(failed ? 1 : 0);
})();
