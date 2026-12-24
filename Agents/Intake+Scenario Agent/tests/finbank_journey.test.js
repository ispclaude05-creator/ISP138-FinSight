// Browser test: the whole FinSight journey with the synthetic FinBank statement (TEST-XXXX-0101, Aarav Samplekar).
// Marketing site -> pricing -> app -> upload -> questions -> rent -> snapshot -> confirm -> chat -> explained month
// -> a what-if -> /safety, on a phone (390px) and on a desktop. Synthetic data and demo accounts only; no API key,
// so the fixed wording is shown and the page says so.
// Run from this folder's parent:  python3 serve.py &   (cd "../../mkt website" && python3 -m http.server 8123 &)
//   then  node tests/finbank_journey.test.js
const {chromium} = require("playwright");
const assert = require("assert");
const path = require("path");
const BASE = process.env.FS_URL || "http://localhost:8000";
const MKT = process.env.MKT_URL || "http://localhost:8123";
const APP = "https://finsight-intake-scenario.vercel.app/";
const PDF = path.join(__dirname, "..", "01 Intake Agent", "tests", "data", "finbank", "S01_young_salaried.pdf");

const account = email => `localStorage.getItem("fs_demo_data:${email}") || (localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"})),
  localStorage.setItem("fs_demo_data:${email}", JSON.stringify(${JSON.stringify({setup_done: true, name: "Aarav", take_home: 68500,
    goals: [{name: "Emergency fund", target_amount: 341000, target_date: "2027-11"}]})})));
  localStorage.setItem("fs_motion", "off");`;
const settled = async pg => { await pg.waitForSelector(".msg.bot"); await pg.waitForFunction(() => !document.querySelector(".typing"), null, {timeout: 30000}); await pg.waitForTimeout(300); };
const lastBot = pg => pg.$$eval(".msg.bot", ms => ms[ms.length - 1].innerText);
async function say(pg, q) { const n = await pg.$$eval(".msg.bot", ms => ms.length); await pg.fill("#q", q); await pg.click("#send");
  await pg.waitForFunction(n => document.querySelectorAll(".msg.bot").length > n, n); await settled(pg); return lastBot(pg); }
const noOverflow = async pg => assert.equal(await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, "page scrolls sideways");

async function journey(b, viewport, email) {
  const ctx = await b.newContext({viewport, deviceScaleFactor: 1, hasTouch: viewport.width < 500});
  const pg = await ctx.newPage(); const errors = []; pg.on("pageerror", e => errors.push(e.message));
  const phone = viewport.width < 500;

  // 1. signed out, on the marketing site: Pricing is in the menu, prices are proposed, paid plans aren't on sale
  await pg.goto(MKT + "/index.html"); await noOverflow(pg);
  if (phone) await pg.click(".burger");
  await pg.click("#menu a[href='pricing.html']"); await pg.waitForURL(/pricing\.html/); await noOverflow(pg);
  const price = (await pg.textContent("main")).replace(/\s+/g, " ");
  for (const t of ["Simple pricing. Clearer finances.", "₹0", "₹149", "₹999", "About ₹83 a month", "save ₹789 a year", "Proposed launch prices."]) assert.ok(price.includes(t), t);
  assert.equal(await pg.locator(".btn.soon").count(), 2);
  const app = await pg.getAttribute(".plan-card .btn.ghost", "href"); assert.equal(app, APP);   // "Start free" opens the live app

  // 2. the app (locally: BASE stands in for the live URL), a demo account, the FinBank statement
  await pg.addInitScript(account(email));
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", PDF);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
  const page = await pg.innerText("main");
  assert.ok(/30 Nov 2026/.test(page) && !/2026-11-30/.test(page), "dates for people");
  const rows = await pg.$$eval("#txns tbody tr", r => r.length); assert.ok(rows >= 178, "rows " + rows);
  assert.ok(await pg.$$eval("#txns .desc", ds => ds.some(d => d.textContent === "Suresh T · House Rent")));

  // 3. questions: the most important three first, rent at the top and suggested, the rest one tap away
  const qs = () => pg.$$eval("#questions .q p", ps => ps.map(p => p.textContent));
  let shown = await qs(); assert.equal(shown.length, 3);
  assert.equal(shown[0], "₹17,500 to Suresh T every month (3 Sep, 3 Oct, 3 Nov), ₹52,500 in all. Is this your rent?");
  assert.ok(shown.every(q => !/TESTN|\d{6,}|NEFT|UPI\//.test(q)), shown.join(" | "));   // no bank references
  const more = await pg.textContent("#qMore"); const total = +more.match(/Show all (\d+) questions/)[1]; assert.ok(total > 3);
  await pg.click("#qMore"); shown = await qs(); assert.equal(shown.length, total); await pg.click("#qMore");
  const rent = pg.locator('#questions .opts[data-q="0"] button[data-v="rent"]');
  assert.match(await rent.innerText(), /^This is my rent \(used if you skip\)$/);
  await rent.click(); assert.equal(await rent.getAttribute("aria-pressed"), "true");   // stated, not silently assumed

  // 4. the snapshot, from the ledger; the closing balance is offered as emergency savings, never assumed
  const snap = await pg.innerText("#snap");
  for (const t of ["₹68,500", "₹17,500", "₹39,301", "₹11,712"]) assert.ok(snap.includes(t), t + " in " + snap);
  assert.match(await pg.innerText("main"), /\d+ transactions in Other — check them/);
  assert.equal(await pg.textContent("#efAsk"), "Your statement ends with ₹62,415. Is any of this your emergency savings?");
  assert.equal(await pg.inputValue("#efSaved"), "");
  assert.match(await pg.textContent("#efState"), /^Not confirmed/);
  if (phone) {   // category under the description, no sideways scrolling, no swipe hint
    await noOverflow(pg);
    const m = await pg.evaluate(() => { const w = document.querySelector("#txwrap"), r = document.querySelector("#txns tbody tr");
      return {fits: w.scrollWidth <= w.clientWidth + 1, cue: getComputedStyle(document.querySelector("#swipe")).display,
        under: r.querySelector(".mcat").getBoundingClientRect().top >= r.querySelector(".desc").getBoundingClientRect().bottom}; });
    assert.deepEqual(m, {fits: true, cue: "none", under: true});
  }

  // 5. confirm -> chat and Numbers I'm using
  await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
  if (await pg.locator(".chip.use").count()) await pg.locator(".chip.use").first().click();
  assert.equal(await pg.inputValue('#f [name="fixed.rent_monthly"]'), "17500");
  assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "68500");
  assert.equal(await pg.inputValue('#f [name="emergency_fund.amount"]'), "", "emergency savings filled without confirmation");

  // 6. Explain my month: one chain from money in to safe to spend, and the goal status agrees with it
  await pg.click("#x-go"); await pg.waitForFunction(() => document.querySelector("#x-answer").textContent.trim() !== "", null, {timeout: 30000});
  const facts = await pg.innerText("#x-facts"), answer = await pg.innerText("#x-answer");
  assert.match(facts, /Money in ₹68,500\. Fixed costs ₹17,500 \(rent ₹17,500\), SIP ₹5,000\./);
  assert.match(facts, /Safe to spend ₹18,483: money in ₹68,500 − fixed costs ₹17,500 − SIP ₹5,000 − goal saving ₹27,517/);
  assert.match(answer, /Goal behind schedule: emergency fund/);
  assert.match(answer, /Emergency fund: not confirmed yet\. Target ₹3,41,000 by November 2027\./);
  assert.match(answer, /Next: enter your emergency savings in Numbers I'm using, or ask what a change would do\./);
  assert.match(await pg.innerText("#x-trace"), /No AI draft/);   // honest: no key here
  assert.match(await pg.textContent(".ai-note"), /not switched on/);

  // 7. a what-if, and a product question in chat
  const loan = await say(pg, "What if I take a home loan of ₹20 lakh?");
  assert.match(loan, /Left over each month with this loan[^:]*: −?₹[\d,]+, which is ₹[\d,]+ less than now\./);
  assert.match(loan, /Your rent of ₹17,500 is assumed to continue/);
  const advice = "Which small cap fund should I choose?";
  assert.match(await say(pg, advice), /SEBI/);
  if (phone) await noOverflow(pg);

  // 8. /safety gives the same verdict for the same question
  await pg.goto(BASE + "/safety"); await pg.fill("#q", advice); await pg.click("#check");
  await pg.waitForFunction(() => document.querySelector("#result").textContent.trim() !== "");
  assert.match(await pg.innerText("#result"), /SEBI/);
  if (phone) await noOverflow(pg);
  assert.deepEqual(errors, []);
  await ctx.close();
}

(async () => {
  const b = await chromium.launch(); let failed = 0;
  for (const [name, vp] of [["phone 390px", {width: 390, height: 844}], ["desktop", {width: 1440, height: 900}]]) {
    try { await journey(b, vp, `finbank-${vp.width}@test.local`); console.log("ok  ", "FinBank journey,", name); }
    catch (e) { failed++; console.log("FAIL", "FinBank journey,", name, "\n     ", e.message.split("\n").slice(0, 6).join("\n      ")); }
  }
  await b.close(); console.log(failed ? `${failed} failed` : "all 2 passed"); process.exit(failed ? 1 : 0);
})();
