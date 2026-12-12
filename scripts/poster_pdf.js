// Druckt poster/poster.html als A1-PDF und ein PNG-Vorschaubild. Benötigt: Node + Playwright (Chromium). Lizenz: MIT.
const { chromium } = require(process.env.PW || 'playwright');
const path = require('path');
(async () => {
  const root = path.resolve(__dirname, '..');
  const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 2245, height: 3179 } });
  const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto('file://' + path.join(root, 'poster', 'poster.html')); await p.waitForTimeout(800);
  const over = await p.evaluate(() => { const pg = document.querySelector('.page'); return pg.scrollHeight - pg.clientHeight; });
  await p.pdf({ path: path.join(root, 'poster', 'poster_A1.pdf'), width: '594mm', height: '841mm', printBackground: true });
  await p.screenshot({ path: path.join(root, 'poster', 'poster_vorschau.png') });
  console.log('overflow px:', over, 'errors:', errs); await b.close();
})();
