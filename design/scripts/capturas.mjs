// Screenshots each mockup at 1440x900 (desktop) and 390x844 (mobile, with touch emulation).
// Usage: node scripts/capturas.mjs [mockups/x.html ...] [--light] [--extra]
// Playwright: uses the project's copy if there is one, or PLAYWRIGHT_DIR=/path/to/node_modules.
// Output files keep their Spanish names (capturas/, -claro = light theme) so existing links don't break.
import { createRequire } from 'node:module';
import { readdirSync } from 'node:fs';
import path from 'node:path';
const req = createRequire(process.env.PLAYWRIGHT_DIR ? path.join(process.env.PLAYWRIGHT_DIR, 'x.js') : import.meta.url);
const { chromium } = req('playwright');
const root = path.resolve(path.dirname(new URL(import.meta.url).pathname), '..');
const args = process.argv.slice(2); const light = args.includes('--light');
let files = args.filter(a => a.endsWith('.html'));
if (!files.length) files = readdirSync(path.join(root, 'mockups')).filter(f => /^\d.*\.html$/.test(f)).map(f => 'mockups/' + f);
const browser = await chromium.launch().catch(() => chromium.launch({ channel: 'chrome' }));
for (const f of files) {
  const name = path.basename(f, '.html');
  for (const [w, h, mobile] of [[1440, 900, false], [390, 844, true]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 1, isMobile: mobile, hasTouch: mobile, colorScheme: light ? 'light' : 'dark' });
    const page = await ctx.newPage();
    await page.goto('file://' + path.join(root, f));
    if (light) { await page.evaluate(() => document.documentElement.dataset.theme = 'light'); await page.waitForTimeout(600); } // wait for the color transitions
    await page.evaluate(() => document.fonts.ready);
    const fonts = await page.evaluate(() => [...document.fonts].filter(x => x.status === 'loaded').map(x => x.family.replace(/"/g,'') + ' ' + x.style));
    const out = `capturas/${name}-${w}x${h}${light ? '-claro' : ''}.png`;
    await page.screenshot({ path: path.join(root, out) });
    const sw = await page.evaluate(() => document.documentElement.scrollWidth);
    console.log(out, '| fonts loaded:', [...new Set(fonts)].join(', ') || 'NONE', sw > w ? `| horizontal OVERFLOW ${sw}px` : '');
    await ctx.close();
  }
}
// Extras: scrolled right panel, full mobile page and a touch-target audit at 390 px
if (args.includes('--extra')) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, colorScheme: 'dark' });
  const page = await ctx.newPage(); await page.goto('file://' + path.join(root, 'mockups/2-analisis.html')); await page.evaluate(() => document.fonts.ready);
  await page.evaluate(() => { const b = document.querySelector('.insp .body'); b.scrollTop = document.querySelector('.card.steel').offsetTop - b.offsetTop - 60; });
  await page.screenshot({ path: path.join(root, 'capturas/2-analisis-1440x900-inspector.png') }); console.log('capturas/2-analisis-1440x900-inspector.png');
  await ctx.close();
  for (const f of ['1-biblioteca', '2-analisis-movil', '3-entrenamiento']) {
    const c = await browser.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true });
    const p = await c.newPage(); await p.goto('file://' + path.join(root, `mockups/${f}.html`)); await p.evaluate(() => document.fonts.ready);
    if (f === '2-analisis-movil') { await p.screenshot({ path: path.join(root, `capturas/${f}-390-completa.png`), fullPage: true }); console.log(`capturas/${f}-390-completa.png`); }
    const small = await p.evaluate(() => [...document.querySelectorAll('button, a, [role="tab"], [role="radio"], [role="button"], input')]
      .filter(e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && r.top < 5000; })
      .map(e => { const r = e.getBoundingClientRect(); const a = getComputedStyle(e, '::after'); const ext = a.content !== 'none' && a.position === 'absolute' ? 8 : 0;
        return { t: (e.getAttribute('aria-label') || e.textContent).trim().slice(0, 30), w: Math.round(r.width), h: Math.round(r.height) + ext }; })
      .filter(x => x.w < 48 || x.h < 48));
    console.log(`touch targets <48px in ${f}:`, small.length ? JSON.stringify(small) : 'none');
    await c.close();
  }
}
await browser.close();
