/* FinSight account, shared by every page:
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
  LS.del("fs_demo_session"); sessionStorage.removeItem("fs_upload_profile");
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
function goalEditor(box, list = []) {
  const add = (g = {name: "", target_amount: "", target_date: ""}) => {
    if (box.children.length >= 8) return false;
    const row = document.createElement("div"); row.className = "goal";
    row.innerHTML = `<label>Goal<input class="gn" maxlength="60" value="${esc(g.name)}" placeholder="e.g. Down payment for a flat"></label>
      <label>Amount (₹)<input class="ga" inputmode="numeric" value="${esc(g.target_amount)}" placeholder="e.g. 300000"></label>
      <label>By<input class="gd" type="month" value="${esc(g.target_date)}"></label>
      <button type="button" class="x" aria-label="Remove goal">×</button>`;
    row.querySelector(".x").onclick = () => row.remove();
    box.append(row);
    return true;
  };
  box.innerHTML = ""; list.forEach(add);
  const read = () => [...box.querySelectorAll(".goal")].map(r => ({name: r.querySelector(".gn").value.trim(),
    target_amount: Number(r.querySelector(".ga").value.replace(/[,\s₹]/g, "")), target_date: r.querySelector(".gd").value}))
    .filter(g => g.name || g.target_amount || g.target_date);
  return {add, read};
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
    : f === "escalated" ? "This needs a SEBI-registered investment adviser; FinSight only explains your own numbers."
    : g.verdict === "skipped" ? "Some inputs were missing, so there was nothing to check." : "";
  const drafts = g.drafts ? `Explainer wrote ${g.drafts} draft${g.drafts > 1 ? "s" : ""}` : "No AI draft";
  return `<p class="trace"><b>Engine</b> calculated → <b>${drafts}</b> → <b>Compliance Guard</b> <span class="verdict ${esc(g.verdict)}">${esc(VERDICT[g.verdict] || g.verdict)}</span></p>`
    + (why ? `<p class="disclaimer" style="margin-top:4px">${esc(why)}</p>` : "")
    + (!["approve", "skipped"].includes(g.verdict) && g.reasons?.length ? `<p class="disclaimer" style="margin-top:4px">Guard's reasons: ${esc(g.reasons.join("; "))}</p>` : "");
}

// ---------- sidebar ----------
const I = p => `<svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const NAV = [
  ["intake", "/", "Upload Docs", I('<path d="M8 10.5V3M4.8 6.2 8 3l3.2 3.2M3 13h10"/>')],
  ["scenario", "/scenario", "Run What-Ifs", I('<path d="M3 4.5h4M10 4.5h3M3 11.5h7M13 11.5h0"/><circle cx="8.5" cy="4.5" r="1.5"/><circle cx="11.5" cy="11.5" r="1.5"/>')],
  ["analysis", "/analysis", "Get Analysis", I('<rect x="2.5" y="2.5" width="11" height="11" rx="2"/><path d="M5.5 10.5v-2M8 10.5v-5M10.5 10.5V7.5"/>')],
  ["safety", "/safety", "Advice &amp; Safety", I('<path d="M8 2.2 12.8 4v3.8c0 2.9-2 4.9-4.8 5.9-2.8-1-4.8-3-4.8-5.9V4z"/><path d="m6.2 8 1.3 1.3L10 6.8"/>')],
  ["profile", "/profile", "My Profile", I('<circle cx="8" cy="5.8" r="2.6"/><path d="M3 13.5c.9-2.4 2.8-3.7 5-3.7s4.1 1.3 5 3.7"/>')],
];
const LOGO = '<svg width="34" height="34" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" fill="#2563EB"/><circle cx="14" cy="14" r="7.5" fill="none" stroke="#fff" stroke-width="2.6"/><path d="M19.6 19.6 25 25" stroke="#fff" stroke-width="3" stroke-linecap="round"/><path d="M10 16.5l2.6-2.6 2 1.6 3.2-3.6" fill="none" stroke="#C7DDFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>';

async function drawSide(side) {
  const page = side.dataset.page;
  side.innerHTML = `<a class="brand" href="/">${LOGO}<span><b>FinSight</b><small>Financial Planning</small></span></a>
    <nav class="nav" aria-label="FinSight"><p class="navlabel">Your plan</p>${NAV.map(([k, href, label, icon]) =>
      `<a href="${href}"${k === page ? ' aria-current="page"' : ""}>${icon}${label}</a>`).join("")}</nav>
    <div class="promise"><b>${I('<rect x="3.5" y="7" width="9" height="6.5" rx="1.5"/><path d="M5.5 7V5.5a2.5 2.5 0 0 1 5 0V7"/>')} Privacy promise</b>Your statement is read once and never stored. FinSight never moves money.</div>
    <div class="acct" id="acct"></div>`;
  const box = side.querySelector("#acct");
  const u = await user().catch(() => null);
  if (!u) { box.innerHTML = '<a class="signin" href="/login">Log in or sign up</a>'; return; }
  const d = await load().catch(() => ({})) || {};
  const name = d.name || u.email.split("@")[0];
  box.innerHTML = `${u.mode === "demo" ? '<span class="demo">Demo account · this browser only</span>' : ""}
    <a class="who" href="/profile"><span class="av" aria-hidden="true">${esc(name[0].toUpperCase())}</span><span><b>${esc(name)}</b><small>${esc(u.email)}</small></span></a>
    <button type="button" class="link out">Sign out</button>`;
  box.querySelector(".out").onclick = async () => { await signOut(); location.href = "/login"; };
}

window.FS = {user, mode, signUp, signIn, signInWithGoogle, resetPassword, signOut, load, save, deleteAccount, requireUser, snapshot, logGuard, goalEditor, goalProblem, md, guardTrace, esc};
const side = document.querySelector("aside.side[data-page]");
if (side) drawSide(side);
})();
