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

async function upload(pg, email, lang = "en", extra = {}) {
  pg.errors = []; pg.on("pageerror", e => { pg.errors.push(e.message); if (process.env.FS_STACK) console.log(e.stack); });
  await pg.addInitScript(account(email, extra) + `localStorage.setItem("fs_lang", "${lang}");`);
  await pg.goto(BASE + "/upload"); await pg.setInputFiles("#file", PDF);
  await pg.waitForSelector("#confirm:not([disabled])", {timeout: 60000});
}
const settled = async pg => { await pg.waitForSelector(".msg.bot"); await pg.waitForFunction(() => !document.querySelector(".typing"), null, {timeout: 30000}); await pg.waitForTimeout(300); };
const status = (pg, f) => pg.$eval(`#f [name="${f}"]`, el => el.parentElement.querySelector(".fst").textContent);
const chatText = pg => pg.$$eval(".msg.bot", ms => ms.map(m => m.innerText).join("\n"));
const lastBot = pg => pg.$$eval(".msg.bot", ms => ms[ms.length - 1].innerText);
async function say(pg, q) { const n = await pg.$$eval(".msg.bot", ms => ms.length); await pg.fill("#q", q); await pg.click("#send");
  await pg.waitForFunction(n => document.querySelectorAll(".msg.bot").length > n, n); await settled(pg); return lastBot(pg); }
// "Explain my month": clear the shown answer first, then wait for the new one. The result box can already be visible
// from an earlier run, so waiting for it alone could read the old card (seen on production, 2026-12-24).
async function explainMonth(pg) {
  await pg.$eval("#x-answer", e => { e.textContent = ""; });
  await pg.click("#x-go"); await pg.waitForSelector("#x-res:not([hidden])", {timeout: 30000});
  await pg.waitForFunction(() => document.querySelector("#x-answer").textContent.trim() !== "", null, {timeout: 30000});
}
const shot = (pg, name) => SHOTS && pg.screenshot({path: path.join(SHOTS, name + ".png"), fullPage: false});

const tests = {
  async "A/F: confirm -> chat: profile ₹45,000 vs statement ₹68,500 is asked once; no ₹29,000 or ₹28,000; nothing re-asked"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a1@test.local");
    // B on the upload page: one question for the three family payments
    const qs = await pg.$$eval("#questions .q p", ps => ps.map(p => p.textContent));
    assert.ok(qs.some(q => /₹8,000 to Shashi Shah every month \(7 Aug, 7 Sep, 7 Oct\), ₹24,000 in all\. Is this money you send home\?/.test(q)), qs.join(" | "));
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
    await explainMonth(pg);
    assert.match(await pg.innerText("#x-facts"), /Money in ₹45,000\./);   // the explained month uses the figure the user chose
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
    await explainMonth(pg);
    const q = await pg.innerText("#x-quality");   // in: 3 x 68,500 + the 4,499 reversal = 2,09,999; out: 2,09,999 - (1,12,499.33 - 52,340)
    assert.match(q, /reconciled/i); assert.doesNotMatch(q, /not found|incomplete/i);
    assert.match(q, /Opening ₹52,340 \+ money in ₹2,09,999 − money out ₹1,49,839\.67 = closing ₹1,12,499\.33/);
    const facts = await pg.innerText("#x-facts");
    // fixed costs 18,000 + 6,500 + 8,000 = 32,500, every deduction named; safe to spend starts from money in
    assert.match(facts, /Money in ₹68,500\. Fixed costs ₹32,500 \(rent ₹18,000, loan EMIs ₹6,500, money sent home ₹8,000\)\./);
    assert.match(facts, /Safe to spend ₹[\d,]+: money in ₹68,500 − fixed costs ₹32,500 − goal saving ₹[\d,]+/);
    const answer = await pg.innerText("#x-answer");
    assert.match(answer, /^Here is your month, from your numbers/);
    assert.doesNotMatch(answer, /Calculated by FinSight's engine/);
    // one goal status: the wording and the goals table say the same thing
    const rows = await pg.$$eval("#x-goals tbody tr", rs => rs.map(r => [r.querySelector("th").textContent, r.querySelector(".badge").textContent]));
    const late = rows.filter(([, s]) => s !== "On track").map(([g]) => g);
    assert.match(answer, late.length ? new RegExp(`Goals? behind schedule: ${late.join(", ")}`, "i") : /All goals are on track\./);
    assert.doesNotMatch(answer + rows.join(" "), /\(6 months of expenses\)/);   // readable goal names
    assert.match(await pg.innerText("#x-trace"), /No AI draft/);   // honest trace: no key on this server
    assert.match(await pg.innerText("#x-goals"), /December 2027/);   // dates for people, not 2027-12
    await shot(pg, "explained-month");
  },
  async "I: Hindi on upload, snapshot and explained month; switching keeps the data and doesn't reload"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a5@test.local", "hi");
    assert.match(await pg.textContent("#askTitle"), /तस्वीर से पहले \d+ (बात|बातें) जाँचें/);
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.locator(".chip.use").click();
    await explainMonth(pg);
    await pg.waitForTimeout(500);
    const month = await pg.innerText("#x-res");
    assert.match(month, /मिलान हो गया/); assert.match(month, /तय खर्च ₹32,500 \(/);
    assert.match(month, /आपके आँकड़ों से आपका महीना/);
    assert.doesNotMatch(month, /Statement may be incomplete|What is happening|Numbers are provisional|Left over|Saved now/);
    let navs = 0; pg.on("framenavigated", f => { if (f === pg.mainFrame()) navs++; });
    await pg.locator('[data-lang="en"]').first().click();
    await pg.waitForFunction(() => /Here is your month/.test(document.querySelector("#x-answer").innerText), null, {timeout: 30000});
    assert.equal(navs, 0);
    assert.equal(await pg.inputValue('#f [name="income.salary_monthly"]'), "68500");
    assert.match(await pg.innerText("#x-facts"), /Money in ₹68,500/);
  },
  async "coverage/EF: the chat names the printed period; emergency savings are asked, used, and the goal target is labelled as the user's"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a6@test.local", "en", {goals: [{name: "Emergency fund", target_amount: 45000, target_date: "2027-12"}]});
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    const chat = await chatText(pg);
    assert.match(chat, /Your statement covers 1 Aug 2026 to 31 Oct 2026\./); assert.doesNotMatch(chat, /29 Oct/);
    assert.equal(await status(pg, "emergency_fund.amount"), "Not confirmed");   // never filled in from the bank balance
    assert.equal(await pg.inputValue('#f [name="emergency_fund.amount"]'), "");
    // before the user says: the card, the goals table and the assumptions all show the input is missing
    await explainMonth(pg);
    const before = await pg.innerText("#x-ef");
    assert.match(before, /Saved now\s*Not confirmed\s*Counted as ₹0 until you say how much is set aside/);
    assert.match(before, /Still needed\s*₹45,000/); assert.doesNotMatch(before + await pg.innerText("#x-answer"), /1,12,499/);
    assert.match(await pg.textContent("#x-efNote"), /^Your emergency savings are not confirmed\. FinSight doesn't treat your bank balance as emergency savings/);
    assert.match(await pg.innerText("#x-goals"), /Saved so far not confirmed: counted from ₹0/);
    assert.match(await pg.innerText("#x-assume"), /Emergency savings are not confirmed, so the emergency fund is counted from ₹0/);
    await pg.locator(".chip.use").click();
    assert.match(await say(pg, "What are my recurring payments?"), /Are you currently investing through a SIP\?/);   // the salary is settled: not asked again
    assert.match(await say(pg, "no"), /How much do you have set aside for emergencies, across all your accounts\? I don't count your bank balance as emergency savings/);
    assert.match(await say(pg, "50000"), /Got it: emergency savings is ₹50,000/);
    assert.equal(await pg.inputValue('#f [name="emergency_fund.amount"]'), "50000");
    assert.match(await status(pg, "emergency_fund.amount"), /^You told me, /);
    await explainMonth(pg);
    const ef = await pg.innerText("#x-ef");
    assert.match(ef, /₹50,000[\s\S]*Savings you told us about/); assert.match(ef, /₹45,000[\s\S]*Your goal · guide: 6 months × ₹45,114 = ₹2,70,684/);
    assert.equal(await pg.textContent("#x-efNote"), "");
    assert.doesNotMatch(await pg.innerText("#x-goals"), /not confirmed/);
    await pg.waitForTimeout(700); await pg.reload(); await settled(pg);   // kept, and not asked again
    assert.equal(await pg.inputValue('#f [name="emergency_fund.amount"]'), "50000");
    assert.doesNotMatch(await chatText(pg), /set aside for emergencies/);
    assert.deepEqual(pg.errors, []);
  },
  async "I: Hindi chat: the assistant's own replies are in Hindi, with the same figures"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a7@test.local", "hi");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    const w = await chatText(pg);
    assert.match(w, /नमस्ते! मैंने आपकी वित्तीय जानकारी देख ली है/); assert.match(w, /1 अगस्त 2026 से 31 अक्टूबर 2026 तक का है/);
    assert.doesNotMatch(w, /\b(Hi|Your statement|Your latest|Your profile|Which should|Are you)\b/);
    assert.match(w, /आपके नए स्टेटमेंट में हाथ में आने वाली सैलरी ₹68,500 है। आपकी प्रोफ़ाइल में ₹45,000 है। मैं कौन-सा इस्तेमाल करूँ\?/);
    await pg.locator(".chip.use").click();
    const food = await say(pg, "अक्टूबर में खाने पर कितना खर्च किया?");
    assert.match(food, /अक्टूबर 2026 में आपने खाना डिलीवरी, किराना, बाहर खाना पर ₹[\d,]+ खर्च किए/); assert.doesNotMatch(food, /\bYou spent\b/);
    const hinglish = await say(pg, "kya mujhe small cap fund mein invest karna chahiye?");
    assert.match(hinglish, /SEBI-पंजीकृत निवेश सलाहकार/);
    // suggestion chips: shown in Hindi, and a click asks the question the rules read (same answer as typing it)
    const chips = await pg.$$eval(".msg.bot .chip.sug", cs => cs.map(c => c.textContent));
    assert.ok(chips.length >= 3, chips.join(" | "));
    for (const c of chips) assert.ok(/[\u0900-\u097F]/.test(c) && !/\b(How|What|Am I|Can I)\b/.test(c), c);
    const chip = pg.locator(".msg.bot .chip.sug", {hasText: "क्या मैं बहुत ज़्यादा खर्च कर रहा हूँ?"}).first();
    const n = await pg.$$eval(".msg.bot", ms => ms.length); await chip.click();
    await pg.waitForFunction(n => document.querySelectorAll(".msg.bot").length > n, n); await settled(pg);
    assert.equal(await pg.$$eval(".msg.me", ms => ms[ms.length - 1].innerText), "क्या मैं बहुत ज़्यादा खर्च कर रहा हूँ?");
    assert.match(await lastBot(pg), /^आपका महीना: ₹68,500 आते हैं।/);   // the English question was sent: the overview, in Hindi
    // the example chips and the chat's own labels are in Hindi too
    assert.deepEqual(await pg.$$eval("#examples .chip", cs => cs.map(c => c.textContent)), ["मेरा खर्च", "क्या मैं सही राह पर हूँ?", "कोई लक्ष्य", "कोई फ़ैसला"]);
    assert.equal(await pg.textContent("#whatif h2"), "अपने पैसों के बारे में FinSight से पूछें");
    // the same question in English gives the same rupee figure
    await pg.locator('[data-lang="en"]').first().click();
    const en = await say(pg, "How much did I spend on food in October?");
    assert.equal(en.match(/₹[\d,]+/)[0], food.match(/₹[\d,]+/)[0]);
    assert.deepEqual(pg.errors, []);
  },
  async "I: Hindi what-if: the card, the duration note and the update line are Hindi, with the English card's figures"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a9@test.local", "hi");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    await pg.locator(".chip.use").click();
    const q = "What if my rent increases by ₹5,000 for 6 months?";
    const hi = await say(pg, q);
    assert.match(hi, /क्या बदला: किराया: ₹18,000 → ₹23,000। अंतर: −₹5,000 हर महीने। आपका सहेजा स्नैपशॉट नहीं बदला।/);
    assert.match(hi, /इमरजेंसी फंड कितने महीने का\s*पुष्टि नहीं/); assert.doesNotMatch(hi, /null/);
    assert.match(hi, /इस बदलाव के साथ \(6 महीनों के लिए\) हर महीने बचेंगे: ₹18,386, यानी अभी से ₹5,000 कम/);
    assert.match(hi, /ध्यान दें: [\s\S]*यह बदलाव 6 महीने चलता है; उसके बाद महीना आज जैसा ही रहता है।/);
    assert.doesNotMatch(hi, /The change lasts|What changed|Difference|months|Notes:|tax changes/);
    assert.match(await say(pg, "My rent is 19000"), /✓ बदला गया: किराया \(इस्तेमाल हो रहे आँकड़ों में\)।\s*वापस लें/);
    await pg.click(".msg.bot:last-child .undo"); assert.match(await lastBot(pg), /बदलाव वापस लिया गया।/);
    // the same question in English: the same figures, in the same order
    await pg.locator('[data-lang="en"]').first().click();
    const en = await say(pg, q);
    assert.match(en, /The change lasts 6 months; after that the month is as it is today\./);
    const nums = t => (t.match(/−?₹[\d,]+/g) || []);
    assert.deepEqual(nums(en), nums(hi));
    assert.deepEqual(pg.errors, []);
  },
  async "trace and translation: an approved AI answer says so; a failed translation is never shown as one"(ctx) {
    const pg = await ctx.newPage(); await upload(pg, "a10@test.local", "en");
    await pg.click("#confirm"); await pg.waitForURL("**/future#whatif"); await settled(pg);
    // the words the page prints for an Explainer draft the Guard approved (the shape /api/ask returns)
    const trace = await pg.evaluate(() => { const d = document.createElement("div"); document.body.append(d);
      d.innerHTML = FS.guardTrace({source: "ai", fallback: null, status: {explainer: "drafted", guard: "passed"}, guard: {verdict: "approve", drafts: 1}});
      const t = d.textContent.replace(/\s+/g, " ").trim(); d.remove(); return t; });   // the words, not their capitals styling
    assert.equal(trace, "Engine calculated → Explainer wrote 1 draft → Compliance Guard Approved AI explanation");
    // Hindi the rules can't read, on a server with no SARVAM_API_KEY: said plainly, never passed off as a translation
    const r = await say(pg, "गए महीने भोजन में कितने रुपये गए?");
    assert.match(r, /Automatic translation isn't available right now, so your words were read as typed\./);
    assert.doesNotMatch(r, /Translated with Sarvam/);
    assert.deepEqual(pg.errors, []);
  },
  async "mobile: Log in shows, each row shows its category under the description, nothing overflows the page"() {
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
    assert.ok(m.sw <= m.w + 1 && m.cue === "none", JSON.stringify(m));   // 390px: no sideways scrolling to find the category, so no swipe hint
    await pg.waitForSelector("#snap .line.head", {state: "attached"});
    const row = await pg.evaluate(() => { const r = document.querySelector("#txns tbody tr"), c = r.querySelector(".mcat"), d = r.querySelector(".desc");
      return {cat: c.offsetParent !== null && c.textContent, under: c.getBoundingClientRect().top >= d.getBoundingClientRect().bottom,
        col: getComputedStyle(document.querySelector("#txns th.catcol")).display, notes: getComputedStyle(document.querySelector("#snap .line.head small")).display}; });
    assert.ok(row.cat && row.under && row.col === "none" && row.notes === "none", JSON.stringify(row));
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
