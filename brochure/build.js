// Renders brochure.html to PDF: node build.js
const { chromium } = require('playwright');
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + __dirname + '/brochure.html');
  await page.evaluate(() => document.fonts.ready);
  for (const [file, bleed] of [['FinSight-A5-handout.pdf', 0], ['FinSight-A5-handout-3mm-bleed.pdf', 3]]) {
    await page.evaluate(b => document.documentElement.style.setProperty('--b', b + 'mm'), bleed);
    await page.pdf({ path: __dirname + '/' + file, width: 148 + 2 * bleed + 'mm', height: 210 + 2 * bleed + 'mm', printBackground: true, pageRanges: '1' });
  }
  await browser.close();
})();
