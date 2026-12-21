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
    : f === "escalated" ? "This needs a SEBI-registered investment adviser; FinSight only explains your own numbers."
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

// Motion on/off (Settings in My Profile). The system's "reduce motion" setting always wins in CSS.
const motionOn = () => localStorage.getItem("fs_motion") !== "off";
function setMotion(on) { localStorage.setItem("fs_motion", on ? "on" : "off"); document.documentElement.classList.toggle("calm", !on); }

// ---------- app shell: top bar, hamburger drawer, profile menu, hero decoration, motion ----------
const I = (p, s = 16) => `<svg width="${s}" height="${s}" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const ICON = {
  intake: '<path d="M8 10.5V3M4.8 6.2 8 3l3.2 3.2M3 13h10"/>',
  scenario: '<path d="M3 4.5h4M10 4.5h3M3 11.5h7M13 11.5h0"/><circle cx="8.5" cy="4.5" r="1.5"/><circle cx="11.5" cy="11.5" r="1.5"/>',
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
  ["intake", "/", "Upload Docs", "Read your statement"],
  ["scenario", "/scenario", "Run What-Ifs", "Chat about a change"],
  ["analysis", "/analysis", "Get Analysis", "Your month, explained"],
  ["safety", "/safety", "Advice &amp; Safety", "What we will and won't say"],
  ["profile", "/profile", "My Profile", "Goals, settings, data"],
];
let logoN = 0;
const LOGO = (s = 36, id = "lg" + logoN++) => `<svg width="${s}" height="${s}" viewBox="0 0 32 32" aria-hidden="true"><defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#1D4ED8"/><stop offset="1" stop-color="#4F8BFF"/></linearGradient></defs><rect width="32" height="32" rx="9" fill="url(#${id})"/><circle cx="14" cy="14" r="7.5" fill="none" stroke="#fff" stroke-width="2.6"/><path d="M19.6 19.6 25 25" stroke="#fff" stroke-width="3" stroke-linecap="round"/><path d="M10 16.5l2.6-2.6 2 1.6 3.2-3.6" fill="none" stroke="#C7DDFF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const CARET = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="m3 4.5 3 3 3-3"/></svg>';

function drawShell(side) {
  const page = side.dataset.page, main = document.querySelector(".main"), here = NAV.find(n => n[0] === page);
  document.documentElement.classList.toggle("calm", !motionOn());
  document.body.insertAdjacentHTML("afterbegin", '<div class="flow" aria-hidden="true"><i></i><i></i><i></i><i></i></div><div class="scrim" id="scrim"></div>');
  side.id = "drawer"; side.setAttribute("aria-label", "FinSight menu");
  side.innerHTML = `<div class="head"><a class="brand" href="/">${LOGO()}<span><b>FinSight</b><small>Financial Planning</small></span></a>
      <button type="button" class="close" aria-label="Close menu">×</button></div>
    <nav class="nav" aria-label="FinSight"><p class="navlabel">Your plan</p>${NAV.map(([k, href, label, sub], i) =>
      `<a href="${href}"${k === page ? ' aria-current="page"' : ""}><span class="ic">${I(ICON[k], 17)}</span><span><b>${label}</b><small>${sub}</small></span><span class="no">0${i + 1}</span></a>`).join("")}</nav>
    <div class="promise"><b>${I(ICON.privacy)} Privacy promise</b>Your statement is read once and never stored. FinSight never moves money.</div>`;
  main.insertAdjacentHTML("afterbegin", `<div class="topbar">
    <button type="button" class="burger" aria-label="Open menu" aria-controls="drawer" aria-expanded="false"><span></span></button>
    <a class="brand" href="/">${LOGO(32)}<span><b>FinSight</b><small>Financial Planning</small></span></a>
    ${here ? `<span class="crumb">${I(ICON[page])}<b>${here[2]}</b></span>` : ""}
    <span class="sp"></span><div class="me" id="me"></div></div>`);

  // drawer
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

window.FS = {user, mode, signUp, signIn, signInWithGoogle, resetPassword, signOut, load, save, deleteAccount, requireUser, snapshot, logGuard,
  goalEditor, goalIdeas, ym, goalProblem, md, guardTrace, esc, changePassword, motionOn, setMotion, LOGO};
const side = document.querySelector("aside.side[data-page]");
if (side) drawShell(side);
})();
