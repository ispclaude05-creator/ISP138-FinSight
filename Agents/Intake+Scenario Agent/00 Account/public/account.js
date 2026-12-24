/* FinSight account, shared by every page:
   - sign up / log in with Supabase Auth when the server has SUPABASE_URL + SUPABASE_ANON_KEY (see /api/config),
     otherwise a clearly labelled demo mode that keeps everything in this browser only;
   - the saved profile (about you, goals, latest confirmed snapshot) in the `profiles` table, one row per user;
   - the top bar and the left hamburger menu, drawn in place of <aside class="side" data-page="...">. */
(() => {
const SB_CDN = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/+esm";
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const LS = {get: k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch { return null; } },
  set: (k, v) => localStorage.setItem(k, JSON.stringify(v)), del: k => localStorage.removeItem(k)};

let sbP = null;
const sb = () => sbP ||= fetch("/api/config").then(r => r.ok ? r.json() : {}).catch(() => ({}))
  .then(async c => c.supabase_url && c.supabase_anon_key
    ? (await import(SB_CDN)).createClient(c.supabase_url, c.supabase_anon_key) : null);

async function user() {
  const c = await sb();
  if (c) { const {data} = await c.auth.getSession(); const u = data.session?.user; return u ? {id: u.id, email: u.email, mode: "cloud"} : null; }
  const d = LS.get("fs_demo_session");
  return d ? {id: "demo", email: d.email, mode: "demo"} : null;
}
const mode = async () => (await sb()) ? "cloud" : "demo";

async function signInWithGoogle(next = "/dashboard") {
  const c = await sb();
  if (!c) { LS.set("fs_demo_session", {email: "demo@finsight.local"}); location.href = "/setup"; return; }   // demo mode: a browser-only account
  const safeNext = typeof next === "string" && next.startsWith("/") && !next.startsWith("//") ? next : "/dashboard";
  // Always return OAuth to the public production site, even if sign-in was started from localhost.
  const redirectTo = `https://finsight-intake-scenario.vercel.app/login?next=${encodeURIComponent(safeNext)}`;
  const {error} = await c.auth.signInWithOAuth({provider: "google", options: {redirectTo}});
  if (error) throw error;
}

async function signOut() {
  const c = await sb();
  if (c) await c.auth.signOut();
  LS.del("fs_demo_session"); sessionStorage.removeItem("fs_upload_profile"); sessionStorage.removeItem("fs_upload_lines"); sessionStorage.removeItem("fs_pending_statement");
}

const demoKey = u => "fs_demo_data:" + u.email;
async function load() {
  const u = await user(); if (!u) return null;
  if (u.mode === "demo") return LS.get(demoKey(u)) || {};
  const {data, error} = await (await sb()).from("profiles").select("data").eq("id", u.id).maybeSingle();
  if (error) throw error;
  return data?.data || {};
}

async function save(patch) {
  const u = await user(); if (!u) throw new Error("Log in first.");
  const next = {...(await load()), ...patch, updated_at: new Date().toISOString()};
  for (const k of Object.keys(next)) if (next[k] === undefined) delete next[k];
  if (u.mode === "demo") LS.set(demoKey(u), next);
  else {
    const {error} = await (await sb()).from("profiles").upsert({id: u.id, data: next, updated_at: next.updated_at});
    if (error) throw error;
  }
  return next;
}

async function deleteAccount() {
  const u = await user(); if (!u) return;
  if (u.mode === "demo") {
    LS.del(demoKey(u));
  } else {
    const {error} = await (await sb()).rpc("delete_my_account");   // deletes the auth user; the profile row cascades
    if (error) throw error;
  }
  LS.del("fs_guard_log");
  await signOut();
}

// Pages that need an account: send visitors to /login, and new accounts to /setup first.
async function requireUser({setup = true} = {}) {
  const u = await user();
  if (!u) { location.replace("/login?next=" + encodeURIComponent(location.pathname)); return new Promise(() => {}); }
  const data = await load();
  if (setup && !data.setup_done) { location.replace("/setup"); return new Promise(() => {}); }
  return {user: u, data};
}

// The snapshot the agents work on: this tab's fresh upload first, then the one saved to the account.
async function snapshot() {
  let up = JSON.parse(sessionStorage.getItem("fs_upload_profile") || "null");
  const who = (await user().catch(() => null))?.email || "";
  if (up?.owner && up.owner !== who) {   // uploaded under another account in this tab: never show it to this one
    sessionStorage.removeItem("fs_upload_profile"); sessionStorage.removeItem("fs_upload_lines"); up = null;
  }
  const d = await load().catch(() => null);
  // goals live in one place, the account's list; a snapshot's copy of them can be stale (e.g. a goal deleted since)
  const live = p => Array.isArray(d?.goals) ? {...p, goals: d.goals} : p;
  if (up) return {profile: live(up), source: "upload", at: up.confirmed_at};
  return d?.snapshot ? {profile: live(d.snapshot), source: "saved", at: d.snapshot_at} : null;
}

// Every Compliance Guard verdict this browser has seen, for the Get Expert Financial Inputs page. Local only.
function logGuard(question, guard, fallback) {
  if (!guard?.verdict) return;
  const log = LS.get("fs_guard_log") || [];
  log.unshift({at: new Date().toISOString(), question: String(question).slice(0, 200), verdict: guard.verdict,
    reasons: (guard.reasons || []).slice(0, 3), drafts: guard.drafts || 0, fallback: fallback || null});
  LS.set("fs_guard_log", log.slice(0, 20));
}

// Goal rows (name, amount, month), used by setup, My Profile and the what-if page. read() returns the filled-in
// rows, keeping any other fields a goal already has (category, kind, saved so far...) so editing never drops them.
// The editor works as soon as the page loads; pages fill it in with set() once the account has loaded.
const EXTRA = ["category", "kind", "saved_amount", "monthly_contribution", "sip_linked"];
function goalEditor(box, list = [], onChange = () => {}) {
  const add = (g = {name: "", target_amount: "", target_date: ""}, focus) => {
    if (box.children.length >= 8) return false;
    const row = document.createElement("div"); row.className = "goal";
    row.extra = Object.fromEntries(EXTRA.filter(k => g[k] != null).map(k => [k, g[k]]));
    row.innerHTML = `<label>Goal<input class="gn" maxlength="60" value="${esc(g.name)}" placeholder="e.g. Down payment for a flat"></label>
      <label>Amount (₹)<input class="ga" inputmode="numeric" value="${esc(g.target_amount)}" placeholder="e.g. 300000"></label>
      <label>By<input class="gd" type="month" value="${esc(g.target_date)}"></label>
      <button type="button" class="x" aria-label="Remove goal">×</button>`;
    row.querySelector(".x").onclick = () => { row.remove(); onChange(); };
    row.querySelector(".gn").oninput = () => onChange();
    box.append(row); onChange();
    if (focus) row.querySelector(focus).focus();
    return true;
  };
  const set = l => { box.innerHTML = ""; (l || []).forEach(g => add(g)); onChange(); };
  const names = () => [...box.querySelectorAll(".gn")].map(i => i.value.trim().toLowerCase());
  const remove = name => { [...box.querySelectorAll(".goal")].find(r => r.querySelector(".gn").value.trim().toLowerCase() === name.toLowerCase())?.remove(); onChange(); };
  const read = () => [...box.querySelectorAll(".goal")].map(r => ({...r.extra, name: r.querySelector(".gn").value.trim(),
    target_amount: Number(r.querySelector(".ga").value.replace(/[,\s₹]/g, "")), target_date: r.querySelector(".gd").value}))
    .filter(g => g.name || g.target_amount || g.target_date);
  set(list);
  return {add, read, set, names, remove};
}

// What can be picked in "What are you saving for?". Only names and categories: amounts and dates always come
// from the user, never from the goal's name.
const ym = years => { const d = new Date(); d.setFullYear(d.getFullYear() + years); return d.toISOString().slice(0, 7); };
const GOAL_CATALOGUE = [
  ["Home & Property", ["Down payment for a house", "Buy a house outright", "Buy a plot of land", "Home renovation", "Home furnishing", "Home loan repayment"]],
  ["Education & Career", ["Higher education", "MBA / postgraduate studies", "Study abroad", "Professional certification", "Skill development courses", "Career break fund"]],
  ["Family & Relationships", ["Wedding expenses", "Child's education", "Child's future fund", "Family support", "Parents' healthcare", "Family vacation"]],
  ["Lifestyle & Major Purchases", ["Buy a car", "Buy a two-wheeler", "Buy electronics", "Travel / international vacation", "Major personal purchase"]],
  ["Financial Security", ["Emergency fund", "Medical contingency fund", "Retirement savings", "Build a savings buffer", "Pay off credit-card debt", "Repay personal loan", "Repay education loan"]],
  ["Investments & Wealth Building", ["Build an investment corpus", "Long-term wealth creation", "Build mutual fund portfolio", "Build a fixed deposit", "Financial independence"]],
  ["Personal & Other Goals", ["Start a business", "Relocation / moving cities", "Pet expenses", "Special occasion", "Other personal goal"]]];
const CUSTOM = "Your own goals";
const tidy = s => String(s ?? "").replace(/\s+/g, " ").trim();
const key = s => tidy(s).toLowerCase();
// Every word of the query found somewhere in the goal's name: "house" -> both house goals, "pay loan" -> the loan goals.
// Names only: matching category names too would list all of "Education & Career" for "car".
const goalMatches = (q, name) => key(q).split(" ").every(w => key(name).includes(w));

// The searchable "What are you saving for?" picker. onPick({name, category, kind}) gets one goal at a time.
// Custom goals are saved in the signed-in user's own profile row (custom_goals), so only they ever see them.
let pickerN = 0;
function goalPicker(host, onPick, say = () => {}) {
  const id = "gp" + ++pickerN;
  let custom = [], open = false, active = -1, chosen = null;
  host.classList.add("gpick");
  host.innerHTML = `<label class="gp-label" for="${id}-in">What are you saving for?</label>
    <div class="gp-box"><input id="${id}-in" class="gp-in" role="combobox" aria-expanded="false" aria-controls="${id}-list"
      aria-autocomplete="list" autocomplete="off" placeholder="Select a goal"><span class="gp-caret" aria-hidden="true"></span></div>
    <div class="gp-panel" hidden><div class="gp-list" id="${id}-list" role="listbox" aria-label="Goals"></div>
      <p class="gp-none" hidden>No goals found.</p>
      <button type="button" class="gp-addopt" tabindex="-1">+ Add a goal not listed</button></div>
    <div class="gp-custom" role="group" aria-label="Add your own goal" hidden><label>Enter your goal<input class="gp-cin" maxlength="60" placeholder="e.g. Save for a photography studio"></label>
      <div class="gp-actions"><button type="button" class="go gp-save">Add goal</button><button type="button" class="gp-cancel">Cancel</button></div>
      <p class="note err gp-err" role="alert" hidden></p></div>`;
  const $ = s => host.querySelector(s), inp = $(".gp-in"), panel = $(".gp-panel"), list = $(".gp-list"), addOpt = $(".gp-addopt");
  const form = $(".gp-custom"), cin = $(".gp-cin"), err = $(".gp-err");
  const groups = () => [...GOAL_CATALOGUE, [CUSTOM, custom.map(g => g.name)]];
  let opts = [];   // the options on screen, in order; the last is "+ Add a goal not listed"
  const draw = () => {
    const q = chosen && inp.value === chosen.name ? "" : inp.value;
    let n = 0;
    list.innerHTML = groups().map(([cat, names], gi) => {
      const hits = names.filter(nm => goalMatches(q, nm));
      return hits.length ? `<div role="group" aria-labelledby="${id}-g${gi}"><div class="gp-cat" id="${id}-g${gi}" role="presentation">${esc(cat)}</div>${hits.map(nm =>
        `<div role="option" id="${id}-o${n++}" class="gp-opt" data-cat="${esc(cat)}" aria-selected="${chosen?.name === nm}">${esc(nm)}</div>`).join("")}</div>` : "";
    }).join("");
    opts = [...list.querySelectorAll(".gp-opt"), addOpt];
    $(".gp-none").hidden = n > 0;
    addOpt.id = id + "-add"; addOpt.setAttribute("role", "option");
    mark(Math.min(active, opts.length - 1));
  };
  const mark = i => {
    active = i;
    opts.forEach((o, j) => o.classList.toggle("on", j === i));
    if (i >= 0) { inp.setAttribute("aria-activedescendant", opts[i].id); opts[i].scrollIntoView({block: "nearest"}); }
    else inp.removeAttribute("aria-activedescendant");
  };
  const show = on => {
    open = on; panel.hidden = !on; inp.setAttribute("aria-expanded", on);
    if (on) { draw(); host.classList.add("open"); } else { host.classList.remove("open"); mark(-1); if (!form.hidden) return; inp.value = chosen?.name || ""; }
  };
  const pick = o => {
    if (o === addOpt) return startCustom();
    const cat = o.dataset.cat;
    chosen = {name: o.textContent, category: cat === CUSTOM ? "Custom" : cat, kind: cat === CUSTOM ? "custom" : "predefined"};
    inp.value = chosen.name; show(false); onPick(chosen);
  };
  const startCustom = () => {   // what was typed in the search becomes the starting name
    const typed = inp.value !== chosen?.name ? tidy(inp.value) : "";
    show(false); form.hidden = false; err.hidden = true; cin.value = typed; cin.focus();
  };
  const stopCustom = () => { form.hidden = true; inp.value = chosen?.name || ""; inp.focus(); };
  inp.onfocus = () => { if (!open) show(true); };
  inp.onclick = () => { if (!open) show(true); };
  inp.oninput = () => { if (!open) show(true); active = 0; draw(); };
  inp.onkeydown = e => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); if (!open) return show(true);
      mark((active + (e.key === "ArrowDown" ? 1 : -1) + opts.length) % opts.length); }
    else if (e.key === "Home" && open) { e.preventDefault(); mark(0); }
    else if (e.key === "End" && open) { e.preventDefault(); mark(opts.length - 1); }
    else if (e.key === "Enter" && open && active >= 0) { e.preventDefault(); pick(opts[active]); }
    else if (e.key === "Escape" && open) { e.preventDefault(); show(false); }
    else if (e.key === "Tab" && open) show(false);
  };
  list.onmousedown = addOpt.onmousedown = e => e.preventDefault();   // keep focus in the search box
  list.onclick = e => { const o = e.target.closest(".gp-opt"); if (o) pick(o); };
  addOpt.onclick = startCustom;
  list.onmousemove = e => { const o = e.target.closest(".gp-opt"); if (o) mark(opts.indexOf(o)); };
  document.addEventListener("mousedown", e => { if (open && !host.contains(e.target)) show(false); });
  $(".gp-cancel").onclick = stopCustom;
  form.onkeydown = e => {
    if (e.key === "Escape") { e.preventDefault(); stopCustom(); }
    else if (e.key === "Enter" && e.target === cin) { e.preventDefault(); addCustom(); }
  };
  $(".gp-save").onclick = () => addCustom();
  const addCustom = async () => {
    const name = tidy(cin.value), fail = m => { err.textContent = m; err.hidden = false; cin.focus(); };
    if (!name) return fail("Enter a name for your goal.");
    if (name.length > 60) return fail("Keep the goal name under 60 characters.");
    const same = groups().flatMap(([cat, ns]) => ns.map(nm => [cat, nm])).find(([, nm]) => key(nm) === key(name));
    form.hidden = true;
    if (same) {   // already a goal: select that one instead of making a copy
      chosen = {name: same[1], category: same[0] === CUSTOM ? "Custom" : same[0], kind: same[0] === CUSTOM ? "custom" : "predefined"};
      inp.value = chosen.name; say(`“${same[1]}” is already in the list, so it's selected.`); return onPick(chosen);
    }
    custom.push({name, category: "Custom", created_at: new Date().toISOString()});
    chosen = {name, category: "Custom", kind: "custom"}; inp.value = name; onPick(chosen);
    try { await save({custom_goals: custom}); }
    catch { say("Added for this visit. Log in to keep your own goals for next time."); }
  };
  load().then(d => { if (Array.isArray(d?.custom_goals)) custom = d.custom_goals.filter(g => tidy(g?.name)).map(g => ({...g, name: tidy(g.name).slice(0, 60)})); if (open) draw(); }).catch(() => {});
  return {clear: () => { chosen = null; inp.value = ""; }};
}

// The picker over a goal editor: picking a goal adds a row with its name only; the amount and date stay
// empty until the user types them.
function goalIdeas(pickerBox, box, list, say = () => {}) {
  const ed = goalEditor(box, list);
  goalPicker(pickerBox, g => {
    const at = ed.names().indexOf(g.name.toLowerCase());
    if (at >= 0) { say(`“${g.name}” is already on your list.`); return box.querySelectorAll(".goal")[at].querySelector(".ga").focus(); }
    ed.add({name: g.name, category: g.category, kind: g.kind, target_amount: "", target_date: ""}, ".ga") || say("You can have up to 8 goals.");
  }, say);
  return ed;
}
function goalProblem(goals, min = 1) {   // min 0: an empty list is allowed (My goals, after deleting the last one)
  const now = new Date().toISOString().slice(0, 7);
  if (goals.length < min) return "Add at least one goal.";
  if (goals.length > 8) return "You can have up to 8 goals.";
  for (const x of goals) {
    if (!x.name) return "Every goal needs a name.";
    if (!(x.target_amount > 0 && x.target_amount < 1e10)) return `Give “${x.name}” an amount in rupees.`;
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(x.target_date) || x.target_date <= now) return `Pick a future month for “${x.name}”.`;
  }
  return "";
}

// Tiny safe markdown for agent answers: escape first, then bold and bullet lists.
function md(text) {
  const lines = esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/(^|\s)_(\S[^_\n]*?\S)_(?=\s|$|[.,])/gm, "$1<em>$2</em>").split("\n");
  let html = "", inList = false;
  for (const l of lines) {
    const li = l.match(/^\s*(?:[-*•]|\d+\.)\s+(.*)/);
    if (li && !inList) { html += "<ul>"; inList = true; }
    if (!li && inList) { html += "</ul>"; inList = false; }
    if (li) html += `<li>${li[1]}</li>`; else if (l.trim() && !/^#+\s*$/.test(l)) html += `<p>${l.replace(/^#+\s*/, "")}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}

// "Engine → Explainer → Compliance Guard ✓" line under an answer from /api/ask.
// The state shown is what actually happened: a guard that errored is "Error", never "Rejected".
const GSTATE = {passed: ["approve", "Approved"], rejected: ["reject", "Rejected"], escalated: ["escalate", "Referred to an adviser"],
  error: ["error", "Error: could not check"], not_run: ["skipped", "Not run"]};
const VERDICT_STATE = {approve: "passed", reject: "rejected", escalate: "escalated", skipped: "not_run"};
function guardTrace(out) {
  const g = out.guard; if (!g) return "";
  const f = out.fallback || "", st = out.status || {};
  const gs = st.guard || (f === "guard_error" ? "error" : VERDICT_STATE[g.verdict] || "not_run");
  const [cls, label] = GSTATE[gs] || GSTATE.not_run;
  const why = f === "claude_unavailable: not_configured" ? "AI explanations are not set up on this server, so you see FinSight's fixed wording with the engine's numbers."
    : f.startsWith("claude_unavailable") ? "The AI could not be reached just now, so you see FinSight's fixed wording with the engine's numbers. Try again in a minute."
    : f === "guard_error" ? "The Compliance Guard could not check the AI's draft, so the draft was not shown. You see FinSight's fixed wording with the engine's numbers."
    : f === "guard_rejected" ? "The Compliance Guard rejected the AI's drafts, so you see FinSight's fixed wording with the engine's numbers."
    : f === "escalated" ? "This needs a SEBI-registered investment adviser; FinSight only explains your own numbers."
    : g.verdict === "skipped" && !f ? "Some inputs were missing, so there was nothing to check." : "";
  const drafts = g.drafts ? `Explainer wrote ${g.drafts} draft${g.drafts > 1 ? "s" : ""}` : "No AI draft";
  // fixed wording is still checked by the Guard's deterministic rules: say that, and never call it an AI approval
  const rules = out.source === "engine_template" && Array.isArray(out.template_check)
    ? ` <span class="verdict ${out.template_check.length ? "reject" : "approve"}">${out.template_check.length ? "Rule check failed" : "Rule check passed"}</span>` : "";
  const src = out.source === "engine_template" ? ' <span class="verdict skipped">Fixed wording, no AI</span>' : ' <span class="verdict approve">AI explanation</span>';
  return `<p class="trace"><b>Engine</b> calculated → <b>${drafts}</b> → <b>Compliance Guard</b> <span class="verdict ${cls}">${esc(gs === "not_run" && rules ? "AI review not run" : label)}</span>${rules}${src}</p>`
    + (why ? `<p class="disclaimer" style="margin-top:4px">${esc(why)}</p>` : "")
    + (gs === "rejected" && g.reasons?.length ? `<p class="disclaimer" style="margin-top:4px">Guard's reasons: ${esc(g.reasons.join("; "))}</p>` : "");
}

// Statement quality, from the confirmed snapshot (Intake agent). Shown before any number is relied on.
// Built sentences carry their own Hindi (a dictionary can't match text with numbers in it).
function qualityPanel(p) {
  const q = p?.quality; if (!q?.status) return "";
  const T = (en, hi) => lang() === "hi" ? hi : en;
  const QSTATE = {reconciled: ["ok", T("Reconciled", "मिलान हो गया")], unreconciled: ["warn", T("Statement doesn't add up", "स्टेटमेंट का हिसाब नहीं मिलता")],
    incomplete: ["warn", T("Statement may be incomplete", "स्टेटमेंट अधूरा हो सकता है")], extraction_error: ["err", T("Statement could not be read", "स्टेटमेंट पढ़ा नहीं जा सका")]};
  const [cls, title] = QSTATE[q.status] || ["warn", q.status];
  const r = n => n == null ? T("not found", "नहीं मिला") : (n < 0 ? "−" : "") + "₹" + Math.abs(n).toLocaleString("en-IN", {maximumFractionDigits: 2});
  const facts = [[T("Opening balance", "शुरुआती बैलेंस"), q.opening_balance], [T("Money in", "आया पैसा"), q.total_credits],
    [T("Money out", "गया पैसा"), q.total_debits], [T("Closing balance", "अंतिम बैलेंस"), q.closing_balance]]
    .map(([l, v]) => `<span><small>${l}</small><b>${r(v)}</b></span>`).join("");
  const n = q.transactions, other = q.other_lines ?? q.unclassified_lines, ai = q.inferred_lines;   // same count as the upload page's Other filter
  const meta = [n != null && T(`${n} transactions`, `${n} लेन-देन`), q.added_by_user && T(`${q.added_by_user} added by you`, `${q.added_by_user} आपने जोड़े`),
    q.days && T(`${q.days} days`, `${q.days} दिन`), q.pages && T(`${q.pages} page${q.pages > 1 ? "s" : ""}`, `${q.pages} पेज`),
    other && T(`${other} transaction${other > 1 ? "s" : ""} in Other — check them`, `${other} लेन-देन ‘अन्य’ में — इन्हें जाँचें`),
    ai && T(`${ai} categor${ai > 1 ? "ies" : "y"} suggested by the AI reader`, `${ai} श्रेणियाँ AI रीडर ने सुझाईं`)].filter(Boolean).join(" · ");
  const check = q.status === "reconciled"
    ? T(`Opening ${r(q.opening_balance)} + money in ${r(q.total_credits)} − money out ${r(q.total_debits)} = closing ${r(q.closing_balance)}, and every running balance follows from the row before.`,
        `शुरुआती ${r(q.opening_balance)} + आया ${r(q.total_credits)} − गया ${r(q.total_debits)} = अंतिम ${r(q.closing_balance)}, और हर पंक्ति का बैलेंस पिछली पंक्ति से मिलता है।`)
    : q.difference ? T(`Opening + money in − money out should equal the closing balance; it is off by <b>${r(q.difference)}</b>.`,
        `शुरुआती + आया − गया, अंतिम बैलेंस के बराबर होना चाहिए; इसमें <b>${r(q.difference)}</b> का अंतर है।`)
    : q.status === "incomplete" ? T("FinSight couldn't find a balance it needs, so it can't check the statement. This is missing data, not a mistake in your figures.",
        "FinSight को ज़रूरी बैलेंस नहीं मिला, इसलिए स्टेटमेंट की जाँच नहीं हो सकी। यह छूटी जानकारी है, आपके आँकड़ों की गलती नहीं।") : "";
  const say = t => (lang() === "hi" && HI && tr(t)) || t;   // the Intake agent's sentences, in Hindi where known
  const issues = (q.issues || []).map(i => `<li>${esc(say(i))}</li>`).join("");
  const notes = (p.notes || []).map(i => `<li>${esc(say(i))}</li>`).join("");
  return `<div class="quality ${cls}" role="status"><p class="qtitle"><span class="verdict ${cls === "ok" ? "approve" : cls === "err" ? "reject" : "escalate"}">${esc(title)}</span>`
    + (q.provisional ? ` <span class="qprov">${T("Numbers are provisional", "आँकड़े अभी पक्के नहीं हैं")}</span>` : "") + `</p>`
    + `<div class="qfacts">${facts}</div>`
    + (check ? `<p class="qdiff">${check}</p>` : "")
    + (meta ? `<p class="qmeta">${esc(meta)}</p>` : "")
    + (issues ? `<ul class="qlist">${issues}</ul>` : "")
    + (notes ? `<details class="qnotes"><summary>${T("How these numbers were worked out", "ये आँकड़े कैसे निकाले गए")}</summary><ul class="qlist">${notes}</ul></details>` : "")
    + `</div>`;
}

// Motion on/off (Settings in My Profile). The system's "reduce motion" setting always wins in CSS.
const motionOn = () => localStorage.getItem("fs_motion") !== "off";
function setMotion(on) { localStorage.setItem("fs_motion", on ? "on" : "off"); document.documentElement.classList.toggle("calm", !on); }

// ---------- app shell: top bar with page tabs, profile menu, hero decoration, motion ----------
const I = (p, s = 16) => `<svg width="${s}" height="${s}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const ICON = {
  dashboard: '<rect x="2.5" y="2.5" width="4.5" height="5.5" rx="1"/><rect x="9" y="2.5" width="4.5" height="3.5" rx="1"/><rect x="2.5" y="10" width="4.5" height="3.5" rx="1"/><rect x="9" y="8" width="4.5" height="5.5" rx="1"/>',
  intake: '<path d="M8 10.5V3M4.8 6.2 8 3l3.2 3.2M3 13h10"/>',
  future: '<path d="M3 4.5h4M10 4.5h3M3 11.5h7M13 11.5h0"/><circle cx="8.5" cy="4.5" r="1.5"/><circle cx="11.5" cy="11.5" r="1.5"/>',
  analysis: '<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 10.5v-2M8 10.5v-5M10.5 10.5V7.5"/>',
  safety: '<path d="M8 2.2 12.8 4v3.8c0 2.9-2 4.9-4.8 5.9-2.8-1-4.8-3-4.8-5.9V4z"/><path d="m6.2 8 1.3 1.3L10 6.8"/>',
  profile: '<circle cx="8" cy="5.8" r="2.6"/><path d="M3 13.5c.9-2.4 2.8-3.7 5-3.7s4.1 1.3 5 3.7"/>',
  edit: '<path d="M10.5 2.8 13.2 5.5 6 12.7H3.3V10z"/>',
  goals: '<circle cx="8" cy="8" r="5.5"/><circle cx="8" cy="8" r="2.5"/>',
  settings: '<circle cx="8" cy="8" r="2"/><path d="M8 1.8v1.6M8 12.6v1.6M1.8 8h1.6M12.6 8h1.6M3.6 3.6l1.1 1.1M11.3 11.3l1.1 1.1M3.6 12.4l1.1-1.1M11.3 4.7l1.1-1.1"/>',
  privacy: '<rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.5a2.5 2.5 0 0 1 5 0V7"/>',
  out: '<path d="M6 13.5H3.5a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1H6M10.5 11 13.5 8l-3-3M13.5 8H6"/>',
};
const NAV = [
  ["dashboard", "/dashboard", "Dashboard", "Your money at a glance"],
  ["intake", "/upload", "Get Analysis", "Upload and check your statement"],
  ["future", "/future", "Check your financial future", "Your month, and what-ifs"],
  ["safety", "/safety", "Get Expert Financial Inputs", "What we will and won't say"],
];
let logoN = 0;
const LOGO = (s = 36, id = "lg" + logoN++) => `<svg width="${s}" height="${s}" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#001D39"/><stop offset="1" stop-color="#0A4174"/></linearGradient></defs><rect width="32" height="32" rx="9" fill="url(#${id})"/><circle cx="14" cy="14" r="7.5" fill="none" stroke="#fff" stroke-width="2.6"/><path d="M19.6 19.6 25 25" stroke="#fff" stroke-width="3" stroke-linecap="round"/><path d="M10 16.5l2.6-2.6 2 1.6 3.2-3.6" fill="none" stroke="#E5B66F" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const CARET = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="m3 4.5 3 3 3-3"/></svg>';

function drawShell(side) {
  const page = side.dataset.page, main = document.querySelector(".main");
  document.documentElement.classList.toggle("calm", !motionOn());
  document.body.insertAdjacentHTML("afterbegin", '<div class="flow" aria-hidden="true"><i></i><i></i><i></i><i></i></div><div class="scrim" id="scrim"></div>');
  if (["home", "login", "setup"].includes(page)) {   // signed-out and first-run pages: logo, language and log in only, no menu
    side.remove();
    main.insertAdjacentHTML("afterbegin", `<div class="topbar"><a class="brand" href="/">${LOGO(32)}<span><b>FinSight</b><small>Financial Planning</small></span></a>
      <span class="sp"></span><div class="seg langsw" role="group" aria-label="Language" data-noi18n><button type="button" data-lang="en" aria-pressed="true">English</button><button type="button" data-lang="hi" aria-pressed="false" lang="hi">हिन्दी</button></div>
      <div class="me" id="me"></div></div>`);
    drawMe(document.getElementById("me")); return;
  }
  side.id = "drawer"; side.setAttribute("aria-label", "FinSight menu");
  side.innerHTML = `<div class="head"><a class="brand" href="/">${LOGO()}<span><b>FinSight</b><small>Financial Planning</small></span></a>
      <button type="button" class="close" aria-label="Close menu">×</button></div>
    <nav class="nav" aria-label="FinSight"><p class="navlabel">Menu</p>${NAV.map(([k, href, label, sub]) =>
      `<a href="${href}"${k === page ? ' aria-current="page"' : ""}><span class="ic">${I(ICON[k], 17)}</span><span><b>${label}</b><small>${sub}</small></span></a>`).join("")}</nav>
    <div class="promise"><b>${I(ICON.privacy)} Privacy promise</b>Your statement is read once and never stored. FinSight never moves money.</div>`;
  main.insertAdjacentHTML("afterbegin", `<div class="topbar">
    <button type="button" class="burger" aria-label="Open menu" aria-controls="drawer" aria-expanded="false"><span></span></button>
    <a class="brand" href="/">${LOGO(32)}<span><b>FinSight</b><small>Financial Planning</small></span></a>
    <span class="sp"></span><div class="seg langsw" role="group" aria-label="Language" data-noi18n><button type="button" data-lang="en" aria-pressed="true">English</button><button type="button" data-lang="hi" aria-pressed="false" lang="hi">हिन्दी</button></div>
    <div class="me" id="me"></div></div>`);

  const burger = main.querySelector(".burger"), scrim = document.getElementById("scrim");
  const open = on => {
    side.classList.toggle("open", on); scrim.classList.toggle("on", on); burger.setAttribute("aria-expanded", on);
    if (on) side.querySelector(".nav a").focus(); else burger.focus();
  };
  burger.onclick = () => open(true);
  scrim.onclick = side.querySelector(".close").onclick = () => open(false);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && side.classList.contains("open")) open(false); });

  // hero: 3D orb + pointer parallax
  const hero = document.querySelector("header.top");
  if (hero) {
    hero.insertAdjacentHTML("beforeend", '<div class="orb" aria-hidden="true"><div class="in"><div class="fl"><span class="ring r3"></span><span class="ring r1"><i class="dot"></i></span><span class="ring r2"></span><span class="core">₹</span></div></div></div>');
    const orb = hero.querySelector(".orb .in");
    hero.addEventListener("pointermove", e => {
      const r = hero.getBoundingClientRect(), x = (e.clientX - r.left) / r.width - .5, y = (e.clientY - r.top) / r.height - .5;
      orb.style.setProperty("--ry", `${x * 40}deg`); orb.style.setProperty("--rx", `${-y * 40}deg`);
    });
    hero.addEventListener("pointerleave", () => { orb.style.setProperty("--ry", "0deg"); orb.style.setProperty("--rx", "0deg"); });
  }

  // entrance + scroll reveal for cards (also cards added later, like chat results)
  if (motionOn() && !matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
    document.body.classList.add("anim");
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("shown"); io.unobserve(e.target); } }), {threshold: .08});
    let n = 0;
    const watch = el => { if (el.classList.contains("rv")) return; el.classList.add("rv"); el.style.transitionDelay = `${Math.min(n++, 6) * 70}ms`; io.observe(el); };
    document.querySelectorAll(".content .card, .content .ask").forEach(watch);
    setTimeout(() => { n = 0; document.querySelectorAll(".rv").forEach(el => el.style.transitionDelay = ""); }, 1200);
    new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(x => x.nodeType === 1 && x.matches?.(".content .card") && watch(x))))
      .observe(document.querySelector(".content") || document.body, {childList: true, subtree: true});
  }
  // 3D tilt on anything marked .tilt
  document.addEventListener("pointermove", e => {
    const t = e.target.closest?.(".tilt"); if (!t || !motionOn()) return;
    const r = t.getBoundingClientRect();
    t.style.setProperty("--ty", `${((e.clientX - r.left) / r.width - .5) * 8}deg`); t.style.setProperty("--tx", `${-((e.clientY - r.top) / r.height - .5) * 8}deg`);
  });
  document.addEventListener("pointerout", e => { const t = e.target.closest?.(".tilt"); if (t && !t.contains(e.relatedTarget)) { t.style.removeProperty("--tx"); t.style.removeProperty("--ty"); } });

  drawMe(document.getElementById("me"));
}

async function drawMe(box) {
  const u = await user().catch(() => null);
  if (!u) { box.innerHTML = `<a class="ghost" href="/login">Log in</a> <a class="cta" href="/login?mode=signup">Sign up</a>`; box.style.display = "flex"; return; }
  const d = await load().catch(() => ({})) || {};
  const name = d.name || u.email.split("@")[0], ini = esc(name[0].toUpperCase());
  const item = (href, ic, label) => `<a role="menuitem" href="${href}">${I(ICON[ic])}${label}</a>`;
  box.innerHTML = `<button type="button" class="avbtn" aria-haspopup="menu" aria-expanded="false" aria-controls="meMenu"><span class="av" aria-hidden="true">${ini}</span><span class="nm">${esc(name)}</span>${CARET}</button>
    <div class="menu" id="meMenu" role="menu" hidden>
      <header><span class="av" aria-hidden="true">${ini}</span><span><b>${esc(name)}</b><small>${esc(u.email)}</small>${u.mode === "demo" ? '<span class="demo">Demo · this browser only</span>' : ""}</span></header>
      ${item("/profile", "profile", "My profile")}${item("/profile#edit", "edit", "Edit profile")}${item("/profile#goals", "goals", "My goals")}
      ${item("/profile#settings", "settings", "Settings")}${item("/profile#privacy", "privacy", "Privacy &amp; data")}<hr>
      <button type="button" role="menuitem" class="out">${I(ICON.out)}Log out</button></div>`;
  const btn = box.querySelector(".avbtn"), menu = box.querySelector(".menu");
  const show = on => { menu.hidden = !on; btn.setAttribute("aria-expanded", on); if (on) menu.querySelector("a").focus(); };
  btn.onclick = () => show(menu.hidden);
  document.addEventListener("click", e => { if (!box.contains(e.target)) show(false); });
  box.addEventListener("keydown", e => {
    if (e.key === "Escape" && !menu.hidden) { show(false); btn.focus(); }
    if (["ArrowDown", "ArrowUp"].includes(e.key) && !menu.hidden) {
      const items = [...menu.querySelectorAll("[role=menuitem]")], i = items.indexOf(document.activeElement);
      items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length].focus(); e.preventDefault();
    }
  });
  menu.querySelectorAll("a").forEach(a => a.addEventListener("click", () => show(false)));
  box.querySelector(".out").onclick = async () => { await signOut(); location.href = "/login"; };
}


// ---------- site language: Hindi swaps every visible string, using the dictionary in /hi.js ----------
const lang = () => localStorage.getItem("fs_lang") === "hi" ? "hi" : "en";
// Dates for people: "2026-11-30" -> "30 Nov 2026", "2027-12" -> "December 2027" (Hindi month names in Hindi).
// Stored and sent dates stay ISO; only what is displayed changes.
const MON = {en: ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
  hi: ["जन॰", "फ़र॰", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अग॰", "सित॰", "अक्टू॰", "नव॰", "दिस॰"]};
const MONTH = {en: ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
  hi: ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]};
function fdate(d) {
  const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(String(d ?? "")); if (!m) return d ? String(d) : "—";
  return m[3] ? `${+m[3]} ${MON[lang()][m[2] - 1]} ${m[1]}` : `${MONTH[lang()][m[2] - 1]} ${m[1]}`;
}
const ORIG = new WeakMap(), ATTRS = ["placeholder", "aria-label", "title"];
let HI = null, hiP = null, origTitle = document.title;
const loadHI = () => hiP ||= new Promise(ok => {
  const s = document.createElement("script"); s.src = "/hi.js";
  s.onload = () => ok(HI = window.FS_HI || {}); s.onerror = () => ok(HI = {}); document.head.append(s);
});
// shortcut: exact-match strings plus a few number patterns; a new UI string needs a line in hi.js
function tr(t) {
  const k = t.trim().replace(/\s+/g, " "); if (!k || !/[A-Za-z]/.test(k)) return null;
  if (HI.strings[k]) return t.replace(t.trim(), HI.strings[k]);
  for (const [re, out] of HI.patterns) { const m = k.match(re); if (m) return t.replace(t.trim(), out.replace(/\$(\d)/g, (_, i) => HI.strings[m[i]] || m[i])); }
  return null;
}
const skip = el => !el || el.closest?.("textarea, script, style, [data-noi18n], .msg.me, .answer, [lang]:not(html)");
function translate(root = document.body) {
  if (lang() !== "hi" || !HI) return;
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  for (let n = root.nodeType === 3 ? root : w.nextNode(); n; n = w.nextNode()) {
    if (skip(n.parentElement)) continue;
    const t = tr(n.nodeValue); if (t != null && t !== n.nodeValue) { if (!ORIG.has(n)) ORIG.set(n, n.nodeValue); n.nodeValue = t; }
    if (root.nodeType === 3) break;
  }
  if (root.nodeType !== 1) return;
  [root, ...root.querySelectorAll("[placeholder], [aria-label], [title]")].forEach(el => ATTRS.forEach(a => {
    const v = el.getAttribute?.(a); if (!v || el.closest?.("[data-noi18n], .answer")) return;
    const t = tr(v); if (t != null && t !== v) { el.dataset["o" + a.replace("-", "")] ??= v; el.setAttribute(a, t); }
  }));
}
function untranslate() {
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = w.nextNode());) if (ORIG.has(n)) { n.nodeValue = ORIG.get(n); ORIG.delete(n); }
  document.querySelectorAll("[data-oplaceholder], [data-oarialabel], [data-otitle]").forEach(el => ATTRS.forEach(a => {
    const k = "o" + a.replace("-", ""); if (el.dataset[k]) { el.setAttribute(a, el.dataset[k]); delete el.dataset[k]; }
  }));
}
async function applyLang() {
  const hi = lang() === "hi";
  document.documentElement.lang = hi ? "hi" : "en";
  document.querySelectorAll("[data-lang]").forEach(b => b.setAttribute("aria-pressed", b.dataset.lang === lang()));
  if (!hi) { untranslate(); document.title = origTitle; document.documentElement.classList.remove("i18n-wait"); return; }
  await loadHI(); translate(); document.title = tr(origTitle) || origTitle;
  document.documentElement.classList.remove("i18n-wait");
}
async function setLang(l) {
  localStorage.setItem("fs_lang", l === "hi" ? "hi" : "en"); await applyLang();
  document.dispatchEvent(new CustomEvent("fs-lang"));   // pages redraw the sentences they build, in place: no reload, nothing lost
  if (await user().catch(() => null)) save({language: lang()}).catch(() => {});
}
// every English / हिन्दी switch on the site sets the site language (pages still read it for their answers)
document.addEventListener("click", e => { const b = e.target.closest?.("[data-lang]"); if (b) setLang(b.dataset.lang); }, true);
new MutationObserver(ms => { if (lang() !== "hi" || !HI) return;
  ms.forEach(m => m.type === "childList" ? m.addedNodes.forEach(n => translate(n)) : m.type === "characterData" ? translate(m.target) : translate1(m.target, m.attributeName)); })
  .observe(document.documentElement, {childList: true, subtree: true, characterData: true, attributes: true, attributeFilter: ATTRS});
function translate1(el, a) {   // an attribute the page changed after load
  const v = el.getAttribute(a), t = v && tr(v); const k = "o" + a.replace("-", "");
  if (t != null && t !== v && !el.closest("[data-noi18n], .answer")) { el.dataset[k] = v; el.setAttribute(a, t); }
}
if (lang() === "hi") { document.documentElement.classList.add("i18n-wait"); setTimeout(() => document.documentElement.classList.remove("i18n-wait"), 2000); }

window.FS = {user, mode, signInWithGoogle, signOut, load, save, deleteAccount, requireUser, snapshot, logGuard,
  goalEditor, goalIdeas, goalPicker, GOAL_CATALOGUE, goalMatches, ym, goalProblem, md, guardTrace, qualityPanel, esc, fdate, motionOn, setMotion, LOGO, lang, setLang, tr: t => (lang() === "hi" && HI && tr(t)) || t};
const side = document.querySelector("aside.side[data-page]");
if (side) drawShell(side);
applyLang();
// Say plainly whether AI explanations and the AI review are running on this server; never claim a review that didn't happen.
let cfgP = null;
async function aiNote() {
  const els = document.querySelectorAll(".ai-note"); if (!els.length) return;
  const c = await (cfgP ||= fetch("/api/config").then(r => r.ok ? r.json() : {}).catch(() => ({})));
  const T = (en, hi) => lang() === "hi" ? hi : en;
  const text = c.ai === true ? T("AI explanations are on: every draft is checked by the Guard's rules and its AI review before you see it.",
      "AI व्याख्या चालू है: हर मसौदा आपको दिखाने से पहले Guard के नियमों और उसकी AI समीक्षा से जाँचा जाता है।")
    : c.ai === false ? T("AI explanations are not switched on on this server yet, so answers use FinSight's fixed wording with the engine's numbers. The Guard's rules still check every answer; no AI review runs.",
      "इस सर्वर पर AI व्याख्या अभी चालू नहीं है, इसलिए जवाब इंजन के आँकड़ों के साथ FinSight के तय शब्दों में आते हैं। Guard के नियम फिर भी हर जवाब जाँचते हैं; कोई AI समीक्षा नहीं होती।") : "";
  els.forEach(el => { el.textContent = text; el.hidden = !text; });
}
aiNote(); document.addEventListener("fs-lang", aiNote);
})();
