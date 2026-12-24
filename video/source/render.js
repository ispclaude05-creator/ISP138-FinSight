// node render.js [from] [to]  -> frames/NNNNN.jpg (1920x1080, 30 fps). Reads cap/, vo.json, cam.json.
const {chromium} = require('playwright'); const fs = require('fs');
const D = __dirname, n = s => fs.readdirSync(`${D}/cap/${s}`).length;
const VO = JSON.parse(fs.readFileSync(D + '/vo.json')), DUR = [3.26, 6.38, 8.26, 6.31, 5.82, 7.57, 8.19, 4.46];
const TARGET = {s2: 11, s3: 12, s4: 11.5, s5: 8.5, s6: 8.5}, URLS = {s2: [[0, '/dashboard'], [60, '/upload']], s3: [[0, '/dashboard'], [219, '/future']], s4: [[0, '/future']], s5: [[0, '/future']], s6: [[0, '/safety']]};
const sc = {}; let t = 6.5;
for (const k of Object.keys(TARGET)) { const fr = n(k), rate = Math.max(1, fr/30/TARGET[k]); sc[k] = {start: t, frames: fr, rate, urls: URLS[k]}; t += Math.max(TARGET[k], 0) ; }
sc.price = {start: t}; t += 9.5; sc.end = {start: t}; const END = t + 8;
const OFF = {s2: .5, s3: 2.0, s4: 3.5, s5: .5, s6: .5}; // line up each line with its screen
const voAt = [0.9, ...Object.keys(TARGET).map(k => sc[k].start + OFF[k]), sc.price.start + 0.6, sc.end.start + 1.2];
// subtitles: split each line at sentence ends, time chunks by length
const subs = []; VO.forEach((v, i) => { const line = Array.isArray(v) ? v[1] : v, parts = line.match(/[^.?!]+[.?!]+/g).map(x => x.trim()), tot = parts.join('').length; let a = voAt[i];
  parts.forEach(p => { const d = DUR[i]*p.length/tot; subs.push([+a.toFixed(2), +(a + d).toFixed(2), p]); a += d; }); });
const TL = {scenes: sc, end: END, voAt, subs};
fs.writeFileSync(D + '/timeline.json', JSON.stringify(TL, null, 1));
const CAM = JSON.parse(fs.readFileSync(D + '/cam.json'));
(async () => {
  const [from, to] = [+process.argv[2] || 0, +process.argv[3] || Math.round(END*30)];
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1920, height: 1080}});
  await p.addInitScript(([tl, cam]) => { window.TL = tl; window.CAM = cam; }, [TL, CAM]);
  await p.goto('file://' + D + '/film.html'); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(800);
  fs.mkdirSync(D + '/frames', {recursive: true});
  for (let i = from; i < to; i++) { await p.evaluate(t => render(t), i/30); await p.screenshot({path: `${D}/frames/${String(i).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 94}); }
  console.log('end', END, 'frames', Math.round(END*30)); await b.close();
})();
