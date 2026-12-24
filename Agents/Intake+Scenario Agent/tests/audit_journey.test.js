// Browser test for the 2026-12 production bug audit: upload -> confirm -> chat and "Your month, explained".
// Run from this folder's parent:  python3 serve.py &   then   node tests/audit_journey.test.js
// Demo accounts and the synthetic statement tests/data/audit_2026_12 only. No API key: the fixed wording is shown.
const {chromium, devices} = require("playwright");
const assert = require("assert");
const path = require("path");
const BASE = process.env.FS_URL || "http://localhost:8000";
const PDF = path.join(__dirname, "..", "01 Intake Agent", "tests", "data", "audit_2026_12", "family_transfers_reversal.pdf");
const SHOTS = process.env.FS_SHOTS;   // a folder: save screenshots there

// A demo account whose profile says ₹45,000 take-home, with an old untraceable panel value of ₹29,000 from before
// the fix (no source, no date: the kind of entry that produced "you told me ₹29,000").
const account = (email, extra = {}) => `localStorage.getItem("fs_test_switched") || localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"}));
  localStorage.getItem("fs_demo_data:${email}") || localStorage.setItem("fs_demo_data:${email}", JSON.stringify(${JSON.stringify({
    setup_done: true, name: "Test", take_home: 45000, goals: [{name: "Emergency fund", target_amount: 300000, target_date: "2027-12"}],
    field_meta: {"income.salary_monthly": {source: "conversation", status: "confirmed", value: 29000}}, ...extra})}));
  localStorage.setItem("fs_motion", "off");`;

async function upload(pg, email, lang = "en") {
  pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
  await pg.addInitScript(account(email) + `localStorage.setItem("fs_lang", "${lang}");`);
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", PDF);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
}
const settled = async pg => { await pg.waitForSelector(".msg.bot"); await pg.waitForFunction(() => !document.querySelector(".typing"), null, {timeout: 30000}); await pg.waitForTimeout(300); };
const status = (pg, f) => pg.$eval(`#f [name="${f}"]`, el => el.parentElement.querySelector(".fst").textContent);
const chatText = pg => pg.$$eval(".msg.bot", ms => ms.map(m => m.innerText).join("\n"));
const shot = (pg, name) => SHOTS && pg.screenshot({path: path.join(SHOTS, name + ".png"), fullPage: false});

const tests = {
  async "A/F: confirm -> chat: profile ₹45,000 vs statement ₹68,500 is asked once; no ₹29,000 or ₹28,000; nothing re-asked"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a1@test.local");
    // B on the upload page: one question for the three family payments
    const qs = await pg.$$eval("#questions .q p", ps => ps.map(p => p.textContent));
    assert.ok(qs.some(q => /3 payments to “Shashi Shah Family”, ₹24,000 in all\. Is this money you send home\?/.test(q)), qs.join(" | "));
    assert.match(await pg.textContent("#askTitle"), /^\d+ things? to check before your snapshot$/);
    assert.equal(await pg.textContent("#s2"), "Your snapshot");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif", {timeout: 30000}); await settled(pg);
    const all = await chatText(pg) + await pg.$eval("#numbers", n => n.innerText);
    assert.doesNotMatch(all, /29,000|28,000/);
    assert.doesNotMatch(all, /you told me ₹45,000|haven't confirmed/);
    assert.match(all, /Your latest statement shows take-home salary as ₹68,500\. Your profile says ₹45,000\. Which should I use\?/);
    assert.equal(await status(pg, "income.salary_monthly"), "From statement · to confirm (1 Aug 2026 – 31 Oct 2026)");
    assert.equal(await pg.textContent("#toConfirm"), "1 to confirm");   // only the salary, until the user picks
    assert.equal(await status(pg, "fixed.family_monthly_total"), "From statement · confirmed (1 Aug 2026 – 31 Oct 2026)");
    assert.equal(await pg.inputValue('#f [name="fixed.family_monthly_total"]'), "8000");
    await pg.locator(".chip.use").click();
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "68500");
    assert.equal(await pg.textContent("#toConfirm"), "All confirmed");
    await pg.waitForTimeout(700); await pg.reload(); await settled(pg);
    assert.doesNotMatch(await chatText(pg), /Which should I use\?/);     // answered once, never asked again
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "68500");
    assert.deepEqual(pg.errors, []);
  },
  async "A: choosing the profile figure keeps it, and only that field changes"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a2@test.local");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    const rent = await pg.inputValue('#f [name="fixed.rent_monthly"]');
    await pg.locator(".chip.keep").click();
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "45000");
    assert.match(await status(pg, "income.salary_monthly"), /^From your profile/);
    assert.equal(await pg.inputValue('#f [name="fixed.rent_monthly"]'), rent);
    await pg.waitForTimeout(700); await pg.reload(); await settled(pg);
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "45000");
    assert.doesNotMatch(await chatText(pg), /Which should I use\?/);
  },
  async "A: another account in the same tab never sees this upload"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a3@test.local");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.evaluate(() => { localStorage.setItem("fs_test_switched", "1"); localStorage.setItem("fs_demo_session", JSON.stringify({email: "other@test.local"})); });
    await pg.reload(); await settled(pg);
    assert.equal(await pg.evaluate(() => sessionStorage.getItem("fs_upload_profile")), null);
    assert.doesNotMatch(await pg.$eval("#numbers", n => n.innerText) + await chatText(pg), /68,500|68500/);
  },
  async "C/E/J: the explained month reconciles, names every deduction and agrees with itself"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a4@test.local");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.locator(".chip.use").click();
    await pg.click("#x-go"); await pg.waitForSelector("#x-res:not([hidden])", {timeout: 30000});
    const q = await pg.innerText("#x-quality");   // in: 3 x 68,500 + the 4,499 reversal = 2,09,999; out: 2,09,999 - (1,12,499.33 - 52,340)
    assert.match(q, /reconciled/i); assert.doesNotMatch(q, /not found|incomplete/i);
    assert.match(q, /Opening ₹52,340 \+ money in ₹2,09,999 − money out ₹1,49,839\.67 = closing ₹1,12,499\.33/);
    const facts = await pg.innerText("#x-facts");
    // 68,500 - 18,000 - 6,500 - 8,000 = 36,000, every deduction named
    assert.match(facts, /Money in ₹68,500\. Rent ₹18,000, Loan EMIs ₹6,500, Money sent home ₹8,000, so ₹36,000 is left after fixed costs\./);
    const answer = await pg.innerText("#x-answer");
    assert.match(answer, /^Here is your month, from your numbers/);
    assert.doesNotMatch(answer, /Calculated by FinSight's engine/);
    // one goal status: the wording and the goals table say the same thing
    const rows = await pg.$$eval("#x-goals tbody tr", rs => rs.map(r => [r.querySelector("th").textContent, r.querySelector(".badge").textContent]));
    const late = rows.filter(([, s]) => s !== "On track").map(([g]) => g);
    assert.match(answer, new RegExp("Goals not on track: " + (late.join(", ") || "none")));
    assert.match(await pg.innerText("#x-trace"), /No AI draft/);   // honest trace: no key on this server
    assert.match(await pg.innerText("#x-goals"), /December 2027/);   // dates for people, not 2027-12
    await shot(pg, "explained-month");
  },
  async "I: Hindi on upload, snapshot and explained month; switching keeps the data and doesn't reload"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a5@test.local", "hi");
    assert.match(await pg.textContent("#askTitle"), /तस्वीर से पहले \d+ (बात|बातें) जाँचें/);
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.locator(".chip.use").click();
    await pg.click("#x-go"); await pg.waitForSelector("#x-res:not([hidden])", {timeout: 30000});
    await pg.waitForTimeout(500);
    const month = await pg.innerText("#x-res");
    assert.match(month, /मिलान हो गया/); assert.match(month, /तय खर्चों के बाद ₹36,000 बचते हैं/);
    assert.match(month, /आपके आँकड़ों से आपका महीना/);
    assert.doesNotMatch(month, /Statement may be incomplete|What is happening|Numbers are provisional|Left over|Saved now/);
    let navs = 0; pg.on("framenavigated", f => { if (f === pg.mainFrame()) navs++; });
    await pg.locator('[data-lang="en"]').first().click();
    await pg.waitForFunction(() => /Here is your month/.test(document.querySelector("#x-answer").innerText), null, {timeout: 30000});
    assert.equal(navs, 0);
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "68500");
    assert.match(await pg.innerText("#x-facts"), /Money in ₹68,500/);
  },
  async "mobile: Log in shows, the table scrolls inside its box, nothing overflows the page"() {
    const b = await chromium.launch(); const ctx = await b.newContext({...devices["iPhone 13"]});
    const pg = await ctx.newPage();
    await pg.addInitScript(`localStorage.setItem("fs_motion", "off")`);
    await pg.goto(BASE + "/upload");
    const head = await pg.$$eval(".topbar a", as => as.filter(a => a.offsetParent).map(a => a.textContent.trim()));
    assert.ok(head.includes("Log in") && head.includes("Sign up"), head.join(","));
    await pg.setInputFiles("#file", PDF); await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
    const m = await pg.evaluate(() => ({vw: innerWidth, doc: document.documentElement.scrollWidth,
      w: document.querySelector("#txwrap").clientWidth, sw: document.querySelector("#txwrap").scrollWidth, cue: getComputedStyle(document.querySelector("#swipe")).display}));
    assert.equal(m.doc, m.vw);                       // no page overflow
    assert.ok(m.sw > m.w && m.cue === "block", JSON.stringify(m));   // the table scrolls in its box, with a visible cue
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.waitForTimeout(400);
    // the user lands on the chat heading, with the conversation in view, and can go back up to the explained month
    const top = await pg.$eval("#whatif", e => Math.round(e.getBoundingClientRect().top));
    assert.ok(top >= 0 && top < 160, "chat heading at " + top);
    assert.equal(await pg.evaluate(() => document.documentElement.scrollWidth), 390);
    await shot(pg, "mobile-after-confirm");
    await b.close();
  },
};

(async () => {
  const browser = await chromium.launch();
  let failed = 0;
  for (const [name, t] of Object.entries(tests)) {
    const ctx = await browser.newContext();
    try { await t(ctx); console.log("ok  ", name); }
    catch (e) { failed++; console.log("FAIL", name, "\n     ", e.message.split("\n").slice(0, 6).join("\n      ")); }
    await ctx.close();
  }
  await browser.close();
  console.log(failed ? `${failed} failed` : `all ${Object.keys(tests).length} passed`);
  process.exit(failed ? 1 : 0);
})();
