// Short screen recordings of the panel with demo data, one feature each: docs/media/<flow>.gif and .mp4.
// Needs ffmpeg and gifski on PATH (gifsicle comes from npm). Run: npm run media:gifs   (one flow: npm run media:gifs -- arm-control)
import { chromium } from 'playwright';
import gifsicle from 'gifsicle';
import { execFileSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { OUT, FREEZE, demoState, mockApi, settle, startPanel } from './demo.mjs';

const SIZE = { width: 1160, height: 760 }, GIF_WIDTH = 880, MAX_BYTES = 5 * 1024 * 1024;  // GIF_WIDTH = the README's column
const pause = (page, ms = 800) => page.waitForTimeout(ms);

// Playwright draws no pointer, so the page gets one: a dot that follows the mouse and a ring on every click
const CURSOR = `addEventListener('DOMContentLoaded', () => {
  const c = document.createElement('div'); c.id = '__cur';
  c.style.cssText = 'position:fixed;z-index:99999;left:-50px;top:-50px;width:22px;height:22px;margin:-11px 0 0 -11px;border-radius:50%;background:rgba(31,35,40,.82);border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.35);pointer-events:none';
  document.body.append(c);
  addEventListener('mousemove', e => { c.style.left = e.clientX + 'px'; c.style.top = e.clientY + 'px'; }, true);
  addEventListener('mousedown', e => { const r = document.createElement('div');
    r.style.cssText = 'position:fixed;z-index:99998;left:' + e.clientX + 'px;top:' + e.clientY + 'px;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;border:3px solid #c2410c;pointer-events:none';
    document.body.append(r); setTimeout(() => r.remove(), 350); c.style.transform = 'scale(.8)'; }, true);
  addEventListener('mouseup', () => { c.style.transform = ''; }, true);
});`;

// smooth pointer: Playwright moves the mouse in steps from where it last was
async function moveTo(page, target, steps = 28) {
  const b = typeof target === 'string' ? await page.locator(target).first().boundingBox() : null;
  const [x, y] = b ? [b.x + b.width / 2, b.y + b.height / 2] : target;
  await page.mouse.move(x, y, { steps });
  return [x, y];
}
async function click(page, target, after = 800) { await moveTo(page, target); await pause(page, 250); await page.mouse.down(); await page.mouse.up(); await pause(page, after); }
async function dragRange(page, sel, from, to, lo, hi) {  // drag a range input's thumb from one value to another
  const b = await page.locator(sel).boundingBox(), x = v => b.x + 8 + (v - lo) / (hi - lo) * (b.width - 16), y = b.y + b.height / 2;
  await moveTo(page, [x(from), y]); await pause(page, 300); await page.mouse.down();
  await page.mouse.move(x(to), y, { steps: 40 }); await page.mouse.up(); await pause(page);
}
const scrollTo = (page, sel, gap = 16) => page.evaluate(([s, g]) => window.scrollTo(0, document.querySelector(s).getBoundingClientRect().top + scrollY - document.querySelector('header').offsetHeight - g), [sel, gap]);

// each flow: setup (not recorded in the output) and the part that is shown
const FLOWS = {
  'arm-control': {
    setup: async page => { await page.evaluate(() => { go('arms'); pickArm('follower'); }); await settle(page); await scrollTo(page, '#aModel', 8); },  // model and the first three sliders in view
    run: async page => {
      await dragRange(page, '#aSliders input[data-j="shoulder_pan"]', -15, 25, -180, 180);
      await pause(page, 1400);
      await dragRange(page, '#aSliders input[data-j="elbow_flex"]', 22, 70, -180, 180);
      await pause(page, 1600);
    },
  },
  'live-training': {
    setup: async page => { await page.evaluate(() => go('train')); },
    run: async page => {
      await dragRange(page, '#lvGpu', 80, 50, 10, 100);
      await pause(page, 600);
      await scrollTo(page, '#runs'); await pause(page, 600);
      await click(page, '.ritem[data-run="act_pickplace_v2"]');
      await click(page, '.chartbar .seg button:nth-child(3)');
      await moveTo(page, '.chartbox svg', 30); await page.mouse.move(...(await (async () => { const b = await page.locator('.chartbox svg').boundingBox(); return [b.x + b.width * 0.72, b.y + b.height / 2]; })()), { steps: 30 });
      await pause(page, 1200);
    },
  },
  'custom-task': {
    setup: async page => { await page.evaluate(() => go('data')); await settle(page); await scrollTo(page, '#taskList', 70); },
    run: async page => {
      await click(page, 'details summary');
      const type = async (sel, text) => { await click(page, sel, 200); await page.keyboard.type(text, { delay: 50 }); await pause(page, 250); };
      await type('#ntId', 'mug_to_tray');
      await type('#ntLabel', 'Mug onto the tray');
      await type('#ntTask', 'Put the mug on the tray');
      await page.mouse.wheel(0, 220); await pause(page, 500);
      await click(page, 'button[onclick="addTask()"]', 300);
      await page.mouse.wheel(0, -220); await pause(page, 400);
      await moveTo(page, '#taskList'); await pause(page, 600);
    },
  },
  'mode-switch': {
    setup: async page => { await page.evaluate(() => go('home')); },
    run: async page => {
      await click(page, '#modes button:nth-child(2)');
      await pause(page, 1000);
      await click(page, '#modeSeg button:nth-child(1)');
      await pause(page, 1000);
    },
  },
};

// Lossless frames: Chrome's screencast sends a PNG (at 2x) whenever the page changes, so text stays sharp.
// (Playwright's recordVideo is 1x VP8 at a low bitrate: small text comes out blurred.)
async function record(page, dir, run) {
  const cdp = await page.context().newCDPSession(page), frames = [];
  cdp.on('Page.screencastFrame', f => {
    const file = join(dir, `f${String(frames.length).padStart(5, '0')}.png`);
    writeFileSync(file, Buffer.from(f.data, 'base64')); frames.push([file, Date.now()]);
    cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'png', maxWidth: SIZE.width * 2, maxHeight: SIZE.height * 2 });
  await run(page);
  const end = Date.now();
  await cdp.send('Page.stopScreencast');
  // a frame lasts until the next one; ffmpeg's concat list carries those durations
  const list = frames.map(([f, t], k) => `file '${f.replace(/\\/g, '/')}'\nduration ${(((frames[k + 1] || [0, end])[1] - t) / 1000).toFixed(3)}`);
  const txt = join(dir, 'list.txt');
  writeFileSync(txt, list.join('\n') + `\nfile '${frames[frames.length - 1][0].replace(/\\/g, '/')}'\n`);
  return txt;
}

function toGif(list, name) {
  const gif = join(OUT, name + '.gif'), mp4 = join(OUT, name + '.mp4'), src = ['-v', 'error', '-f', 'concat', '-safe', '0', '-i', list];
  execFileSync('ffmpeg', ['-y', ...src, '-vf', 'fps=30,scale=1600:-2:flags=lanczos', '-c:v', 'libx264', '-preset', 'slow', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', mp4]);
  // too big: fewer frames first, then a narrower picture; colours (gifski quality) stay the same
  for (const [fps, width] of [[15, GIF_WIDTH], [12, GIF_WIDTH], [12, 800], [10, 720]]) {
    const dir = mkdtempSync(join(tmpdir(), 'frames-'));
    execFileSync('ffmpeg', [...src, '-vf', `fps=${fps},scale=${width}:-1:flags=lanczos`, join(dir, '%04d.png')]);
    try { execFileSync('gifski', ['--fps', String(fps), '--quality', '90', '-o', gif, ...readdirSync(dir).sort().map(f => join(dir, f))], { stdio: 'ignore' }); }
    catch (e) {  // shortcut: palette fallback when gifski is missing; install gifski for better colours
      execFileSync('ffmpeg', ['-y', ...src, '-lavfi', `fps=${fps},scale=${width}:-1:flags=lanczos,split[a][b];[a]palettegen=stats_mode=diff[p];[b][p]paletteuse=dither=sierra2_4a`, gif]);
    }
    rmSync(dir, { recursive: true, force: true });
    execFileSync(gifsicle, ['-w', '-O3', '--lossy=30', '-b', gif]);
    const size = statSync(gif).size;
    console.log(`${name}.gif  ${fps} fps, ${width} px, ${(size / 1048576).toFixed(2)} MB;  ${name}.mp4 ${(statSync(mp4).size / 1048576).toFixed(2)} MB`);
    if (size <= MAX_BYTES) return;
  }
  console.log(`${name}.gif is still over 5 MB: shorten the flow`);
}

const only = process.argv[2];
mkdirSync(OUT, { recursive: true });
const panel = await startPanel(), browser = await chromium.launch();
try {
  for (const [name, flow] of Object.entries(FLOWS)) {
    if (only && only !== name) continue;
    const ctx = await browser.newContext({ viewport: SIZE, deviceScaleFactor: 2 }), page = await ctx.newPage(), dir = mkdtempSync(join(tmpdir(), 'shots-'));
    await page.addInitScript(CURSOR);
    await mockApi(page, demoState());
    await page.goto(panel.url);
    await page.addStyleTag({ content: FREEZE });
    await settle(page);  // on Start first: the arm chips in the header fill only from the Start and Arms tabs
    await flow.setup(page);
    await settle(page);
    await page.mouse.move(SIZE.width * 0.55, SIZE.height * 0.6);
    const list = await record(page, dir, async p => { await pause(p, 600); await flow.run(p); });
    await ctx.close();
    toGif(list, name);
    rmSync(dir, { recursive: true, force: true });
  }
} finally { await browser.close(); panel.stop(); }
