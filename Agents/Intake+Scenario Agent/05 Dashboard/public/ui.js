/* Finora UI components for the dashboard pages (served at /ui.js). Plain functions that return HTML or draw into an element,
   in the same no-build style as account.js. Every number shown comes from the caller; nothing here invents data.
   StatCard, FinancialChart (bars, lines, cash flow, donut, ranked bars), TransactionTable, BudgetCard, GoalCard,
   AnalyticsPanel, DashboardHeader, and the empty / loading / error states. Sidebar, TopNavigation, NotificationPanel
   and ProfileMenu live in account.js because every page shares them. */
(() => {
const {esc, I, LABELS} = window.FS;

// Chart colours: four brand hues in a fixed order, checked for colour-blind separation; a fifth "Other" is neutral grey.
const CAT = ["#873F58", "#B18A49", "#55263F", "#C66B7B"], OTHER = "#A69AA1";
const SERIES = {income: "#B18A49", outflow: "#873F58", saved: "#55263F"};

const money = (n, sign) => (n < 0 ? "−" : sign && n > 0 ? "+" : "") + "₹" + Math.abs(Math.round(n || 0)).toLocaleString("en-IN");
const compact = n => {
  const a = Math.abs(n), s = n < 0 ? "−" : "";
  return s + "₹" + (a >= 1e7 ? +(a / 1e7).toFixed(1) + "Cr" : a >= 1e5 ? +(a / 1e5).toFixed(1) + "L" : a >= 1e3 ? +(a / 1e3).toFixed(a >= 1e4 ? 0 : 1) + "k" : Math.round(a));
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const month = ym => ym ? `${MONTHS[+ym.slice(5, 7) - 1]} ${ym.slice(0, 4)}` : "";
const monthShort = ym => `${MONTHS[+ym.slice(5, 7) - 1]} ’${ym.slice(2, 4)}`;
const date = d => { const x = new Date(d + "T00:00:00"); return isNaN(x) ? esc(d) : x.toLocaleDateString("en-IN", {day: "numeric", month: "short", year: "numeric"}); };
const label = c => LABELS[c] || String(c).replace(/_/g, " ");
const nice = v => { if (v <= 0) return 1; const e = 10 ** Math.floor(Math.log10(v)), f = v / e; return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * e; };

// ---------- states ----------
const empty = (icon, title, text, actions = "") => `<div class="empty"><span class="ic">${I(icon, 26)}</span><h3>${esc(title)}</h3><p>${text}</p>${actions ? `<div class="row">${actions}</div>` : ""}</div>`;
const loading = (rows = 3) => `<div class="loading" role="status" aria-label="Loading">${"<i></i>".repeat(rows - 1)}<i class="lg"></i></div>`;
const errorBox = msg => `<p class="note err" role="alert">${esc(msg)}</p>`;
const btn = (href, text, icon, pri) => `<a class="btnlink${pri ? " pri" : ""}" href="${href}">${icon ? I(icon, 16) : ""}${esc(text)}</a>`;

// ---------- StatCard ----------
function StatCard({label: l, value, sub = "", icon, feature}) {
  return `<section class="card statc${feature ? " feature" : ""} span-3"><span class="lbl"><span class="ic">${I(icon)}</span>${esc(l)}</span>
    <span class="val">${value}</span><span class="sub">${sub}</span></section>`;
}

// ---------- DashboardHeader ----------
function DashboardHeader({title, text, actions = ""}) {
  return `<header class="welcome"><div><h1>${title}</h1><p>${text}</p></div><div class="row">${actions}</div></header>`;
}

// ---------- AnalyticsPanel: a card with title, note, legend and a chart or body ----------
function AnalyticsPanel({id, title, hint = "", span = 12, body = "", link = ""}) {
  return `<section class="card span-${span}" aria-labelledby="${id}-h"><div class="cardhead"><h2 id="${id}-h">${esc(title)}</h2>${link}</div>
    ${hint ? `<p class="hint">${hint}</p>` : ""}<div id="${id}">${body}</div></section>`;
}
const legendHTML = items => `<ul class="lgd">${items.map(s => `<li><i style="background:${s.color}"></i>${esc(s.name)}</li>`).join("")}</ul>`;
const tableView = (head, rows) => `<details class="tv"><summary>Show as a table</summary><div class="tablewrap"><table><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead>
  <tbody>${rows.map(r => `<tr>${r.map((c, i) => `<td${i ? ' class="amt" style="text-align:right"' : ""}>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div></details>`;

// ---------- FinancialChart ----------
// Draws on the element's current width and redraws when the width changes, so text stays the same size on every screen.
function responsive(el, draw) {
  let w = 0;
  const run = () => { const nw = el.clientWidth; if (!nw || nw === w) return; w = nw; draw(nw); };
  run(); new ResizeObserver(run).observe(el);
}
function tipper(box) {
  const tip = document.createElement("div"); tip.className = "tip"; tip.hidden = true; box.append(tip);
  return {show(x, y, html) { tip.innerHTML = html; tip.hidden = false; tip.style.left = Math.min(Math.max(x, 70), box.clientWidth - 70) + "px"; tip.style.top = y + "px"; },
    hide() { tip.hidden = true; }};
}
const topRounded = (x, y, w, h, r = 4) => { r = Math.min(r, w / 2, Math.abs(h)); return h <= 0 ? "" :
  `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`; };
const swatch = c => `<i style="background:${c}"></i>`;

// Grouped bars: cats = x labels, series = [{name, color, values}]. One y axis, starts at zero.
function barChart(el, {cats, series, height = 250}) {
  el.classList.add("chart");
  el.insertAdjacentHTML("beforebegin", series.length > 1 ? legendHTML(series) : "");
  responsive(el, W => {
    const H = height, L = 52, R = 8, T = 10, B = 28, iw = W - L - R, ih = H - T - B;
    const max = nice(Math.max(1, ...series.flatMap(s => s.values)) / 4) * 4, y = v => T + ih - v / max * ih;
    const gw = iw / cats.length, bw = Math.min(30, gw * .72 / series.length), gap = 2;
    let svg = "";
    for (let i = 0; i <= 4; i++) { const v = max * i / 4, yy = y(v); svg += `<line class="grid-l" x1="${L}" x2="${W - R}" y1="${yy}" y2="${yy}"/><text class="axis" x="${L - 8}" y="${yy + 4}" text-anchor="end">${compact(v)}</text>`; }
    const every = Math.ceil(cats.length / Math.max(1, Math.floor(iw / 64)));
    cats.forEach((c, i) => {
      const gx = L + gw * i + (gw - (bw + gap) * series.length + gap) / 2;
      series.forEach((s, j) => { const v = Math.max(0, s.values[i] || 0); svg += `<path class="bar" data-i="${i}" fill="${s.color}" d="${topRounded(gx + j * (bw + gap), y(v), bw, ih + T - y(v))}"/>`; });
      if (i % every === 0) svg += `<text class="axis" x="${L + gw * i + gw / 2}" y="${H - 8}" text-anchor="middle">${esc(c)}</text>`;
      svg += `<rect class="hit" data-i="${i}" x="${L + gw * i}" y="${T}" width="${gw}" height="${ih}"/>`;
    });
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map(s => s.name).join(" and "))} by month">${svg}</svg>`;
    const tip = tipper(el);
    el.querySelectorAll(".hit").forEach(h => {
      h.onpointerenter = () => { const i = +h.dataset.i; el.querySelectorAll(".bar").forEach(b => b.classList.toggle("on", +b.dataset.i === i));
        tip.show(L + gw * i + gw / 2, T + 6, `<b>${esc(cats[i])}</b>` + series.map(s => `${swatch(s.color)}${esc(s.name)} ${money(s.values[i])}`).join("<br>")); };
      h.onpointerleave = () => { el.querySelectorAll(".bar").forEach(b => b.classList.remove("on")); tip.hide(); };
    });
  });
}

// Lines (2px, 8px markers) with a crosshair tooltip. area: fill under a single series.
function lineChart(el, {cats, series, height = 250, area}) {
  el.classList.add("chart");
  el.insertAdjacentHTML("beforebegin", series.length > 1 ? legendHTML(series) : "");
  responsive(el, W => {
    const H = height, L = 52, R = 14, T = 12, B = 28, iw = W - L - R, ih = H - T - B;
    const all = series.flatMap(s => s.values), lo = Math.min(0, ...all), mx = Math.max(1, ...all);
    let step = nice((mx - lo) / 4), lo2 = Math.floor(lo / step) * step;
    while (lo2 + step * 4 < mx) { step = nice(step * 1.01); lo2 = Math.floor(lo / step) * step; }   // snapping lo down must not push the top off the chart
    const hi = lo2 + step * 4;
    const x = i => L + (cats.length > 1 ? iw * i / (cats.length - 1) : iw / 2), y = v => T + ih - (v - lo2) / (hi - lo2) * ih;
    let svg = "";
    for (let i = 0; i <= 4; i++) { const v = lo2 + step * i; svg += `<line class="grid-l" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/><text class="axis" x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${compact(v)}</text>`; }
    const every = Math.ceil(cats.length / Math.max(1, Math.floor(iw / 64)));
    cats.forEach((c, i) => { if (i % every === 0) svg += `<text class="axis" x="${x(i)}" y="${H - 8}" text-anchor="middle">${esc(c)}</text>`; });
    series.forEach(s => {
      const pts = s.values.map((v, i) => `${x(i)},${y(v)}`).join(" ");
      if (area) svg += `<polygon fill="${s.color}" fill-opacity=".12" points="${x(0)},${y(Math.max(lo, 0))} ${pts} ${x(s.values.length - 1)},${y(Math.max(lo, 0))}"/>`;
      svg += `<polyline fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round" points="${pts}"/>`;
      s.values.forEach((v, i) => { svg += `<circle cx="${x(i)}" cy="${y(v)}" r="4" fill="${s.color}" stroke="#fff" stroke-width="2"/>`; });
    });
    svg += `<line class="xh" x1="0" x2="0" y1="${T}" y2="${T + ih}" stroke="#A69AA1" stroke-dasharray="3 3" visibility="hidden"/><rect class="hit" x="${L - 10}" y="${T}" width="${iw + 20}" height="${ih}"/>`;
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(series.map(s => s.name).join(", "))} over time">${svg}</svg>`;
    const tip = tipper(el), xh = el.querySelector(".xh"), hit = el.querySelector(".hit");
    hit.onpointermove = e => {
      const r = hit.getBoundingClientRect(), px = (e.clientX - r.left) / r.width * (iw + 20) + L - 10;
      const i = Math.max(0, Math.min(cats.length - 1, Math.round((px - L) / (cats.length > 1 ? iw / (cats.length - 1) : 1))));
      xh.setAttribute("x1", x(i)); xh.setAttribute("x2", x(i)); xh.setAttribute("visibility", "visible");
      tip.show(x(i), T + 6, `<b>${esc(cats[i])}</b>` + series.map(s => `${swatch(s.color)}${esc(s.name)} ${money(s.values[i])}`).join("<br>"));
    };
    hit.onpointerleave = () => { xh.setAttribute("visibility", "hidden"); tip.hide(); };
  });
}

// Cash flow: one bar per month around a zero line; champagne above, berry below, each with its value.
function flowChart(el, {cats, values, height = 230}) {
  el.classList.add("chart");
  el.insertAdjacentHTML("beforebegin", legendHTML([{name: "Money left over", color: CAT[1]}, {name: "Shortfall", color: CAT[0]}]));
  responsive(el, W => {
    const H = height, L = 52, R = 8, T = 18, B = 28, iw = W - L - R, ih = H - T - B;
    const m = nice(Math.max(1, ...values.map(Math.abs)) / 2) * 2, y = v => T + ih / 2 - v / m * ih / 2, gw = iw / cats.length, bw = Math.min(34, gw * .6);
    let svg = [m, 0, -m].map(v => `<line class="grid-l" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"${v === 0 ? ' style="stroke:#A69AA1"' : ""}/><text class="axis" x="${L - 8}" y="${y(v) + 4}" text-anchor="end">${compact(v)}</text>`).join("");
    const every = Math.ceil(cats.length / Math.max(1, Math.floor(iw / 64)));
    values.forEach((v, i) => {
      const bx = L + gw * i + (gw - bw) / 2, h = Math.abs(y(v) - y(0)), up = v >= 0, top = up ? y(v) : y(0);
      svg += `<rect class="bar" data-i="${i}" x="${bx}" y="${top}" width="${bw}" height="${Math.max(h, 1)}" rx="3" fill="${up ? CAT[1] : CAT[0]}"/>`;
      if (cats.length <= 12) svg += `<text class="lab" x="${bx + bw / 2}" y="${up ? top - 5 : top + h + 13}" text-anchor="middle">${compact(v)}</text>`;
      if (i % every === 0) svg += `<text class="axis" x="${L + gw * i + gw / 2}" y="${H - 6}" text-anchor="middle">${esc(cats[i])}</text>`;
      svg += `<rect class="hit" data-i="${i}" x="${L + gw * i}" y="${T}" width="${gw}" height="${ih}"/>`;
    });
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Net cash flow by month">${svg}</svg>`;
    const tip = tipper(el);
    el.querySelectorAll(".hit").forEach(h => {
      h.onpointerenter = () => { const i = +h.dataset.i; el.querySelectorAll(".bar").forEach(b => b.classList.toggle("on", +b.dataset.i === i));
        tip.show(L + gw * i + gw / 2, T, `<b>${esc(cats[i])}</b>${values[i] >= 0 ? "Left over" : "Shortfall"} ${money(values[i])}`); };
      h.onpointerleave = () => { el.querySelectorAll(".bar").forEach(b => b.classList.remove("on")); tip.hide(); };
    });
  });
}

// Donut: the top four categories in brand order, the rest folded into a grey "Other". 2px gaps between segments.
function donut(items, centre, sub) {
  const sorted = items.filter(x => x.value > 0).sort((a, b) => b.value - a.value);
  const parts = sorted.slice(0, 4).map((x, i) => ({...x, color: CAT[i]}));
  const rest = sorted.slice(4).reduce((s, x) => s + x.value, 0);
  if (rest > 0) parts.push({name: "Everything else", value: rest, color: OTHER});
  const total = parts.reduce((s, x) => s + x.value, 0);
  if (!total) return "";
  const r = 54, c = 2 * Math.PI * r; let off = 0;
  const segs = parts.map(p => { const len = p.value / total * c, g = parts.length > 1 ? 2 : 0;
    const s = `<circle cx="70" cy="70" r="${r}" fill="none" stroke="${p.color}" stroke-width="18" stroke-dasharray="${Math.max(len - g, .1)} ${c}" stroke-dashoffset="${-off}" transform="rotate(-90 70 70)"><title>${esc(p.name)}: ${money(p.value)}</title></circle>`;
    off += len; return s; }).join("");
  return `<div class="donutwrap"><div class="donut"><svg viewBox="0 0 140 140" role="img" aria-label="Spending by category">${segs}
      <text class="mid" x="70" y="70" text-anchor="middle">${compact(centre ?? total)}</text><text class="mids" x="70" y="88" text-anchor="middle">${esc(sub || "per month")}</text></svg>
    <ul class="lgd">${parts.map(p => `<li><span>${swatch(p.color)}${esc(p.name)}</span><b>${money(p.value)} · ${Math.round(p.value / total * 100)}%</b></li>`).join("")}</ul></div></div>`
    + tableView(["Category", "Per month"], sorted.map(x => [esc(x.name), money(x.value)]));
}

// Ranked bars in HTML: every category, one hue, value at the end. Readable at any width.
function rankBars(items, color = CAT[0]) {
  const list = items.filter(x => x.value > 0).sort((a, b) => b.value - a.value), max = list[0]?.value || 1;
  return `<div class="plist">${list.map(x => `<div class="prog"><div class="top-l"><b>${esc(x.name)}</b><span><strong>${money(x.value)}</strong>${x.note ? ` · ${esc(x.note)}` : ""}</span></div>
    <div class="bar-p"><i style="width:${x.value / max * 100}%;background:${color}"></i></div></div>`).join("")}</div>`;
}

// ---------- TransactionTable: search, category and direction filters, sorting, details ----------
function TransactionTable(box, lines, {detail} = {}) {
  const cats = [...new Set(lines.map(l => l.category))].sort((a, b) => label(a).localeCompare(label(b)));
  let sort = {key: "date", dir: -1}, sel = -1;
  box.innerHTML = `<div class="toolbar"><label class="search">${I("search", 16)}<input type="search" id="tq" placeholder="Search description or amount" aria-label="Search transactions"></label>
      <select id="tc" aria-label="Category"><option value="">All categories</option>${cats.map(c => `<option value="${esc(c)}">${esc(label(c))}</option>`).join("")}</select>
      <div class="seg" role="group" aria-label="Money in or out" id="td"><button type="button" data-v="" aria-pressed="true">All</button><button type="button" data-v="in" aria-pressed="false">Income</button><button type="button" data-v="out" aria-pressed="false">Expenses</button></div></div>
    <p class="hint" id="tsum" aria-live="polite"></p><div class="tablewrap"><table class="txt"><thead><tr>
      <th class="hide-sm"><button type="button" data-k="date">Date</button></th><th>Description</th><th class="hide-sm">Category</th><th class="amt"><button type="button" data-k="amount">Amount</button></th></tr></thead><tbody></tbody></table></div>`;
  const $ = s => box.querySelector(s);
  let dir = "";
  const rows = () => {
    const q = $("#tq").value.trim().toLowerCase(), c = $("#tc").value;
    return lines.map((l, i) => ({...l, i})).filter(l => (!c || l.category === c) && (!dir || (dir === "in" ? l.amount > 0 : l.amount < 0))
        && (!q || String(l.description).toLowerCase().includes(q) || String(Math.abs(l.amount)).includes(q.replace(/[₹,\s]/g, ""))))
      .sort((a, b) => sort.key === "date" ? (a.date < b.date ? -1 : a.date > b.date ? 1 : 0) * sort.dir : (Math.abs(a.amount) - Math.abs(b.amount)) * sort.dir);
  };
  const draw = () => {
    const r = rows(), inn = r.filter(l => l.amount > 0).reduce((s, l) => s + l.amount, 0), out = r.filter(l => l.amount < 0).reduce((s, l) => s - l.amount, 0);
    $("#tsum").innerHTML = `${r.length} of ${lines.length} transactions · <span class="pos">${money(inn)} in</span> · ${money(out)} out`;
    box.querySelectorAll("th button").forEach(b => b.closest("th").setAttribute("aria-sort", b.dataset.k === sort.key ? (sort.dir > 0 ? "ascending" : "descending") : "none"));
    box.querySelectorAll("th button").forEach(b => b.innerHTML = b.textContent.replace(/[↑↓]/g, "").trim() + (b.dataset.k === sort.key ? (sort.dir > 0 ? " ↑" : " ↓") : ""));
    $("tbody").innerHTML = r.length ? r.map(l => `<tr tabindex="0" data-i="${l.i}" aria-selected="${l.i === sel}">
        <td class="hide-sm" style="white-space:nowrap">${date(l.date)}</td>
        <td class="desc"><span class="txd"><span class="dir ${l.amount > 0 ? "in" : "out"}" aria-label="${l.amount > 0 ? "Money in" : "Money out"}">${I(l.amount > 0 ? "arrow-down-left" : "arrow-up-right", 15)}</span><span style="min-width:0"><b>${esc(l.description)}</b><small class="sm-only">${date(l.date)} · ${esc(label(l.category))}</small></span></span></td>
        <td class="hide-sm"><span class="cattag">${esc(label(l.category))}</span></td><td class="amt${l.amount > 0 ? " in" : ""}">${money(l.amount, true)}</td></tr>`).join("")
      : `<tr><td colspan="4">${empty("search", "No matching transactions", "Try another search, or clear the filters.")}</td></tr>`;
  };
  const pick = i => { sel = i; box.querySelectorAll("tbody tr").forEach(t => t.setAttribute("aria-selected", +t.dataset.i === i)); detail?.(lines[i]); };
  $("#tq").oninput = $("#tc").onchange = draw;
  $("#td").onclick = e => { const b = e.target.closest("button"); if (!b) return; dir = b.dataset.v; $("#td").querySelectorAll("button").forEach(x => x.setAttribute("aria-pressed", x === b)); draw(); };
  box.querySelectorAll("th button").forEach(b => b.onclick = () => { sort = {key: b.dataset.k, dir: sort.key === b.dataset.k ? -sort.dir : -1}; draw(); });
  $("tbody").onclick = e => { const t = e.target.closest("tr[data-i]"); if (t) pick(+t.dataset.i); };
  $("tbody").onkeydown = e => { const t = e.target.closest("tr[data-i]"); if (t && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pick(+t.dataset.i); } };
  draw();
}

// ---------- BudgetCard ----------
function BudgetCard(b, icon = "wallet") {
  const cls = b.level === "over" ? " over" : b.level === "warn" ? " warn" : "";
  const badge = b.level === "over" ? `<span class="badge unreachable">${I("circle-alert", 12)} Over</span>` : b.level === "warn" ? `<span class="badge late">${I("triangle-alert", 12)} ${b.pct}% used</span>` : `<span class="badge on_track">On track</span>`;
  return `<section class="card bcard"><header><span class="ic">${I(icon)}</span><span class="nm"><b>${esc(label(b.cat))}</b><small>Monthly limit ${money(b.limit)}</small></span>${badge}</header>
    <div class="bar-p${cls}" role="progressbar" aria-label="${esc(label(b.cat))} budget used" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${Math.min(b.pct, 100)}"><i style="width:${Math.min(b.pct, 100)}%"></i></div>
    <div class="figs"><div><small>Spent</small><strong>${money(b.spent)}</strong></div><div><small>${b.left >= 0 ? "Remaining" : "Over by"}</small><strong class="${b.left < 0 ? "neg" : ""}">${money(Math.abs(b.left))}</strong></div><div><small>Used</small><strong>${b.pct}%</strong></div></div></section>`;
}

// ---------- GoalCard: target, date, saved so far, projected date from the engine ----------
function ring(pct) {
  const r = 32, c = 2 * Math.PI * r, p = Math.max(0, Math.min(1, pct));
  return `<span class="ring" role="img" aria-label="${Math.round(p * 100)}% saved"><svg width="76" height="76" viewBox="0 0 76 76"><circle cx="38" cy="38" r="${r}" fill="none" stroke="#F0EAE5" stroke-width="7"/>
    <circle cx="38" cy="38" r="${r}" fill="none" stroke="url(#ringg)" stroke-width="7" stroke-linecap="round" stroke-dasharray="${p * c} ${c}"/>
    <defs><linearGradient id="ringg"><stop offset="0" stop-color="#8D683A"/><stop offset="1" stop-color="#B18A49"/></linearGradient></defs></svg><b>${Math.round(p * 100)}%</b></span>`;
}
const STATUS = {on_track: "On track", late: "Later than planned", unreachable: "Not reachable yet"};
function GoalCard(g, plan, saved, start) {
  const left = Math.max(0, (+g.target_date.slice(0, 4) - +start.slice(0, 4)) * 12 + +g.target_date.slice(5, 7) - +start.slice(5, 7) + 1);
  const st = plan ? `<span class="badge ${plan.status}">${STATUS[plan.status]}</span>` : "";
  const when = !plan ? "" : plan.status === "unreachable" ? "Not within the plan at today's surplus" : `Projected ${month(plan.reached)}${plan.months_late ? ` · ${plan.months_late} months late` : ""}`;
  return `<section class="card gcard"><header><span class="ic">${I(/emergency/i.test(g.name) ? "piggy-bank" : "target")}</span><span class="nm"><b>${esc(g.name)}</b><small>By ${month(g.target_date)} · ${left} months left</small></span>${st}</header>
    <div class="gbody">${ring(saved / g.target_amount)}<div class="mini"><div><small>Target</small><strong>${money(g.target_amount)}</strong></div><div><small>Saved so far</small><strong>${money(saved)}</strong></div></div></div>
    ${when ? `<p class="hint" style="margin:0">${I("calendar", 14)} ${esc(when)}</p>` : ""}</section>`;
}

window.UI = {CAT, OTHER, SERIES, money, compact, month, monthShort, date, label, empty, loading, errorBox, btn, StatCard, DashboardHeader, AnalyticsPanel,
  legendHTML, tableView, barChart, lineChart, flowChart, donut, rankBars, TransactionTable, BudgetCard, GoalCard, ring};
})();
