// README screenshots of the panel with demo data: docs/media/<screen>-desktop-light.png, 1160 px wide at 2x, cropped to
// the part of the tab that matters, so the README can show them at full width (880 px) with readable text.
// The panel has one (light) theme, so there are no dark variants, and no phone layout (it is a desktop tool on localhost),
// so there are no mobile shots: at 390 px the tabs and the log bar do not fit. Run: npm run media:screenshots
import { chromium } from 'playwright';
import { execFileSync } from 'node:child_process';
import { mkdirSync } from 'node:fs';
import { join } from 'node:path';
import { OUT, FREEZE, demoState, mockApi, settle, startPanel } from './demo.mjs';

// [file name, tab, crop top (null = page top, header included), crop bottom]
const SCREENS = [
  ['start', 'home', null, '.armsgrid'],
  ['arms', 'arms', null, '.card:has(#dTable)'],
  ['data', 'data', null, '[data-ds]'],
  ['training', 'train', '.card:has(#runs)', '.verdict'],
  ['test', 'test', null, '#resList'],
];
const WIDTH = 1160, PAD = 20;  // 1160 px: the header gets a margin; 880 px in the README keeps text readable

mkdirSync(OUT, { recursive: true });
const panel = await startPanel(), browser = await chromium.launch(), files = [];
try {
  const ctx = await browser.newContext({ viewport: { width: WIDTH, height: 900 }, deviceScaleFactor: 2 });
  const page = await ctx.newPage();
  await mockApi(page, demoState());
  await page.goto(panel.url);
  await page.addStyleTag({ content: FREEZE + '#toast,#logdock{display:none!important}' });  // overlays: they would cover the content
  for (const [name, tab, top, bottom] of SCREENS) {
    await page.evaluate(t => { go(t); window.scrollTo(0, 0); }, tab);
    await settle(page);
    const [y0, y1] = await page.evaluate(([t, b]) => {
      const box = s => document.querySelector(s).getBoundingClientRect();
      return [t ? box(t).top + scrollY : 0, box(b).bottom + scrollY];
    }, [top, bottom]);
    const y = Math.max(0, y0 - (top ? PAD : 0)), file = join(OUT, `${name}-desktop-light.png`);
    await page.screenshot({ path: file, fullPage: true, clip: { x: 0, y, width: WIDTH, height: y1 + PAD - y } });
    files.push(file);
    console.log('wrote', file);
  }
  await ctx.close();
} finally { await browser.close(); panel.stop(); }

try { execFileSync('oxipng', ['-o', '4', '--strip', 'safe', '-q', ...files], { stdio: 'inherit' }); console.log('oxipng: done'); }
catch { console.log('oxipng not found: PNGs left uncompressed'); }
