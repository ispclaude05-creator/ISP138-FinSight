// Records the live FinSight site frame by frame (30 fps of video time) with a drawn cursor.
// Usage: node capture.js <outdir>
const {chromium} = require('playwright');
const fs = require('fs');
const OUT = process.argv[2], SITE = 'https://finsight-intake-scenario.vercel.app';
const PDF = require('path').join(__dirname, '../../sample_statements/01_salaried_stable.pdf');
const FPS = 30, ease = t => t < .5 ? 4*t*t*t : 1 - Math.pow(-2*t + 2, 3)/2;

const CURSOR_JS = `(() => { const mk = () => { if (document.getElementById('__cur')) return;
  const s = document.createElement('style'); s.textContent = 'html{scroll-behavior:auto!important}::-webkit-scrollbar{display:none}html{scrollbar-width:none}';
  document.head.append(s);
  const c = document.createElement('div'); c.id = '__cur';
  c.style.cssText = 'position:fixed;left:0;top:0;width:34px;height:34px;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px);filter:drop-shadow(0 4px 8px rgba(0,20,45,.35))';
  c.innerHTML = '<div id="__ring" style="position:absolute;left:-22px;top:-22px;width:44px;height:44px;border-radius:50%;border:2px solid rgba(229,182,111,.95);background:rgba(229,182,111,.18);opacity:0"></div><svg width="30" height="30" viewBox="0 0 24 24"><path d="M4 2.5l15.5 9.2-6.6 1.6 3.9 6.8-2.9 1.6-3.8-6.8-4.9 4.6z" fill="#fff" stroke="#0b1f36" stroke-width="1.4" stroke-linejoin="round"/></svg>';
  document.body.append(c); };
  if (document.body) mk(); else addEventListener('DOMContentLoaded', mk); })();`;

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({viewport: {width: 1920, height: 1080}, deviceScaleFactor: 1.5});
  const p = await ctx.newPage();
  await p.route('**/api/config', r => r.fulfill({json: {}}));   // the site's own built-in demo mode (no Google sign-in from a bot)
  await p.addInitScript(CURSOR_JS);
  const cdp = await ctx.newCDPSession(p);
  const slow = async () => { await cdp.send('Animation.enable'); await cdp.send('Animation.setPlaybackRate', {playbackRate: 0.2}); };
  const fast = async () => { await cdp.send('Animation.setPlaybackRate', {playbackRate: 1}); };

  let dir, n = 0, cx = 1500, cy = 900, marks = {};
  const scene = name => { dir = `${OUT}/${name}`; fs.rmSync(dir, {recursive: true, force: true}); fs.mkdirSync(dir, {recursive: true}); n = 0; marks[name] = {}; cur = name; };
  let cur; const mark = k => { marks[cur][k] = n; };
  const setCur = async (ring = 0) => p.evaluate(([x, y, r]) => { const c = document.getElementById('__cur'); if (!c) return;
    c.style.transform = `translate(${x - 6}px,${y - 4}px)`; const g = document.getElementById('__ring'); g.style.opacity = r ? (1 - r) : 0; g.style.transform = `scale(${.4 + r})`; }, [cx, cy, ring]);
  const frame = async () => { await p.screenshot({path: `${dir}/${String(n++).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 90}); };
  const hold = async s => { for (let i = 0; i < Math.round(s*FPS); i++) await frame(); };
  const move = async (x, y, s) => { const x0 = cx, y0 = cy, k = Math.round(s*FPS);
    for (let i = 1; i <= k; i++) { const e = ease(i/k); cx = x0 + (x - x0)*e; cy = y0 + (y - y0)*e - Math.sin(Math.PI*i/k)*40; await p.mouse.move(cx, cy); await setCur(); await frame(); } };
  const tap = async (real = true) => { mark('click'); for (let i = 0; i < 9; i++) { await setCur(i/8); await frame(); }
    await setCur(0); if (real) await p.mouse.click(cx, cy); };
  const center = async sel => { const bb = await p.locator(sel).first().boundingBox(); return [bb.x + bb.width/2, bb.y + bb.height/2]; };
  const goTo = async sel => { const [x, y] = await center(sel); await move(x, y, 0.9); };
  const scrollY = () => p.evaluate(() => scrollY);
  const scroll = async (y, s) => { const y0 = await scrollY(), k = Math.round(s*FPS), max = await p.evaluate(() => document.documentElement.scrollHeight - innerHeight); y = Math.max(0, Math.min(y, max));
    for (let i = 1; i <= k; i++) { await p.evaluate(v => scrollTo(0, v), y0 + (y - y0)*ease(i/k)); await frame(); } };
  const topOf = async sel => (await p.locator(sel).first().boundingBox()).y + await scrollY();
  const ready = async () => { await p.waitForLoadState('networkidle').catch(() => {}); await p.evaluate(() => document.fonts.ready); await slow(); await setCur(); await p.waitForTimeout(300); };
  const boxes = {}; const markBox = async (k, sel) => { mark(k); const bb = await p.locator(sel).last().boundingBox().catch(() => null); (boxes[cur] ||= {})[k] = bb && [Math.round(bb.x), Math.round(bb.y), Math.round(bb.width), Math.round(bb.height)]; };
  const inp = '#q';
  const has = (s, min = 1) => p.waitForFunction(([s, min]) => document.querySelector('main').innerText.split(s).length - 1 >= min, [s, min], {timeout: 120000});
  const ask = async (text, waitFor, min = 1) => { await goTo(inp); await tap();
    for (const ch of text) { await p.keyboard.type(ch); await frame(); }
    await hold(0.15); await goTo('#send'); await tap(); mark('sent');
    await fast(); await has(waitFor, min); await slow(); await p.waitForTimeout(700); };
  // smooth-scroll the chat panel (its own scroll box) so `sel` sits `off` px below the panel's top
  const chatScroll = async (sel, off, s) => { const k = Math.round(s*FPS);
    const [from, to] = await p.locator(sel).last().evaluate((el, off) => { let sc = el.parentElement; while (sc && !(sc.scrollHeight > sc.clientHeight + 4 && /auto|scroll/.test(getComputedStyle(sc).overflowY))) sc = sc.parentElement;
      if (!sc) return [0, 0]; window.__sc = sc; return [sc.scrollTop, sc.scrollTop + el.getBoundingClientRect().top - sc.getBoundingClientRect().top - off]; }, off);
    for (let i = 1; i <= k; i++) { await p.evaluate(v => window.__sc && (window.__sc.scrollTop = v), from + (to - from)*ease(i/k)); await frame(); } };

  // ---- setup (not recorded): demo account, fictional name, one goal ----
  await p.goto(SITE + '/login'); await p.click('#google'); await p.waitForURL('**/setup');
  await p.fill('#name', 'Aarav'); await p.fill('#age', '27'); await p.fill('#city', 'Pune'); await p.fill('#work', 'Salaried'); await p.click('#next');
  await p.waitForTimeout(500); await p.fill('.ga', '150000'); await p.click('#next'); await p.check('#consent'); await p.check('#consent2'); await p.click('#next');
  await p.waitForURL('**/dashboard'); await p.waitForSelector('text=Upload your first statement'); await ready();

  // ---- s2: upload and confirm ----
  scene('s2');
  await hold(0.6); await goTo('a.new'); await hold(0.2); await tap();
  await p.waitForURL('**/upload'); await ready(); await hold(0.3);
  await goTo('#drop'); await hold(0.15); await tap(false);
  await p.setInputFiles('#file', PDF);
  for (let i = 0; i < 30 && await p.locator('#step2').isHidden(); i++) await frame();
  await fast(); await p.waitForSelector('#step2:not([hidden])', {timeout: 240000}); await slow(); await p.waitForTimeout(600);
  await scroll(await topOf('#step2') - 90, 1.2); await markBox('snapshot', '#step2'); await hold(1.8);
  await scroll(await topOf('text=Tap the pen') - 200, 1.1); await markBox('pen', 'text=Tap the pen'); await goTo('#editBtn'); await hold(1.0);
  await scroll(await topOf('#confirm') - 760, 0.9); await goTo('#confirm'); await hold(0.15); await tap();
  await fast(); await p.waitForURL('**/future**', {timeout: 60000}); await p.waitForLoadState('networkidle').catch(() => {});

  // ---- s3: dashboard, then safe to spend ----
  await p.goto(SITE + '/dashboard'); await p.waitForSelector('text=Monthly financial summary'); await ready();
  scene('s3');
  await hold(1.0); await move(1100, 250, 0.9); await hold(0.4);
  await scroll(await topOf('text=Monthly financial summary') - 120, 1.2); await hold(1.0);
  await scroll(99999, 1.3); await markBox('safecard', 'section.safe'); await goTo('text=Work it out'); await hold(0.3); await tap();
  await fast(); await p.waitForURL('**/future**'); await p.waitForSelector('text=Is ₹92,500', {timeout: 60000}); await ready();
  await p.evaluate(v => scrollTo(0, v), await topOf(inp) - 820); await p.waitForTimeout(300); await hold(0.3);
  await ask('How much can I spend safely this month?', 'Safe to spend this month');
  await chatScroll('text=Now · left over each month', 40, 0.8); await markBox('safe', 'text=Safe to spend this month'); await hold(2.4);

  // ---- s4: set a goal, see when ----
  scene('s4');
  await ask('I want to buy a car for ₹8,00,000. How long will it take?', 'By when would you like');
  await hold(0.6); await ask('December 2028', 'Do you already have savings');
  await hold(0.4); await ask('0', 'the earliest you reach it');
  await chatScroll('text=Your goal: Buy a car', 20, 1.0); await markBox('plan', 'text=Required each month'); await hold(1.6);
  await chatScroll('text=What this means', 20, 1.0); await markBox('earliest', 'text=the earliest you reach it'); await hold(2.4);

  // ---- s5: what-if ----
  scene('s5');
  await ask('What if my salary increases by ₹10,000?', 'With this change');
  await chatScroll('text=With this change >> nth=-1', 60, 0.8); await markBox('whatif', 'text=With this change'); await hold(1.4);
  const exp = p.locator('text=Every month, before and after').last(); const eb = await exp.boundingBox();
  await move(eb.x + 120, eb.y + eb.height/2, 0.7); await tap(); await p.waitForTimeout(300);
  await chatScroll('text=Every month, before and after >> nth=-1', 40, 0.9); await markBox('table', 'text=Every month, before and after'); await hold(2.0);

  // ---- s6: SEBI referral ----
  await fast(); await p.goto(SITE + '/safety'); await p.waitForSelector('text=Check my question'); await ready();
  scene('s6');
  await hold(0.8); await goTo('text=Which mutual fund should I start a SIP in?'); await hold(0.2); await tap();
  await hold(0.3); await goTo('text=Check my question'); await hold(0.15); await tap();
  await fast(); await has('ESCALATE'); await slow(); await p.waitForTimeout(600);
  await markBox('escalate', 'text=ESCALATE'); await hold(0.8);
  await goTo('text=Find a SEBI-registered investment adviser'); await markBox('adviser', 'text=Find a SEBI-registered investment adviser'); await hold(2.4);   // hover only: it opens sebi.gov.in

  // ---- still for the closing ----
  fs.mkdirSync(`${OUT}/stills`, {recursive: true});
  await p.goto(SITE + '/dashboard'); await p.waitForSelector('text=Monthly financial summary'); await p.evaluate(() => document.getElementById('__cur')?.remove()); await p.waitForTimeout(1500);
  await p.screenshot({path: `${OUT}/stills/dash-top.png`});
  fs.writeFileSync(`${OUT}/marks.json`, JSON.stringify({marks, boxes}, null, 1));
  for (const s of ['s2', 's3', 's4', 's5', 's6']) console.log(s, fs.readdirSync(`${OUT}/${s}`).length, JSON.stringify(marks[s]), JSON.stringify(boxes[s]));
  await b.close();
})();
