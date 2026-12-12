// Demo state for the README screenshots and GIFs: the real panel (panel/server.py) serves the page, the model renders
// (/api/render) and the built-in task list; every other /api call is answered here with fixed, made-up data.
// Nothing in panel/ changes, and no hardware, dataset or GPU is needed.
import { spawn, spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import { join } from 'node:path';

export const ROOT = new URL('../..', import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, '$1');
export const OUT = join(ROOT, 'docs', 'media');
export const NOW = new Date('2026-12-10T14:32:00');  // the page clock, so timestamps never change between runs

// ---- deterministic numbers (no Math.random: every run gives the same pictures)
function rng(seed) { return () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }

function lengths(n, seed, mean) { const r = rng(seed); return Array.from({ length: n }, () => Math.round(mean * 30 * (0.7 + 0.6 * r()))); }
function dataset(name, scenario, robot, n, seed, mean, att) {
  const l = lengths(n, seed, mean);
  return { name, scenario, robot, episodes: n, frames: l.reduce((a, b) => a + b, 0), fps: 30, lengths: l, attempts: att, path: `datasets\\${name}` };
}
// log row: [step, loss, l1, kld, grad norm, lr, step_s, samples/s, gpu GB, epoch]
function curve(steps, every, seed, floor, frames, batch) {
  const r = rng(seed), out = [];
  for (let s = every; s <= steps; s += every) {
    const l1 = floor + 0.42 * Math.exp(-s / 2600) + 0.05 * Math.exp(-s / 400) + (r() - 0.5) * 0.012, kld = 0.004 + 0.02 * Math.exp(-s / 1500) + r() * 0.002;
    out.push([s, +(l1 + 10 * kld).toFixed(4), +l1.toFixed(4), +kld.toFixed(5), +(4 + 30 * Math.exp(-s / 3000) + r() * 2).toFixed(3), 1e-5, +(0.44 + r() * 0.04).toFixed(3), 35, 3.1, +(s * batch / frames).toFixed(2)]);
  }
  return out;
}
const ck = n => Array.from({ length: n }, (_, i) => String((i + 1) * 5000).padStart(6, '0'));
const perEp = (n, wins, seed) => { const r = rng(seed), ok = new Set(); while (ok.size < wins) ok.add(Math.floor(r() * n));
  return Array.from({ length: n }, (_, i) => ({ seed: 1000 + i, success: ok.has(i), seconds: ok.has(i) ? +(6 + r() * 9).toFixed(1) : 20, y: +((r() - 0.5) * 0.2).toFixed(3) })); };

export function demoState() {
  const DS = [
    dataset('so101_pickplace', 'pickplace', 'sim', 52, 1, 9.5, { ok: 52, discarded: 9, timeout: 3 }),
    dataset('so101_stack', 'stack', 'sim', 34, 2, 12, { ok: 34, discarded: 14, timeout: 5 }),
    dataset('real_pickplace', 'pickplace', 'real', 18, 3, 11, { ok: 18, discarded: 4, timeout: 0 }),
  ];
  const info = d => ({ params: '51M', frames: String(d.frames), episodes: String(d.episodes), backbone: 'resnet18', chunk: '100', n_steps: '100', dim: '512' });
  const t = NOW.getTime() / 1000;
  const RUNS = [
    { name: 'act_pickplace_v3', checkpoints: ck(1), meta: { dataset: 'so101_pickplace', steps: 20000, batch: 16, gpu_pct: 80 }, loss: curve(6800, 200, 11, 0.052, DS[0].frames, 16), info: info(DS[0]), active: true, failed: false, mtime: t - 60, path: 'outputs\\act_pickplace_v3' },
    { name: 'act_pickplace_v2', checkpoints: ck(4), meta: { dataset: 'so101_pickplace', steps: 20000, batch: 16 }, loss: curve(20000, 200, 12, 0.058, DS[0].frames, 16), info: info(DS[0]), active: false, failed: false, mtime: t - 86400, path: 'outputs\\act_pickplace_v2' },
    { name: 'act_stack_v1', checkpoints: ck(2), meta: { dataset: 'so101_stack', steps: 10000, batch: 16 }, loss: curve(10000, 200, 13, 0.081, DS[1].frames, 16), info: info(DS[1]), active: false, failed: false, mtime: t - 3 * 86400, path: 'outputs\\act_stack_v1' },
  ];
  const res = (date, run, step, sc, n, wins, seed) => ({ date, rate: wins / n, successes: wins, episodes: n, total: n, checkpoint: `outputs\\${run}\\checkpoints\\${step}\\pretrained_model`, scenario: sc, robot: 'sim', max_seconds: 20, per_episode: perEp(n, wins, seed), file: `${date.replace(/[-:]/g, '')}.json` });
  const RESULTS = [
    res('2026-12-09T18:40:12', 'act_pickplace_v2', '020000', 'pickplace', 20, 16, 21),
    res('2026-12-09T17:55:03', 'act_pickplace_v2', '010000', 'pickplace', 20, 9, 22),
    res('2026-12-07T21:12:47', 'act_stack_v1', '010000', 'stack', 20, 7, 23),
  ];
  const log = ['INFO 2026-12-10 14:31:40 ot_train.py:301 step:6K smpl:109K ep:247 epch:2.24 loss:0.112 grdn:7.912 lr:1.0e-05 updt_s:0.452 data_s:0.003',
    'Training:  34%|███▍      | 6800/20000 [51:50<1:39:12,  2.22step/s]'];
  return {
    mode: 'sim', gpuPct: 80,
    custom: { cup_on_coaster: { label: 'Cup on the coaster', task: 'Pick up the cup and put it on the coaster', goal: 'Put the cup on the cork coaster.', sim: false, custom: true } },
    pose: { leader: [12, -18, 34, 52, 0, 24], follower: [-15, -10, 22, 48, 0, 60] },
    target: {}, moved: Date.now(),
    status() { return { v: 5, gpu: { name: 'NVIDIA GeForce RTX 2060', mem_used: 4710, mem_total: 6144, util: 96 }, mode: this.mode,
      job: { state: 'running', kind: 'train', params: { run: 'act_pickplace_v3', dataset: 'so101_pickplace' }, control: { gpu_pct: this.gpuPct }, returncode: null, elapsed: 3110, progress: { done: 6800, total: 20000 }, log } }; },
    datasets: DS, runs: RUNS, results: RESULTS,
  };
}

// slow manual moves, like the real arm (about 60 deg/s), so the rendered model visibly travels
function stepPose(S) {
  const dt = (Date.now() - S.moved) / 1000; S.moved = Date.now();
  for (const [arm, tg] of Object.entries(S.target)) S.pose[arm] = S.pose[arm].map((v, i) => tg[i] == null ? v : v + Math.max(-60 * dt, Math.min(60 * dt, tg[i] - v)));
}
const JN = ['shoulder_pan', 'shoulder_lift', 'elbow_flex', 'wrist_flex', 'wrist_roll', 'gripper'];
const arm = (S, role) => ({ state: 'ok', calibrated: true, units: S.pose[role].map(v => +v.toFixed(1)), detail: `Połączone, ${role === 'leader' ? 'COM3' : 'COM4'}, wszystkie 6 serw odpowiada.` });
const diag = (S, role) => ({ motors: JN.map((j, i) => ({ id: i + 1, joint: j, ok: true, units: S.pose[role][i], raw: Math.round(2048 + S.pose[role][i] * 11.38), temp: [34, 38, 41, 36, 33, 35][i], volt: role === 'leader' ? 5.1 : 12.1,
  load: [3, 18, 12, 6, 1, 4][i], current_ma: [20, 160, 110, 50, 10, 30][i], torque: role === 'follower', p: 16, i: 0, d: 32, accel: 254, torque_limit: 100, errors: [] })) });

export async function mockApi(page, S) {
  await page.clock.install({ time: NOW });
  await page.route('**/api/**', async route => {
    const req = route.request(), u = new URL(req.url()), p = u.pathname, body = req.postData() ? JSON.parse(req.postData()) : {};
    const json = o => route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(o) });
    if (p === '/api/render') return route.continue();  // the real SO-101 model from the running panel
    if (p === '/api/scenarios') {  // built-in tasks from the panel, plus fixed custom ones (local tasks/ files are left out)
      const r = await (await route.fetch()).json(); const tasks = Object.fromEntries(Object.entries(r.tasks).filter(([, v]) => !v.custom));
      return json({ tasks: { ...tasks, ...S.custom }, broken: {}, dir: 'tasks' });
    }
    if (req.method() === 'POST') {
      if (p === '/api/config' && body.mode) S.mode = body.mode;
      if (p === '/api/train/control' && body.gpu_pct) S.gpuPct = body.gpu_pct;
      if (p === '/api/arm' && body.move) { stepPose(S); S.target[body.arm] = JN.map(j => body.move[j]); }
      if (p === '/api/task/create') S.custom[body.id] = { label: body.label || body.id, task: body.task, goal: body.goal, sim: !!body.sim, custom: true };
      return json({ ok: true });
    }
    stepPose(S);
    const routes = { '/api/status': () => S.status(), '/api/arms': () => ({ leader: arm(S, 'leader'), follower: arm(S, 'follower') }),
      '/api/arm/diag': () => diag(S, u.searchParams.get('arm')), '/api/datasets': () => S.datasets, '/api/runs': () => S.runs, '/api/results': () => S.results,
      '/api/config': () => ({ config: { mode: S.mode, lang: 'en', leader_port: 'COM3', follower_port: 'COM4', leader_id: 'leader', follower_id: 'follower', cam_front: 0, cam_wrist: 1, cam_width: 640, cam_height: 480, cam_fps: 30, max_step: 10, follower_p: 16, follower_i: 0, follower_d: 32 },
        ports: [{ device: 'COM3', desc: 'USB Serial Device' }, { device: 'COM4', desc: 'USB Serial Device' }] }) };
    return routes[p] ? json(routes[p]()) : json({ error: 'not in demo' });
  });
}

// ---- the panel itself, started from the repo's Python (venv in .venv/ or in the repo root)
export function startPanel() {
  const py = process.env.PYTHON || ['.venv/Scripts/python.exe', '.venv/bin/python', 'Scripts/python.exe', 'bin/python'].map(p => join(ROOT, p)).find(existsSync) || 'python';
  const proc = spawn(py, [join(ROOT, 'panel', 'server.py'), '--no-browser'], { cwd: ROOT });
  return new Promise((resolve, reject) => {
    let out = '';
    const timer = setTimeout(() => reject(new Error('panel did not start:\n' + out)), 60000);
    const read = d => { out += d; const m = out.match(/http:\/\/127\.0\.0\.1:\d+/); if (m) { clearTimeout(timer); resolve({ url: m[0], stop }); } };
    // a Windows venv python.exe is a launcher with the real interpreter as its child: end the whole tree
    const stop = () => process.platform === 'win32' ? spawnSync('taskkill', ['/PID', String(proc.pid), '/T', '/F']) : proc.kill();
    proc.stdout.on('data', read); proc.stderr.on('data', read); proc.on('exit', c => reject(new Error(`panel exited (${c}):\n${out}`)));
  });
}

// waits until the page is fully drawn: no requests in flight, fonts loaded, every image (including arm renders) decoded
export async function settle(page) {
  await page.waitForLoadState('networkidle').catch(() => {});
  await page.evaluate(async () => {
    await document.fonts.ready;
    const imgs = () => [...document.images].filter(i => i.offsetParent && !(i.complete && i.naturalWidth > 1));
    for (let k = 0; k < 100 && imgs().length; k++) await new Promise(r => setTimeout(r, 100));
  });
  await page.waitForTimeout(300);
}

export const FREEZE = '*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important}';
