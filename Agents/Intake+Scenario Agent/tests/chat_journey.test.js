// Browser test of the chat assistant and its "Numbers I'm using" panel: upload a synthetic statement, chat, watch the panel.
// Run from this folder's parent:  python3 serve.py &   then   node tests/chat_journey.test.js
// Needs Playwright with Chromium (preinstalled in the dev container). Demo accounts and synthetic statements only.
const {chromium, devices} = require("playwright");
const assert = require("assert");
const path = require("path");
const BASE = process.env.FS_URL || "http://localhost:8000";
const PDF = path.join(__dirname, "..", "01 Intake Agent", "tests", "data", "sample_statements", "07_subscription_heavy.pdf");

const login = (email, goals = []) => `localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"}));
  localStorage.setItem("fs_demo_data:${email}", localStorage.getItem("fs_demo_data:${email}") || JSON.stringify({setup_done: true, name: "Test", goals: ${JSON.stringify(goals)}}));
  localStorage.setItem("fs_motion", "off");`;

async function uploaded(ctx, email, goals) {   // upload on Get your analysis, confirm, then open the chat
  const pg = await ctx.newPage();
  pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
  await pg.addInitScript(login(email, goals));
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", PDF);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
  await pg.click("#confirm"); await pg.waitForURL("**/future#whatif", {timeout: 30000});   // confirming opens the chat, not the dashboard
  await settled(pg);
  return pg;
}
const settled = async pg => { await pg.waitForSelector(".msg.bot"); await pg.waitForFunction(() => !document.querySelector(".typing"), null, {timeout: 30000}); await pg.waitForTimeout(150); };
const last = async pg => (await pg.locator(".msg.bot").last().innerText());
async function say(pg, q) { await pg.fill("#q", q); await pg.click("#send"); await pg.waitForTimeout(50); await settled(pg); return last(pg); }
const field = (pg, f) => pg.inputValue(`#f [name="${f}"]`);
const status = (pg, f) => pg.$eval(`#f [name="${f}"]`, el => el.parentElement.querySelector(".fst").textContent);
const goals = pg => pg.$$eval("#goals .goal", rs => rs.map(r => r.querySelector(".gn").value)).then(g => g.filter(Boolean));
const stored = (pg, email) => pg.evaluate(e => JSON.parse(localStorage.getItem("fs_demo_data:" + e)), email);

const tests = {
  async "welcome reviews the statement and the panel shows where each number came from"(ctx) {
    const pg = await uploaded(ctx, "c1@test.local", [{name: "Emergency fund", target_amount: 240000, target_date: "2027-12"}]);
    const w = await last(pg);
    assert.match(w, /I've reviewed your financial information/);
    assert.match(w, /Your statement covers 1 Oct 2026 to 30 Nov 2026/);
    // the snapshot was confirmed on upload: its figures are confirmed, never asked about again (audit 2026-12, issue 6)
    assert.doesNotMatch(w, /your monthly take-home salary\?/);
    assert.equal(await field(pg, "income.salary_monthly"), "78000");
    assert.equal(await status(pg, "income.salary_monthly"), "From statement · confirmed (1 Oct 2026 – 30 Nov 2026)");
    assert.equal(await pg.textContent("#toConfirm"), "All confirmed");
    assert.equal(await status(pg, "fixed.rent_monthly"), "Not found yet");
    assert.deepEqual(await goals(pg), ["Emergency fund"]);   // the saved goal is there without asking
  },
  async "statement questions are answered from the transactions"(ctx) {
    const pg = await uploaded(ctx, "c2@test.local");
    const food = await say(pg, "How much did I spend on food last month?");
    assert.match(food, /You spent ₹11,059 on .* in November 2026 \(12 payments\)/);
    assert.match(await say(pg, "and shopping?"), /November 2026/);
    assert.match(await say(pg, "How much did I spend in March?"), /I don't have any transactions for March 2026/);
  },
  async "confirmed answers update the panel at once, can be undone, and survive a reload"(ctx) {
    const pg = await uploaded(ctx, "c3@test.local");
    await say(pg, "Yes, ₹3,000 every month");   // answers "Are you currently investing through a SIP?"
    assert.equal(await field(pg, "sip.monthly"), "3000");
    assert.equal(await pg.inputValue('#f [name="sip.status"]'), "active");
    await say(pg, "I pay 15k rent");
    assert.equal(await field(pg, "fixed.rent_monthly"), "15000");
    await pg.locator(".msg.bot").last().locator(".undo").click();
    assert.equal(await field(pg, "fixed.rent_monthly"), "0");
    await pg.waitForTimeout(600);
    const d = await stored(pg, "c3@test.local");
    assert.equal(d.field_meta["sip.monthly"].status, "confirmed");
    assert.equal(d.snapshot.sip.monthly, 3000);
    await pg.reload(); await settled(pg);
    assert.equal(await field(pg, "sip.monthly"), "3000");
    assert.match(await status(pg, "sip.monthly"), /^You told me, \d+ \w+ \d{4}$/);   // typed by the user, with the date
  },
  async "a hand edit is kept, marked edited, and a hypothetical never changes the panel"(ctx) {
    const pg = await uploaded(ctx, "c4@test.local");
    await pg.fill('#f [name="spending.monthly_total"]', "35000"); await pg.press('#f [name="spending.monthly_total"]', "Tab");
    assert.match(await status(pg, "spending.monthly_total"), /^Edited by you, \d+ \w+ \d{4}$/);
    const r = await say(pg, "What if my salary increases by ₹10,000?");
    assert.match(r, /₹10,000/);
    assert.equal(await field(pg, "income.salary_monthly"), "78000");
    await pg.waitForTimeout(600);
    await pg.reload(); await settled(pg);
    assert.equal(await field(pg, "spending.monthly_total"), "35000");   // the statement does not overwrite it
  },
  async "the car conversation is remembered and the goal is added after yes"(ctx) {
    const pg = await uploaded(ctx, "c5@test.local");
    assert.match(await say(pg, "I want to buy a car in two years."), /budget/);
    await say(pg, "Around ₹8 lakh.");
    const plan = await say(pg, "I have ₹2 lakh.");
    assert.match(plan, /Required each month: ₹24,000/);
    assert.match(plan, /Shall I add Buy a car/);
    const before = await goals(pg);   // the upload's own emergency-fund goal
    assert.ok(!before.includes("Buy a car"));   // not added until the user says yes
    await say(pg, "yes");
    assert.deepEqual(await goals(pg), [...before, "Buy a car"]);
    await pg.waitForTimeout(600);
    assert.deepEqual((await stored(pg, "c5@test.local")).goals.map(g => g.name), [...before, "Buy a car"]);
  },
  async "users don't see each other's chat or numbers"(ctx, browser) {
    const other = await browser.newContext();   // another person's browser
    const pg = await other.newPage(); pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
    await pg.addInitScript(login("c6@test.local"));
    await pg.goto(BASE + "/scenario"); await settled(pg);
    assert.equal(await field(pg, "sip.monthly"), "");
    assert.match(await last(pg), /upload a bank statement/i);
    assert.deepEqual(await goals(pg), []);
    assert.equal(pg.errors.length, 0, pg.errors.join());
    await other.close();
  },
  async "mobile: the panel folds under the chat and opens"(ctx, browser) {
    const m = await browser.newContext({...devices["iPhone 13"], reducedMotion: "reduce"});
    const pg = await uploaded(m, "c7@test.local");
    assert.equal(await pg.$eval("#numbers", d => d.open), false);
    await pg.click("#numbers summary");
    assert.equal(await pg.$eval("#numbers", d => d.open), true);
    assert.ok(await pg.isVisible('#f [name="income.salary_monthly"]'));
    assert.equal(pg.errors.length, 0, pg.errors.join());
    await m.close();
  },
};

(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({viewport: {width: 1280, height: 900}, reducedMotion: "reduce"});
  let failed = 0;
  for (const [name, t] of Object.entries(tests)) {
    try { await t(ctx, browser); console.log("ok  ", name); }
    catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n").slice(0, 6).join("\n      ")); }
  }
  for (const p of ctx.pages()) if (p.errors.length) { failed++; console.log("FAIL page errors", p.url(), p.errors); }
  await browser.close();
  console.log(failed ? `${failed} failed` : `all ${Object.keys(tests).length} passed`);
  process.exit(failed ? 1 : 0);
})();
