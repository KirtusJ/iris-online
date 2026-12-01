// Print the PENSTOCK map book to PDF with Chromium (Playwright).
//   node print_book.js BOOK.html OUT.pdf [PNG_DIR]
const { chromium } = require('playwright');
const path = require('path');
(async () => {
  const [html, pdf, pngDir] = process.argv.slice(2);
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1123, height: 631 } });
  await page.goto('file://' + path.resolve(html), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(500);
  const overflow = await page.evaluate(() => [...document.querySelectorAll('.page')].map((p, i) => {
    const r = p.getBoundingClientRect();
    let worst = 0;
    p.querySelectorAll('*').forEach(el => {
      if (el.closest('.cover') || el.closest('.foot') || el.classList.contains('bleed') || el.classList.contains('shade')) return;
      const b = el.getBoundingClientRect();
      if (b.height) worst = Math.max(worst, b.bottom - (r.bottom - 42));   // the ruled footer sits ~11 mm from the edge
    });
    return worst > 1 ? `page ${i + 1} content passes the footer line by ${worst.toFixed(0)}px` : null;
  }).filter(Boolean));
  console.log(overflow.length ? overflow.join('\n') : 'no overflow');
  await page.pdf({ path: pdf, width: '297mm', height: '167mm', printBackground: true, preferCSSPageSize: true });
  if (pngDir) {
    const n = await page.evaluate(() => document.querySelectorAll('.page').length);
    for (let i = 0; i < n; i++) {
      const el = (await page.$$('.page'))[i];
      await el.screenshot({ path: `${pngDir}/p${String(i + 1).padStart(2, '0')}.png` });
    }
  }
  await browser.close();
  console.log('PDF', pdf);
})();
