/* Finora account, shared by every page:
   - sign up / log in with Supabase Auth when the server has SUPABASE_URL + SUPABASE_ANON_KEY (see /api/config),
     otherwise a clearly labelled demo mode that keeps everything in this browser only;
   - the saved profile (about you, goals, latest confirmed snapshot) in the `profiles` table, one row per user;
   - the sidebar, drawn into <aside class="side" data-page="...">. */
(() => {
const SB_CDN = "https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.120.1/+esm";
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const LS = {get: k => { try { return JSON.parse(localStorage.getItem(k) || "null"); } catch { return null; } },
  set: (k, v) => localStorage.setItem(k, JSON.stringify(v)), del: k => localStorage.removeItem(k)};

let sbP = null;
const sb = () => sbP ||= fetch("/api/config").then(r => r.ok ? r.json() : {}).catch(() => ({}))
  .then(async c => c.supabase_url && c.supabase_anon_key
    ? (await import(SB_CDN)).createClient(c.supabase_url, c.supabase_anon_key) : null);

async function hash(s) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s));
  return [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
}

async function user() {
  const c = await sb();
  if (c) { const {data} = await c.auth.getSession(); const u = data.session?.user; return u ? {id: u.id, email: u.email, mode: "cloud"} : null; }
  const d = LS.get("fs_demo_session");
  return d ? {id: "demo", email: d.email, mode: "demo"} : null;
}
const mode = async () => (await sb()) ? "cloud" : "demo";

async function signUp(email, password) {
  const c = await sb();
  if (c) {
    const {data, error} = await c.auth.signUp({email, password, options: {emailRedirectTo: location.origin + "/setup"}});
    if (error) throw error;
    return {confirm: !data.session};   // Supabase may ask the user to confirm their email first
  }
  const users = LS.get("fs_demo_users") || {};
  if (users[email]) throw new Error("This browser already has a demo account with that email. Log in instead.");
  users[email] = await hash(email + ":" + password);
  LS.set("fs_demo_users", users); LS.set("fs_demo_session", {email});
  return {confirm: false};
}

async function signInWithGoogle(next = "/") {
  const c = await sb();
  if (!c) throw new Error("Google sign-in is unavailable while the site is in demo mode. Check the Supabase connection.");
  const safeNext = typeof next === "string" && next.startsWith("/") && !next.startsWith("//") ? next : "/";
  // Always return OAuth to the public production site, even if sign-in was started from localhost.
  const redirectTo = `https://finsight-intake-scenario.vercel.app/login?next=${encodeURIComponent(safeNext)}`;
  const {error} = await c.auth.signInWithOAuth({provider: "google", options: {redirectTo}});
  if (error) throw error;
}

async function signIn(email, password) {
  const c = await sb();
  if (c) { const {error} = await c.auth.signInWithPassword({email, password}); if (error) throw error; return; }
  const users = LS.get("fs_demo_users") || {};
  if (!users[email] || users[email] !== await hash(email + ":" + password)) throw new Error("Wrong email or password.");
  LS.set("fs_demo_session", {email});
}

async function resetPassword(email) {
  const c = await sb();
  if (!c) throw new Error("Password reset needs real accounts. In demo mode, create a new account instead.");
  const {error} = await c.auth.resetPasswordForEmail(email, {redirectTo: location.origin + "/profile"});
  if (error) throw error;
}

async function signOut() {
  const c = await sb();
  if (c) await c.auth.signOut();
  LS.del("fs_demo_session"); sessionStorage.removeItem("fs_upload_profile"); sessionStorage.removeItem("fs_upload_lines");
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
    const users = LS.get("fs_demo_users") || {}; delete users[u.email]; LS.set("fs_demo_users", users);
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
  const up = JSON.parse(sessionStorage.getItem("fs_upload_profile") || "null");
  if (up) return {profile: up, source: "upload"};
  const d = await load().catch(() => null);
  return d?.snapshot ? {profile: d.snapshot, source: "saved", at: d.snapshot_at} : null;
}

// Every Compliance Guard verdict this browser has seen, for the Advice & Safety page. Local only.
function logGuard(question, guard, fallback) {
  if (!guard?.verdict) return;
  const log = LS.get("fs_guard_log") || [];
  log.unshift({at: new Date().toISOString(), question: String(question).slice(0, 200), verdict: guard.verdict,
    reasons: (guard.reasons || []).slice(0, 3), drafts: guard.drafts || 0, fallback: fallback || null});
  LS.set("fs_guard_log", log.slice(0, 20));
}

// Goal rows (name, amount, month), used by setup and My Profile. read() returns the filled-in rows.
// The editor works as soon as the page loads; pages fill it in with set() once the account has loaded.
function goalEditor(box, list = [], onChange = () => {}) {
  const add = (g = {name: "", target_amount: "", target_date: ""}, focus) => {
    if (box.children.length >= 8) return false;
    const row = document.createElement("div"); row.className = "goal";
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
  const read = () => [...box.querySelectorAll(".goal")].map(r => ({name: r.querySelector(".gn").value.trim(),
    target_amount: Number(r.querySelector(".ga").value.replace(/[,\s₹]/g, "")), target_date: r.querySelector(".gd").value}))
    .filter(g => g.name || g.target_amount || g.target_date);
  set(list);
  return {add, read, set, names, remove};
}
// Goal ideas as toggle chips: pressed = on your list. Click to add (cursor lands on the amount) or remove.
const IDEAS = [["Emergency fund", 2], ["Down payment for a flat", 5], ["Wedding", 3], ["Car", 3], ["Higher studies", 2], ["Travel", 1], ["Retirement", 25]];
const ym = years => { const d = new Date(); d.setFullYear(d.getFullYear() + years); return d.toISOString().slice(0, 7); };
function goalIdeas(chips, box, list, say = () => {}) {
  let ed;
  const sync = () => chips.querySelectorAll(".chip").forEach(c => c.setAttribute("aria-pressed", !!ed && ed.names().includes(c.dataset.n.toLowerCase())));
  chips.innerHTML = IDEAS.map(([n, y]) => `<button type="button" class="chip" data-n="${esc(n)}" data-y="${y}" aria-pressed="false">${esc(n)}</button>`).join("");
  ed = goalEditor(box, list, sync);
  chips.onclick = e => {
    const c = e.target.closest(".chip"); if (!c) return;
    if (ed.names().includes(c.dataset.n.toLowerCase())) return ed.remove(c.dataset.n);
    ed.add({name: c.dataset.n, target_amount: "", target_date: ym(Number(c.dataset.y))}, ".ga") || say("You can have up to 8 goals.");
  };
  sync();
  return ed;
}
function goalProblem(goals) {
  const now = new Date().toISOString().slice(0, 7);
  if (!goals.length) return "Add at least one goal.";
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
  const lines = esc(text).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").split("\n");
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
const VERDICT = {approve: "Approved", reject: "Rejected", escalate: "Referred to an adviser", skipped: "Not run"};
function guardTrace(out) {
  const g = out.guard; if (!g) return "";
  const f = out.fallback || "";
  const why = f.startsWith("claude_unavailable") ? "The AI is unavailable right now, so you see fixed wording with the engine's numbers."
    : f === "guard_rejected" ? "The guard rejected the AI drafts, so you see fixed wording with the engine's numbers."
    : f === "escalated" ? "This needs a SEBI-registered investment adviser; Finora only explains your own numbers."
    : g.verdict === "skipped" ? "Some inputs were missing, so there was nothing to check." : "";
  const drafts = g.drafts ? `Explainer wrote ${g.drafts} draft${g.drafts > 1 ? "s" : ""}` : "No AI draft";
  return `<p class="trace"><b>Engine</b> calculated → <b>${drafts}</b> → <b>Compliance Guard</b> <span class="verdict ${esc(g.verdict)}">${esc(VERDICT[g.verdict] || g.verdict)}</span></p>`
    + (why ? `<p class="disclaimer" style="margin-top:4px">${esc(why)}</p>` : "")
    + (!["approve", "skipped"].includes(g.verdict) && g.reasons?.length ? `<p class="disclaimer" style="margin-top:4px">Guard's reasons: ${esc(g.reasons.join("; "))}</p>` : "");
}

// Change the password of the signed-in account.
async function changePassword(pw) {
  if (String(pw).length < 8) throw new Error("Passwords are at least 8 characters.");
  const u = await user(); if (!u) throw new Error("Log in first.");
  if (u.mode === "cloud") { const {error} = await (await sb()).auth.updateUser({password: pw}); if (error) throw error; return; }
  const users = LS.get("fs_demo_users") || {}; users[u.email] = await hash(u.email + ":" + pw); LS.set("fs_demo_users", users);
}

// Category names, same as the Intake agent's (intake/config.py LABELS).
const LABELS = {salary: "Salary", other_income: "Other income", refund: "Refunds & reversals", rent: "Rent", emi: "EMIs & loans",
  family: "Money sent home", sip: "SIP", credit_card_bill: "Credit card bill", investment: "Savings & investments",
  food_delivery: "Food delivery", groceries: "Groceries", dining: "Eating out", shopping: "Shopping", transport: "Travel", fuel: "Fuel",
  bills_utilities: "Bills & utilities", subscriptions: "Subscriptions", health: "Health", education: "Education",
  cash_withdrawal: "Cash withdrawals", other: "Other"};
const SPEND = ["food_delivery", "groceries", "dining", "shopping", "transport", "fuel", "bills_utilities", "subscriptions", "health", "education", "cash_withdrawal", "other"];

// Confirmed lines -> monthly totals, saved with the snapshot so Analytics can show trends (totals only, never the lines).
// Same buckets as the snapshot (intake/snapshot.py): refunds are left out; SIP and investments are savings, not spending.
function history(lines) {
  const m = {}, r0 = n => Math.round(n);
  for (const l of lines || []) {
    const c = l.category, a = Math.abs(Number(l.amount) || 0), k = String(l.date || "").slice(0, 7);
    if (c === "refund" || !/^\d{4}-\d{2}$/.test(k)) continue;
    const r = m[k] ||= {month: k, income: 0, outflow: 0, saved: 0, by: {}};
    if (c === "salary" || c === "other_income") r.income += a;
    else if (c === "sip" || c === "investment") r.saved += a;
    else { r.outflow += a; r.by[c] = (r.by[c] || 0) + a; }
  }
  return Object.values(m).sort((a, b) => a.month < b.month ? -1 : 1)
    .map(r => ({month: r.month, income: r0(r.income), outflow: r0(r.outflow), saved: r0(r.saved), by: Object.fromEntries(Object.entries(r.by).map(([k, v]) => [k, r0(v)]))}));
}

// Budgets ({category: monthly limit}) against the snapshot's monthly average spend. 80% used = warn, 100% = over.
function budgetStatus(budgets, spent) {
  return Object.entries(budgets || {}).filter(([, v]) => v > 0).map(([cat, limit]) => {
    const s = Number(spent?.[cat]) || 0, pct = Math.round(s / limit * 100);
    return {cat, limit, spent: s, left: limit - s, pct, level: pct >= 100 ? "over" : pct >= 80 ? "warn" : "ok"};
  });
}

// Motion on/off (Settings in My Profile). The system's "reduce motion" setting always wins in CSS.
const motionOn = () => localStorage.getItem("fs_motion") !== "off";
function setMotion(on) { localStorage.setItem("fs_motion", on ? "on" : "off"); document.documentElement.classList.toggle("calm", !on); }

// ---------- app shell: Sidebar, TopNavigation, NotificationPanel, ProfileMenu ----------
// Icons are Lucide (ISC licence, lucide.dev), inlined so the app needs no icon package or CDN.
const LUCIDE = {
"layout-dashboard": "<rect width=\"7\" height=\"9\" x=\"3\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"5\" x=\"14\" y=\"3\" rx=\"1\"/><rect width=\"7\" height=\"9\" x=\"14\" y=\"12\" rx=\"1\"/><rect width=\"7\" height=\"5\" x=\"3\" y=\"16\" rx=\"1\"/>",
"landmark": "<path d=\"M10 18v-7\"/><path d=\"M11.119 2.205a2 2 0 0 1 1.762 0l7.84 3.846A.5.5 0 0 1 20.5 7h-17a.5.5 0 0 1-.22-.949z\"/><path d=\"M14 18v-7\"/><path d=\"M18 18v-7\"/><path d=\"M3 22h18\"/><path d=\"M6 18v-7\"/>",
"arrow-left-right": "<path d=\"M8 3 4 7l4 4\"/><path d=\"M4 7h16\"/><path d=\"m16 21 4-4-4-4\"/><path d=\"M20 17H4\"/>",
"chart-column": "<path d=\"M3 3v16a2 2 0 0 0 2 2h16\"/><path d=\"M18 17V9\"/><path d=\"M13 17V5\"/><path d=\"M8 17v-3\"/>",
"wallet": "<path d=\"M19 7V4a1 1 0 0 0-1-1H5a2 2 0 0 0 0 4h15a1 1 0 0 1 1 1v4h-3a2 2 0 0 0 0 4h3a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1\"/><path d=\"M3 5v14a2 2 0 0 0 2 2h15a1 1 0 0 0 1-1v-4\"/>",
"target": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><circle cx=\"12\" cy=\"12\" r=\"6\"/><circle cx=\"12\" cy=\"12\" r=\"2\"/>",
"file-text": "<path d=\"M6 22a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h8a2.4 2.4 0 0 1 1.704.706l3.588 3.588A2.4 2.4 0 0 1 20 8v12a2 2 0 0 1-2 2z\"/><path d=\"M14 2v5a1 1 0 0 0 1 1h5\"/><path d=\"M10 9H8\"/><path d=\"M16 13H8\"/><path d=\"M16 17H8\"/>",
"settings": "<path d=\"M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>",
"user": "<path d=\"M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2\"/><circle cx=\"12\" cy=\"7\" r=\"4\"/>",
"upload": "<path d=\"M12 3v12\"/><path d=\"m17 8-5-5-5 5\"/><path d=\"M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4\"/>",
"sparkles": "<path d=\"M11.017 2.814a1 1 0 0 1 1.966 0l1.051 5.558a2 2 0 0 0 1.594 1.594l5.558 1.051a1 1 0 0 1 0 1.966l-5.558 1.051a2 2 0 0 0-1.594 1.594l-1.051 5.558a1 1 0 0 1-1.966 0l-1.051-5.558a2 2 0 0 0-1.594-1.594l-5.558-1.051a1 1 0 0 1 0-1.966l5.558-1.051a2 2 0 0 0 1.594-1.594z\"/><path d=\"M20 2v4\"/><path d=\"M22 4h-4\"/><circle cx=\"4\" cy=\"20\" r=\"2\"/>",
"shield-check": "<path d=\"M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z\"/><path d=\"m9 12 2 2 4-4\"/>",
"trending-up": "<path d=\"M16 7h6v6\"/><path d=\"m22 7-8.5 8.5-5-5L2 17\"/>",
"trending-down": "<path d=\"M16 17h6v-6\"/><path d=\"m22 17-8.5-8.5-5 5L2 7\"/>",
"piggy-bank": "<path d=\"M11 17h3v2a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1v-3a3.16 3.16 0 0 0 2-2h1a1 1 0 0 0 1-1v-2a1 1 0 0 0-1-1h-1a5 5 0 0 0-2-4V3a4 4 0 0 0-3.2 1.6l-.3.4H11a6 6 0 0 0-6 6v1a5 5 0 0 0 2 4v3a1 1 0 0 0 1 1h2a1 1 0 0 0 1-1z\"/><path d=\"M16 10h.01\"/><path d=\"M2 8v1a2 2 0 0 0 2 2h1\"/>",
"search": "<path d=\"m21 21-4.34-4.34\"/><circle cx=\"11\" cy=\"11\" r=\"8\"/>",
"bell": "<path d=\"M10.268 21a2 2 0 0 0 3.464 0\"/><path d=\"M3.262 15.326A1 1 0 0 0 4 17h16a1 1 0 0 0 .74-1.673C19.41 13.956 18 12.499 18 8A6 6 0 0 0 6 8c0 4.499-1.411 5.956-2.738 7.326\"/>",
"menu": "<path d=\"M4 5h16\"/><path d=\"M4 12h16\"/><path d=\"M4 19h16\"/>",
"x": "<path d=\"M18 6 6 18\"/><path d=\"m6 6 12 12\"/>",
"chevron-down": "<path d=\"m6 9 6 6 6-6\"/>",
"log-out": "<path d=\"m16 17 5-5-5-5\"/><path d=\"M21 12H9\"/><path d=\"M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4\"/>",
"lock": "<rect width=\"18\" height=\"11\" x=\"3\" y=\"11\" rx=\"2\" ry=\"2\"/><path d=\"M7 11V7a5 5 0 0 1 10 0v4\"/>",
"circle-alert": "<circle cx=\"12\" cy=\"12\" r=\"10\"/><line x1=\"12\" x2=\"12\" y1=\"8\" y2=\"12\"/><line x1=\"12\" x2=\"12.01\" y1=\"16\" y2=\"16\"/>",
"triangle-alert": "<path d=\"m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3\"/><path d=\"M12 9v4\"/><path d=\"M12 17h.01\"/>",
"arrow-up-right": "<path d=\"M7 7h10v10\"/><path d=\"M7 17 17 7\"/>",
"arrow-down-left": "<path d=\"M17 7 7 17\"/><path d=\"M17 17H7V7\"/>",
"calendar": "<path d=\"M8 2v3\"/><path d=\"M16 2v3\"/><rect x=\"3\" y=\"3\" width=\"18\" height=\"18\" rx=\"2\"/><path d=\"M3 9h18\"/>",
"eye": "<path d=\"M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0\"/><circle cx=\"12\" cy=\"12\" r=\"3\"/>",
"printer": "<path d=\"M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2\"/><path d=\"M6 9V3a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6\"/><rect x=\"6\" y=\"14\" width=\"12\" height=\"8\" rx=\"1\"/>",
"pencil": "<path d=\"M21.174 6.812a1 1 0 0 0-3.986-3.987L3.842 16.174a2 2 0 0 0-.5.83l-1.321 4.352a.5.5 0 0 0 .623.622l4.353-1.32a2 2 0 0 0 .83-.497z\"/><path d=\"m15 5 4 4\"/>",
"inbox": "<polyline points=\"22 12 16 12 14 15 10 15 8 12 2 12\"/><path d=\"M5.45 5.11 2 12v6a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2v-6l-3.45-6.89A2 2 0 0 0 16.76 4H7.24a2 2 0 0 0-1.79 1.11\"/>",
"coins": "<path d=\"M13.744 17.736a6 6 0 1 1-7.48-7.48\"/><path d=\"M15 6h1v4\"/><path d=\"m6.134 14.768.866-.5 2 3.464\"/><circle cx=\"16\" cy=\"8\" r=\"6\"/>",
"chart-pie": "<path d=\"M21 12c.552 0 1.005-.449.95-.998a10 10 0 0 0-8.953-8.951c-.55-.055-.998.398-.998.95v8a1 1 0 0 0 1 1z\"/><path d=\"M21.21 15.89A10 10 0 1 1 8 2.83\"/>",
"lightbulb": "<path d=\"M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5\"/><path d=\"M9 18h6\"/><path d=\"M10 22h4\"/>"
};
const I = (name, s = 18) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${LUCIDE[name] || ""}</svg>`;
// [page key, href, label, Lucide icon]. Groups give the sidebar its structure.
const NAV = [
  ["Overview", [["dashboard", "/dashboard", "Dashboard", "layout-dashboard"], ["analysis", "/analysis", "Financial overview", "landmark"],
    ["transactions", "/transactions", "Transactions", "arrow-left-right"], ["analytics", "/analytics", "Analytics", "chart-column"]]],
  ["Planning", [["budgets", "/budgets", "Budgets", "wallet"], ["goals", "/goals", "Goals", "target"],
    ["reports", "/reports", "Reports", "file-text"], ["scenario", "/scenario", "What-ifs", "sparkles"]]],
  ["Your data", [["intake", "/", "Upload statement", "upload"], ["safety", "/safety", "Advice &amp; safety", "shield-check"]]],
  ["Account", [["settings", "/profile#settings", "Settings", "settings"], ["profile", "/profile", "My profile", "user"]]],
];
const TITLES = {dashboard: "Dashboard", analysis: "Financial overview", transactions: "Transactions", analytics: "Analytics", budgets: "Budgets",
  goals: "Goals", reports: "Reports", scenario: "What-ifs", intake: "Upload statement", safety: "Advice & safety", profile: "My profile", login: "Welcome"};
const TAGLINE = "Your finances. In perspective.";
let logoN = 0;
const LOGO = (s = 36, id = "lg" + logoN++) => `<svg width="${s}" height="${s}" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#271526"/><stop offset=".5" stop-color="#55263F"/><stop offset="1" stop-color="#9C465E"/></linearGradient></defs><rect width="32" height="32" rx="9" fill="url(#${id})"/><rect x=".5" y=".5" width="31" height="31" rx="8.5" fill="none" stroke="#E8D2A2" stroke-opacity=".35"/><path d="M11.5 23.5V8.5h10M11.5 16h7.5" fill="none" stroke="#E8D2A2" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"/><circle cx="22.5" cy="22" r="2.1" fill="#B18A49"/></svg>`;
const BRAND = s => `${LOGO(s)}<span><b>FINORA</b><small>${TAGLINE}</small></span>`;

function drawShell(side) {
  const page = side.dataset.page, main = document.querySelector(".main");
  document.documentElement.classList.toggle("calm", !motionOn());
  document.body.insertAdjacentHTML("afterbegin", '<div class="flow" aria-hidden="true"></div><div class="scrim" id="scrim"></div>');
  side.id = "drawer"; side.setAttribute("aria-label", "Finora menu");
  side.innerHTML = `<div class="head"><a class="brand" href="/dashboard">${BRAND(34)}</a>
      <button type="button" class="close" aria-label="Close menu">${I("x")}</button></div>
    <nav class="nav" aria-label="Finora">${NAV.map(([group, items]) => `<p class="navlabel">${group}</p>` + items.map(([k, href, label, ic]) =>
      `<a href="${href}"${k === page ? ' aria-current="page"' : ""}>${I(ic)}<span>${label}</span></a>`).join("")).join("")}</nav>
    <div class="promise"><b>${I("lock", 14)} Privacy promise</b>Your statement is read once and never stored. Finora never moves money.</div>`;
  main.insertAdjacentHTML("afterbegin", `<div class="topbar">
    <button type="button" class="burger" aria-label="Open menu" aria-controls="drawer" aria-expanded="false">${I("menu")}</button>
    <a class="brand" href="/dashboard">${LOGO(32)}<span><b>FINORA</b></span></a>
    <span class="crumb">${esc(TITLES[page] || "")}<small>· ${TAGLINE}</small></span>
    <span class="sp"></span><div class="bell" id="bell"></div><div class="me" id="me"></div></div>`);

  // drawer (tablet and phone; on desktop the sidebar is always shown)
  const burger = main.querySelector(".burger"), scrim = document.getElementById("scrim");
  const open = on => {
    side.classList.toggle("open", on); scrim.classList.toggle("on", on); burger.setAttribute("aria-expanded", on);
    if (on) side.querySelector(".nav a").focus(); else burger.focus();
  };
  burger.onclick = () => open(true);
  scrim.onclick = side.querySelector(".close").onclick = () => open(false);
  document.addEventListener("keydown", e => { if (e.key === "Escape" && side.classList.contains("open")) open(false); });

  // gentle entrance for cards (also cards added later, like chat results)
  if (motionOn() && !matchMedia("(prefers-reduced-motion: reduce)").matches && "IntersectionObserver" in window) {
    document.body.classList.add("anim");
    const io = new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting) { e.target.classList.add("shown"); io.unobserve(e.target); } }), {threshold: .05});
    let n = 0;
    const watch = el => { if (el.classList.contains("rv")) return; el.classList.add("rv"); el.style.transitionDelay = `${Math.min(n++, 6) * 50}ms`; io.observe(el); };
    document.querySelectorAll(".content .card, .content .ask").forEach(watch);
    setTimeout(() => { n = 0; document.querySelectorAll(".rv").forEach(el => el.style.transitionDelay = ""); }, 1000);
    new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(x => x.nodeType === 1 && x.matches?.(".content .card") && watch(x))))
      .observe(document.querySelector(".content") || document.body, {childList: true, subtree: true});
  }

  drawMe(document.getElementById("me"), document.getElementById("bell"));
}

// A small dropdown: button + panel, closes on outside click and Escape, arrow keys move between items.
function dropdown(box, btn, menu) {
  const show = on => { menu.hidden = !on; btn.setAttribute("aria-expanded", on); if (on) menu.querySelector("a,button")?.focus(); };
  btn.onclick = () => show(menu.hidden);
  document.addEventListener("click", e => { if (!box.contains(e.target)) show(false); });
  box.addEventListener("keydown", e => {
    if (e.key === "Escape" && !menu.hidden) { show(false); btn.focus(); }
    if (["ArrowDown", "ArrowUp"].includes(e.key) && !menu.hidden) {
      const items = [...menu.querySelectorAll("[role=menuitem]")], i = items.indexOf(document.activeElement);
      if (items.length) { items[(i + (e.key === "ArrowDown" ? 1 : -1) + items.length) % items.length].focus(); e.preventDefault(); }
    }
  });
  menu.querySelectorAll("a").forEach(a => a.addEventListener("click", () => show(false)));
}

// NotificationPanel: built only from the account's own data (snapshot age and flags, budget alerts).
function notices(d) {
  const out = [];
  if (!d.snapshot) out.push(["upload", "No snapshot yet", 'Upload a statement to see your dashboard. <a href="/">Upload</a>']);
  else {
    const days = d.snapshot_at ? Math.floor((Date.now() - new Date(d.snapshot_at)) / 864e5) : null;
    if (days !== null && days > 35) out.push(["calendar", "Snapshot is " + days + " days old", 'Upload a newer statement to refresh it. <a href="/">Upload</a>']);
    if (d.snapshot.flags?.includes("balance_mismatch")) out.push(["triangle-alert", "Statement may be incomplete", "A page seemed to be missing, so some numbers may be low."]);
    for (const b of budgetStatus(d.budgets, d.snapshot.spending?.by_category)) {
      if (b.level === "over") out.push(["circle-alert", `${LABELS[b.cat] || b.cat}: over budget`, `About ₹${Math.round(b.spent - b.limit).toLocaleString("en-IN")} a month over. <a href="/budgets">Budgets</a>`]);
      else if (b.level === "warn") out.push(["triangle-alert", `${LABELS[b.cat] || b.cat}: ${b.pct}% used`, 'Close to its monthly limit. <a href="/budgets">Budgets</a>']);
    }
  }
  return out;
}

async function drawMe(box, bellBox) {
  const u = await user().catch(() => null);
  if (!u) { box.innerHTML = `<a class="ghost" href="/login">Log in</a> <a class="cta" href="/login?mode=signup">Sign up</a>`; box.style.display = "flex"; return; }
  const d = await load().catch(() => ({})) || {};
  const name = d.name || u.email.split("@")[0], ini = esc(name[0].toUpperCase());

  const list = notices(d);
  bellBox.innerHTML = `<button type="button" class="iconbtn" aria-haspopup="true" aria-expanded="false" aria-controls="bellMenu" aria-label="Notifications${list.length ? ` (${list.length})` : ""}">${I("bell")}${list.length ? '<span class="dot"></span>' : ""}</button>
    <div class="menu" id="bellMenu" hidden><header><span><b>Notifications</b><small>From your own numbers</small></span></header>
    ${list.length ? list.map(([ic, t, body]) => `<div class="note-i">${I(ic, 16)}<span><b>${esc(t)}</b>${body}</span></div>`).join("") : `<div class="note-i">${I("inbox", 16)}<span><b>You're all caught up</b>Nothing needs your attention.</span></div>`}</div>`;
  dropdown(bellBox, bellBox.querySelector(".iconbtn"), bellBox.querySelector(".menu"));

  const item = (href, ic, label) => `<a role="menuitem" href="${href}">${I(ic, 16)}${label}</a>`;
  box.innerHTML = `<button type="button" class="avbtn" aria-haspopup="menu" aria-expanded="false" aria-controls="meMenu"><span class="av" aria-hidden="true">${ini}</span><span class="nm">${esc(name)}</span>${I("chevron-down", 14)}</button>
    <div class="menu" id="meMenu" role="menu" hidden>
      <header><span class="av" aria-hidden="true">${ini}</span><span><b>${esc(name)}</b><small>${esc(u.email)}</small>${u.mode === "demo" ? '<span class="demo">Demo · this browser only</span>' : ""}</span></header>
      ${item("/profile", "user", "My profile")}${item("/profile#edit", "pencil", "Edit profile")}${item("/goals", "target", "My goals")}
      ${item("/profile#settings", "settings", "Settings")}${item("/profile#privacy", "lock", "Privacy &amp; data")}<hr>
      <button type="button" role="menuitem" class="out">${I("log-out", 16)}Log out</button></div>`;
  dropdown(box, box.querySelector(".avbtn"), box.querySelector(".menu"));
  box.querySelector(".out").onclick = async () => { await signOut(); location.href = "/login"; };
}

window.FS = {user, mode, signUp, signIn, signInWithGoogle, resetPassword, signOut, load, save, deleteAccount, requireUser, snapshot, logGuard,
  goalEditor, goalIdeas, ym, goalProblem, md, guardTrace, esc, changePassword, motionOn, setMotion, LOGO, I, LABELS, SPEND, history, budgetStatus, TAGLINE};
const side = document.querySelector("aside.side[data-page]");
if (side) drawShell(side);
})();
