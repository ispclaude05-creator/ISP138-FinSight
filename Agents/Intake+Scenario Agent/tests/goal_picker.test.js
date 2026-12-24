// Browser test of the "What are you saving for?" picker on the real pages (demo accounts, synthetic data only).
// Run from this folder's parent:  python3 serve.py &   then   node tests/goal_picker.test.js
// Needs Playwright with Chromium (preinstalled in the dev container). Exits non-zero on the first failure.
const {chromium, devices} = require("playwright");
const assert = require("assert");
const BASE = process.env.FS_URL || "http://localhost:8000";

const login = email => `localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"}));
  localStorage.setItem("fs_demo_data:${email}", localStorage.getItem("fs_demo_data:${email}") || JSON.stringify({setup_done: true, name: "Test", goals: []}));
  localStorage.setItem("fs_motion", "off");`;

async function page(ctx, email, path = "/profile#goals") {
  const pg = await ctx.newPage();
  pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
  await pg.addInitScript(login(email));   // signed in before any page script runs
  await pg.goto(BASE + path); await pg.waitForSelector(".gp-in", {state: "attached"}); await pg.waitForTimeout(300);
  return pg;
}
const opts = pg => pg.$$eval(".gp-opt", os => os.map(o => o.textContent));
const cats = pg => pg.$$eval(".gp-cat", cs => cs.map(c => c.textContent));
const rows = pg => pg.$$eval("#goals .goal", rs => rs.map(r => [r.querySelector(".gn").value, r.querySelector(".ga").value, r.querySelector(".gd").value]));
const search = async (pg, q) => { await pg.click(".gp-in"); await pg.fill(".gp-in", q); };
const stored = (pg, email) => pg.evaluate(e => JSON.parse(localStorage.getItem("fs_demo_data:" + e)), email);

const tests = {
  async "all categories and 40 goals are listed, then the add option"(ctx) {
    const pg = await page(ctx, "a@test.local");
    assert.equal(await pg.getAttribute(".gp-in", "placeholder"), "Select a goal");
    assert.equal(await pg.textContent(".gp-label"), "What are you saving for?");
    await pg.click(".gp-in");
    assert.deepEqual(await cats(pg), ["Home & Property", "Education & Career", "Family & Relationships", "Lifestyle & Major Purchases",
      "Financial Security", "Investments & Wealth Building", "Personal & Other Goals"]);
    assert.equal((await opts(pg)).length, 40);
    assert.equal(await pg.textContent(".gp-addopt"), "+ Add a goal not listed");
    assert.equal(await pg.getAttribute(".gp-in", "aria-expanded"), "true");
  },
  async "search: partial words, across categories, grouping kept, no-results state"(ctx) {
    const pg = await page(ctx, "a@test.local");
    await search(pg, "house");
    assert.deepEqual(await opts(pg), ["Down payment for a house", "Buy a house outright"]);
    assert.deepEqual(await cats(pg), ["Home & Property"]);
    await search(pg, "educ");
    assert.deepEqual(await opts(pg), ["Higher education", "Child's education", "Repay education loan"]);
    assert.deepEqual(await cats(pg), ["Education & Career", "Family & Relationships", "Financial Security"]);
    await search(pg, "car");
    assert.deepEqual(await opts(pg), ["Career break fund", "Parents' healthcare", "Buy a car", "Pay off credit-card debt"]);
    await search(pg, "pay loan");
    assert.deepEqual(await opts(pg), ["Home loan repayment", "Repay personal loan", "Repay education loan"]);
    await search(pg, "zzz");
    assert.deepEqual(await opts(pg), []);
    assert.ok(await pg.isVisible(".gp-none") && await pg.isVisible(".gp-addopt"));
    await pg.click(".gp-addopt");
    assert.equal(await pg.inputValue(".gp-cin"), "zzz");   // the search text carries over
  },
  async "picking a goal fills only the name; amount and date stay empty"(ctx) {
    const pg = await page(ctx, "a@test.local");
    await search(pg, "car"); await pg.click(".gp-opt:text-is('Buy a car')");
    assert.deepEqual(await rows(pg), [["Buy a car", "", ""]]);
    assert.equal(await pg.inputValue(".gp-in"), "Buy a car");
    assert.ok(await pg.evaluate(() => document.activeElement.classList.contains("ga")));   // ready for the amount
    assert.ok(await pg.isHidden(".gp-panel"));
  },
  async "keyboard: arrows, Enter, Escape"(ctx) {
    const pg = await page(ctx, "a@test.local");
    await pg.focus(".gp-in"); await pg.keyboard.type("wedd");
    await pg.keyboard.press("ArrowDown"); await pg.keyboard.press("ArrowUp");   // wraps to the add option and back
    assert.equal(await pg.textContent(".gp-opt.on"), "Wedding expenses");
    const ad = await pg.getAttribute(".gp-in", "aria-activedescendant");
    assert.equal(await pg.getAttribute("#" + ad, "role"), "option");
    await pg.keyboard.press("Enter");
    assert.deepEqual((await rows(pg)).map(r => r[0]), ["Wedding expenses"]);
    await pg.focus(".gp-in"); await pg.keyboard.press("Escape");
    assert.ok(await pg.isHidden(".gp-panel"));
    assert.equal(await pg.inputValue(".gp-in"), "Wedding expenses");   // closing keeps the selection
  },
  async "custom goal: empty, spaces, duplicates, special characters, cancel"(ctx) {
    const pg = await page(ctx, "b@test.local");
    await search(pg, "Emergency fund"); await pg.click(".gp-opt:text-is('Emergency fund')");
    await pg.click(".gp-in"); await pg.click(".gp-addopt");
    assert.ok(await pg.isHidden(".gp-panel") && await pg.isVisible(".gp-custom"));
    assert.equal(await pg.getAttribute(".gp-cin", "placeholder"), "e.g. Save for a photography studio");
    await pg.fill(".gp-cin", "   "); await pg.click(".gp-custom .go");
    assert.equal(await pg.textContent(".gp-err"), "Enter a name for your goal.");
    await pg.click(".gp-cancel");   // cancel keeps the existing selection
    assert.ok(await pg.isHidden(".gp-custom"));
    assert.equal(await pg.inputValue(".gp-in"), "Emergency fund");
    await pg.click(".gp-in"); await pg.click(".gp-addopt");
    await pg.fill(".gp-cin", "   Studio   <b>&  gear  "); await pg.click(".gp-custom .go");
    assert.equal(await pg.inputValue(".gp-in"), "Studio <b>& gear");
    assert.deepEqual((await rows(pg)).map(r => r[0]), ["Emergency fund", "Studio <b>& gear"]);
    await pg.waitForTimeout(200);
    assert.deepEqual((await stored(pg, "b@test.local")).custom_goals.map(g => [g.name, g.category]), [["Studio <b>& gear", "Custom"]]);
    await pg.click(".gp-in");
    assert.deepEqual(await cats(pg).then(c => c.at(-1)), "Your own goals");
    assert.equal(await pg.$$eval(".gp-opt b", b => b.length), 0);   // shown as text, never as HTML
    await pg.keyboard.press("Escape");
    await pg.click(".gp-in"); await pg.click(".gp-addopt"); await pg.fill(".gp-cin", "buy A  CAR"); await pg.click(".gp-custom .go");
    assert.equal(await pg.inputValue(".gp-in"), "Buy a car");   // duplicate of a listed goal: that one is selected
    await pg.click(".gp-in"); await pg.click(".gp-addopt"); await pg.fill(".gp-cin", "studio <B>& GEAR"); await pg.click(".gp-custom .go");
    assert.equal((await stored(pg, "b@test.local")).custom_goals.length, 1);   // no second copy
    await pg.click(".gp-in"); await pg.click(".gp-addopt"); await pg.fill(".gp-cin", "Camera lens"); await pg.press(".gp-cin", "Enter");
    assert.equal(await pg.inputValue(".gp-in"), "Camera lens");   // Enter adds it too
    await pg.click(".gp-in"); await pg.click(".gp-addopt");
    assert.equal(await pg.getAttribute(".gp-cin", "maxlength"), "60");
    await pg.fill(".gp-cin", "x".repeat(80));
    assert.equal((await pg.inputValue(".gp-cin")).length, 60);
  },
  async "custom goals survive a reload and stay with their own user"(ctx) {
    const b = await page(ctx, "b@test.local");
    await b.click(".gp-in");
    assert.ok((await opts(b)).includes("Studio <b>& gear"));
    const c = await page(ctx, "c@test.local");
    await c.click(".gp-in");
    assert.ok(!(await opts(c)).includes("Studio <b>& gear"));   // another user never sees it
    await c.click(".gp-addopt"); await c.fill(".gp-cin", "Studio <b>& gear"); await c.click(".gp-custom .go");
    await c.waitForTimeout(200);
    assert.equal((await stored(c, "c@test.local")).custom_goals.length, 1);   // same name, own copy
    assert.deepEqual((await stored(c, "b@test.local")).custom_goals.map(g => g.name), ["Studio <b>& gear", "Camera lens"]);   // b unchanged
  },
  async "saved goals keep category and kind and go to the engine like any goal"(ctx) {
    const pg = await page(ctx, "d@test.local");
    await search(pg, "down"); await pg.click(".gp-opt:text-is('Down payment for a house')");
    await pg.fill("#goals .goal:nth-child(1) .ga", "350000"); await pg.fill("#goals .goal:nth-child(1) .gd", "2028-11");
    await pg.click(".gp-in"); await pg.click(".gp-addopt"); await pg.fill(".gp-cin", "Photography studio"); await pg.click(".gp-custom .go");
    await pg.fill("#goals .goal:nth-child(2) .ga", "350000"); await pg.fill("#goals .goal:nth-child(2) .gd", "2028-11");
    await pg.click("#saveGoals"); await pg.waitForTimeout(300);
    const goals = (await stored(pg, "d@test.local")).goals;
    assert.deepEqual(goals.map(g => [g.name, g.category, g.kind]), [["Down payment for a house", "Home & Property", "predefined"],
      ["Photography studio", "Custom", "custom"]]);
    // the what-if page reads the same goals; both are planned by the same engine call
    const prof = {period: {end: "2026-11"}, flags: [], balances: {closing: 0}, income: {salary_monthly: 60000, other_income_monthly: 0},
      fixed: {rent_monthly: 15000, emi_monthly_total: 0, family_monthly_total: 5000, credit_card_bill_monthly: 0}, spending: {monthly_total: 20000},
      sip: {status: "none", monthly: 0}, investments: {mf_total_value: 0}, goals, language: "en"};
    const ask = goal => pg.evaluate(async b => (await (await fetch("/api/ask", {method: "POST", headers: {"content-type": "application/json"}, body: JSON.stringify(b)})).json()).engine.extra.goal_plan,
      {action: "run", profile: prof, question: "q", question_type: "goal_plan", params: {goal, saved: 0}});
    const [a, c] = [await ask("Down payment for a house"), await ask("Photography studio")];
    assert.equal(a.required_monthly, 14584); assert.equal(c.required_monthly, a.required_monthly);   // 3,50,000 / 24 = 14,583.33, rounded up so the goal is met
  },
  async "works on the setup and what-if pages too"(ctx) {
    const s = await page(ctx, "e@test.local", "/setup");
    assert.equal(await s.$$eval(".gpick", g => g.length), 1);
    const w = await page(ctx, "e@test.local", "/future");
    await search(w, "trav"); await w.click(".gp-opt:text-is('Travel / international vacation')");
    assert.ok((await rows(w)).map(r => r[0]).includes("Travel / international vacation"));
  },
  async "mobile: the list fits the screen and options can be tapped"(_, browser) {
    const ctx = await browser.newContext({...devices["iPhone 13"]});
    const pg = await page(ctx, "f@test.local");
    await pg.tap(".gp-in");
    const box = await pg.locator(".gp-panel").boundingBox(), vw = pg.viewportSize().width;
    assert.ok(box.x >= 0 && box.x + box.width <= vw, "panel inside the screen");
    await pg.locator(".gp-opt").nth(2).tap();
    assert.deepEqual((await rows(pg)).map(r => r[0]), ["Buy a plot of land"]);
    await ctx.close();
  },
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: "reduce"});
  let failed = 0;
  for (const [name, t] of Object.entries(tests)) {
    try { await t(ctx, browser); console.log("ok  ", name); }
    catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n")[0]); }
  }
  for (const p of ctx.pages()) if (p.errors.length) { failed++; console.log("FAIL page errors", p.url(), p.errors); }
  await browser.close();
  console.log(failed ? `${failed} failed` : `all ${Object.keys(tests).length} passed`);
  process.exit(failed ? 1 : 0);
})();
