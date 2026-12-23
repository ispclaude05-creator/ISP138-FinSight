// node render.js <from> <to>  -> frames/NNNNN.jpg (1920x1080, 30 fps)
const {chromium} = require('playwright'); const fs = require('fs');
const D = __dirname, M = JSON.parse(fs.readFileSync(D + '/cap/marks.json'));
const n = s => fs.readdirSync(`${D}/cap/${s}`).length;
const sc = {s1: {start: 0}, s2: {start: 7.5, rate: 1}, s3: {start: 19}, s4: {start: 0, rate: 1.2}, s5: {}, s6: {}};
sc.s2.frames = n('s2'); sc.s3.frames = n('s3'); sc.s4.frames = n('s4'); sc.s3.rate = 1;
sc.s3.start = sc.s2.start + 11.5; sc.s4.start = sc.s3.start + sc.s3.frames/30; sc.s5.start = sc.s4.start + sc.s4.frames/30/1.2; sc.s6.start = sc.s5.start + 11;
sc.s2.urls = [[0, '/dashboard'], [69, '/upload']]; sc.s3.urls = [[0, '/dashboard']]; sc.s4.urls = [[0, '/dashboard'], [68, '/future']];
const TL = {scenes: sc, end: sc.s6.start + 12};
const CAM = JSON.parse(fs.readFileSync(D + '/cam.json'));
fs.writeFileSync(D + '/timeline.json', JSON.stringify(TL, null, 1));
(async () => {
  const [from, to] = [+process.argv[2] || 0, +process.argv[3] || Math.round(TL.end*30)];
  const b = await chromium.launch(); const p = await b.newPage({viewport: {width: 1920, height: 1080}});
  await p.addInitScript(([tl, cam]) => { window.TL = tl; window.CAM = cam; }, [TL, CAM]);
  await p.goto('file://' + D + '/film.html'); await p.evaluate(() => document.fonts.ready); await p.waitForTimeout(800);
  fs.mkdirSync(D + '/frames', {recursive: true});
  for (let i = from; i < to; i++) { await p.evaluate(t => render(t), i/30); await p.screenshot({path: `${D}/frames/${String(i).padStart(5, '0')}.jpg`, type: 'jpeg', quality: 94}); }
  console.log('end', TL.end, 'frames', Math.round(TL.end*30)); await b.close();
})();
