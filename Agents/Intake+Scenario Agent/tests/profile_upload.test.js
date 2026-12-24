// Browser test: a returning user uploads a newer statement from Profile, reviews and confirms it, and sees the new
// snapshot on Profile and /dashboard, without onboarding. Same pipeline as /upload: invalid, corrupted and duplicate
// files, a failed save and a retry are all checked. Synthetic statements and demo accounts only.
// Run from this folder's parent:  python3 serve.py &   then  node tests/profile_upload.test.js
const {chromium} = require("playwright");
const assert = require("assert");
const path = require("path");
const BASE = process.env.FS_URL || "http://localhost:8000";
const DATA = path.join(__dirname, "..", "01 Intake Agent", "tests", "data");
const OLD = path.join(DATA, "audit_2026_12", "family_transfers_reversal.pdf");   // Aug–Oct 2026
const NEW = path.join(DATA, "finbank", "S01_young_salaried.pdf");                // Sep–Nov 2026
const GOALS = [{name: "Car", target_amount: 400000, target_date: "2028-06"}];

const seed = email => `if (!localStorage.getItem("fs_seeded")) { localStorage.setItem("fs_seeded", "1");
  localStorage.setItem("fs_demo_session", JSON.stringify({email: "${email}"}));
  localStorage.setItem("fs_demo_data:${email}", JSON.stringify(${JSON.stringify({setup_done: true, name: "Test", take_home: 68500, goals: GOALS})}));
  localStorage.setItem("fs_motion", "off"); }`;
const stored = (pg, email) => pg.evaluate(e => JSON.parse(localStorage.getItem("fs_demo_data:" + e)), email);
const noOverflow = async pg => assert.equal(await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth), 0, "sideways scroll on " + pg.url());

async function returningUser(b, vp, email) {   // a first statement through the normal upload: onboarding still works
  const ctx = await b.newContext({viewport: vp, deviceScaleFactor: 1});
  const pg = await ctx.newPage(); pg.errors = []; pg.on("pageerror", e => pg.errors.push(e.message));
  await pg.addInitScript(seed(email));
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", OLD);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
  assert.equal(await pg.isVisible("#replaces"), false);   // nothing saved yet, nothing to replace
  await pg.click("#confirm"); await pg.waitForURL("**/future#whatif");
  assert.equal((await stored(pg, email)).snapshot.period.start, "2026-08");
  return {ctx, pg};
}
async function fromProfile(pg, file) {
  await pg.goto(BASE + "/profile"); await pg.waitForSelector("#upNow:not(:empty)");
  await pg.setInputFiles("#upFile", file); await pg.waitForURL("**/upload?from=profile");
}
const reviewed = pg => pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
const replaces = async pg => { await pg.waitForFunction(() => document.querySelector("#replaces").textContent !== ""); return pg.textContent("#replaces"); };

const cases = {
  async "Profile -> newer statement -> review, correct, confirm -> saved, Profile and /dashboard updated"(b, vp) {
    const email = `prof-up-${vp.width}@test.local`, {ctx, pg} = await returningUser(b, vp, email);
    await pg.goto(BASE + "/profile");
    assert.match(await pg.textContent("#h-up"), /^Upload bank statement$/);
    assert.match(await pg.innerText("#statement"), /Upload your latest bank statement to update your financial picture\./);
    assert.match(await pg.textContent("#upNow"), /^Current statement: August 2026 – October 2026 · uploaded \d+ \w+ 2026$/);
    if (vp.width < 500) await noOverflow(pg);
    await fromProfile(pg, NEW); await reviewed(pg);
    assert.match(await replaces(pg), /^Confirming replaces your saved snapshot \(1 Aug 2026 – 31 Oct 2026\) with this statement\. Until then, nothing changes\.$/);
    assert.equal((await stored(pg, email)).snapshot.period.start, "2026-08");   // not overwritten before Confirm
    assert.equal(await pg.evaluate(() => sessionStorage.getItem("fs_pending_statement")), null);   // the hand-off is not kept
    // review and correct: answer the rent question
    await pg.locator('#questions .opts[data-q="0"] button[data-v="rent"]').click();
    assert.match(await pg.innerText("#snap"), /₹17,500/);
    if (vp.width < 500) await noOverflow(pg);
    await pg.click("#confirm"); await pg.waitForURL("**/profile#overview"); await pg.waitForSelector("#upOk:not([hidden])");
    assert.equal(await pg.textContent("#upOk"), "✓ New statement processed and saved: September 2026 – November 2026. Your dashboard and what-ifs now use it.");
    assert.match(await pg.textContent("#upNow"), /^Current statement: September 2026 – November 2026/);
    const s = (await stored(pg, email)).snapshot;
    assert.deepEqual([s.period.start, s.period.end, s.fixed.rent_monthly, s.income.salary_monthly], ["2026-09", "2026-11", 17500, 68500]);
    assert.deepEqual((await stored(pg, email)).goals.map(g => g.name), ["Car"]);   // goals untouched by a new statement
    await pg.reload(); assert.equal(await pg.isVisible("#upOk"), false);   // the message is for that save only
    await pg.goto(BASE + "/dashboard"); await pg.waitForSelector("#dash .card");
    assert.match(await pg.textContent("#period"), /Sep 2026 – Nov 2026/);   // the dashboard's own short month format
    if (vp.width < 500) await noOverflow(pg);
    assert.deepEqual(pg.errors, []); await ctx.close();
  },
  async "the same statement again is recognised as a duplicate; cancelling changes nothing"(b, vp) {
    const email = `prof-dup-${vp.width}@test.local`, {ctx, pg} = await returningUser(b, vp, email);
    const before = await stored(pg, email);
    await fromProfile(pg, OLD); await reviewed(pg);
    assert.match(await replaces(pg), /^This looks like the statement you already saved \(1 Aug 2026 – 31 Oct 2026\)\. Confirming saves the same period again; nothing is added twice\.$/);
    await pg.click("#cancel");
    assert.deepEqual(await stored(pg, email), before);
    await ctx.close();
  },
  async "not a PDF, a corrupted PDF and a failed save: honest errors, nothing saved, retry works"(b, vp) {
    const email = `prof-bad-${vp.width}@test.local`, {ctx, pg} = await returningUser(b, vp, email);
    const before = await stored(pg, email);
    await fromProfile(pg, {name: "statement.pdf", mimeType: "application/pdf", buffer: Buffer.from("this is not a statement")});
    await pg.waitForSelector("#err:not([hidden])"); assert.equal(await pg.textContent("#err"), "That file is not a PDF.");
    await fromProfile(pg, {name: "broken.pdf", mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4\n%garbage, no pages here\n%%EOF")});
    await pg.waitForSelector("#err:not([hidden])", {timeout: 60000});
    assert.ok((await pg.textContent("#err")).trim().length > 0); assert.equal(await pg.isVisible("#step2"), false);
    assert.deepEqual(await stored(pg, email), before);
    // retry on the same page with a good file, then the save itself fails
    await pg.setInputFiles("#file", NEW); await reviewed(pg);
    await pg.evaluate(() => { const set = Storage.prototype.setItem;
      Storage.prototype.setItem = function (k, v) { if (k.startsWith("fs_demo_data:")) throw new Error("Storage is full."); return set.call(this, k, v); }; });
    await pg.click("#confirm"); await pg.waitForSelector("#err2:not([hidden])");
    assert.equal(await pg.textContent("#err2"), "Storage is full."); assert.match(pg.url(), /\/upload\?from=profile$/);   // no success, no redirect
    await pg.reload();
    assert.deepEqual(await stored(pg, email), before);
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
