#!/usr/bin/env node
// 웹사이트를 실제로 조작하면서 한 장씩 찍어 소개 영상을 만든다. 화면 녹화 프로그램을 쓰지 않는다.
//
//   node demo.mjs demo.json --check            빨리 훑어 장면 모음(demo-check.png)만 만든다
//   node demo.mjs demo.json --out demo.mp4     끝까지 만든다
//
// 준비: 지금 폴더에서  npm i playwright && npx playwright install chromium   그리고 ffmpeg
// 한 장 찍을 때마다 화면 속 시계를 1/30초씩만 보낸다. 그래서 컴퓨터가 느려도 움직임이 끊기지 않는다.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';

const argv = process.argv.slice(2);
const outAt = argv.indexOf('--out');
const file = argv.find((a, i) => !a.startsWith('--') && (outAt < 0 || i !== outAt + 1));
if (!file) { console.error('사용법: node demo.mjs demo.json [--check] [--out demo.mp4]'); process.exit(2); }
let chromium;
try { ({ chromium } = createRequire(join(process.cwd(), 'x.js'))('playwright')); }
catch { console.error('playwright가 없습니다. 지금 폴더에서: npm i playwright && npx playwright install chromium'); process.exit(2); }

const cfg = JSON.parse(readFileSync(file, 'utf8'));
const here = dirname(resolve(file));
const CHECK = argv.includes('--check');
const FPS = cfg.fps || 30, SKIP = CHECK ? 6 : 1;      // 훑어볼 때도 시간은 똑같이 보내고 여섯 장에 한 장만 찍는다
const OUT = resolve(outAt >= 0 ? argv[outAt + 1] : 'demo.mp4');
const BAR = 56;
const L = {   // cap: 자막 자리, win: 브라우저 창 자리 [x, y, 너비, 높이]
  '9:16': { w: 1080, h: 1920, cap: [60, 290, 960, 240], win: [60, 570, 960, 1010], dpr: 2, size: 64 },
  '1:1': { w: 1080, h: 1080, cap: [50, 40, 980, 180], win: [60, 240, 960, 790], dpr: 2, size: 52 },
  '16:9': { w: 1920, h: 1080, cap: [120, 40, 1680, 130], win: [240, 190, 1440, 836], dpr: 1.5, size: 56 },
}[cfg.size || '9:16'];
if (!L) { console.error('size는 9:16, 1:1, 16:9 가운데 하나입니다.'); process.exit(2); }
const [wx, wy, ww, wh] = L.win;
const vw = cfg.viewport || Math.round(ww / L.dpr), dpr = ww / vw, vh = Math.round((wh - BAR) / dpr);
const C = { bg: cfg.background || '#101218', fg: cfg.color || '#ffffff', hi: cfg.accent || '#ffd84d' };
const FONT = cfg.font || '-apple-system, "Apple SD Gothic Neo", Pretendard, "Noto Sans KR", sans-serif';
const dir = mkdtempSync(join(tmpdir(), 'demo-'));
const browser = await chromium.launch();

// ---------- 화면 안에서 도는 코드 ----------
function overlay({ accent, hide }) {
  if (window.top !== window) return;
  const make = () => {
    if (window.__demo) return;
    if (hide.length) { const s = document.createElement('style'); s.textContent = hide.join(',') + '{display:none!important}'; document.head.append(s); }
    const host = document.createElement('div');
    host.setAttribute('popover', 'manual');       // 대화상자보다 위에 그려지도록
    host.style.cssText = 'position:fixed;inset:0;width:100vw;height:100vh;margin:0;padding:0;border:0;background:none;overflow:hidden;pointer-events:none;display:block';
    const root = host.attachShadow({ mode: 'closed' });
    root.innerHTML = `<div style="position:absolute;border-radius:50%;border:3px solid ${accent};background:${accent}40;transform:translate(-50%,-50%);opacity:0"></div>
      <svg width="26" height="26" viewBox="0 0 24 24" style="position:absolute;filter:drop-shadow(0 1px 2px #0008)"><path d="M4 2l15 11.2-6.6.9 3.9 7-2.9 1.6-3.8-7.1L4 20z" fill="#111" stroke="#fff" stroke-width="1.6" stroke-linejoin="round"/></svg>`;
    document.documentElement.append(host);
    const [ring, cur] = root.children, held = new WeakMap();
    window.__demo = ({ x, y, r, dt }) => {
      if (host.showPopover && (!host.matches(':popover-open') || document.querySelector('dialog[open]'))) { if (host.matches(':popover-open')) host.hidePopover(); host.showPopover(); }
      cur.style.left = x - 4 + 'px'; cur.style.top = y - 2 + 'px';
      ring.style.cssText += `;left:${x}px;top:${y}px;width:${16 + r * 46}px;height:${16 + r * 46}px;opacity:${r < 0 ? 0 : 1 - r}`;
      if (dt) for (const a of document.getAnimations()) {      // CSS 움직임도 같은 만큼만 보낸다
        if (a.timeline !== document.timeline) continue;
        const end = a.effect?.getComputedTiming().endTime ?? 0;
        if (!held.has(a)) { if (a.playState !== 'running') continue; a.pause(); held.set(a, Math.min(Number(a.currentTime) || 0, a instanceof CSSTransition ? 0 : Infinity)); }
        const t = held.get(a) + dt;
        if (t >= end) { held.delete(a); a.finish(); } else { a.currentTime = t; held.set(a, t); }
      }
    };
  };
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', make) : make();
}

// ---------- 찍기 ----------
const ctx = await browser.newContext({
  viewport: { width: vw, height: vh }, deviceScaleFactor: dpr, locale: cfg.locale || 'ko-KR', timezoneId: cfg.timezone || 'Asia/Seoul',
  colorScheme: cfg.colorScheme || 'light', ...(cfg.storage ? { storageState: resolve(here, cfg.storage) } : {}),
});
await ctx.addInitScript(overlay, { accent: C.hi, hide: cfg.hide || [] });
const page = await ctx.newPage();
const FREEZE = !cfg.realtime;
if (FREEZE) await page.clock.install();
const freeze = async () => { if (FREEZE) await page.clock.pauseAt(await page.evaluate(() => Date.now()) + 60); };
const cur = { x: vw * 0.55, y: vh * 0.75 };
let n = 0;
async function frame(r = -1) {
  if (FREEZE) await page.clock.runFor(Math.round(1000 / FPS));
  await page.evaluate(a => window.__demo?.(a), { ...cur, r, dt: FREEZE ? 1000 / FPS : 0 });
  if (n % SKIP === 0) await page.screenshot({ path: join(dir, `f${String(n / SKIP).padStart(5, '0')}.jpg`), type: 'jpeg', quality: 95, animations: 'allow', caret: 'initial' });
  n++;
}
const frames = sec => Math.max(1, Math.round(sec * FPS));
const ease = p => (p < 0.5 ? 4 * p ** 3 : 1 - (-2 * p + 2) ** 3 / 2);

async function scroll(px, sec = 0.8, inside) {
  let done = 0;
  for (let i = 1, k = frames(sec); i <= k; i++) {
    const to = Math.round(px * ease(i / k));
    await page.evaluate(([s, d]) => (s ? document.querySelector(s) : window).scrollBy({ top: d, behavior: 'instant' }), [inside || null, to - done]);
    done = to; await frame();
  }
}
// 대상: "선택자" | [x, y] | ["선택자", 가로 비율, 세로 비율]
async function spot(target) {
  if (Array.isArray(target) && typeof target[0] === 'number') return { x: target[0], y: target[1] };
  const [sel, fx = 0.5, fy = 0.5] = [].concat(target), el = page.locator(sel).first();
  await el.waitFor({ state: 'visible', timeout: 10000 }).catch(() => { throw new Error(`화면에서 찾지 못했습니다: ${sel}`); });
  let b = await el.boundingBox();
  if (b.y < 0 || b.y + Math.min(b.height, vh) > vh + 1) { await scroll(b.y + Math.min(b.height, vh) / 2 - vh / 2, 0.7); b = await el.boundingBox(); }
  return { x: b.x + b.width * fx, y: b.y + b.height * fy };
}
async function glide(to, sec) {
  const from = { ...cur }, far = Math.hypot(to.x - from.x, to.y - from.y), k = frames(sec ?? Math.min(0.9, 0.35 + far / 1200));
  for (let i = 1; i <= k; i++) { const p = ease(i / k); cur.x = from.x + (to.x - from.x) * p; cur.y = from.y + (to.y - from.y) * p; await page.mouse.move(cur.x, cur.y); await frame(); }
}
async function click() {
  await page.mouse.down(); await frame(0); await page.mouse.up();
  for (let i = 1, k = frames(0.4); i <= k; i++) await frame(i / k);
}
async function step(s) {
  if ('move' in s) return glide(await spot(s.move), s.sec);
  if ('click' in s) { await glide(await spot(s.click), s.sec); return click(); }
  if ('drag' in s) {
    await glide(await spot(s.drag[0])); await page.mouse.down(); await frame();
    await glide(await spot(s.drag[1]), s.sec ?? 1); await page.mouse.up(); return frame();
  }
  if ('type' in s) {
    if (s.into) { await glide(await spot(s.into)); await click(); }
    for (const ch of s.type) { await page.keyboard.insertText(ch); for (let i = 0; i < frames(s.each ?? 0.07); i++) await frame(); }
    return;
  }
  if ('key' in s) { await page.keyboard.press(s.key); return frame(); }
  if ('upload' in s) { await page.locator(s.into || 'input[type=file]').first().setInputFiles(resolve(here, s.upload)); return frame(); }
  if ('scroll' in s) return scroll(s.scroll, s.sec ?? 1, s.in);
  if ('waitFor' in s) {      // 불러오는 동안은 찍지 않는다
    if (FREEZE) await page.clock.resume();
    await page.locator(s.waitFor).first().waitFor({ state: 'visible', timeout: 30000 });
    return freeze();
  }
  if ('wait' in s) { for (let i = 0; i < frames(s.wait); i++) await frame(); return; }
  throw new Error('모르는 단계입니다: ' + JSON.stringify(s));
}

const caps = [];
try {
  await page.goto(/^https?:/.test(cfg.url) ? cfg.url : 'file://' + resolve(here, cfg.url), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready.then(() => 0));
  await page.waitForTimeout(cfg.settle ?? 800);
  await freeze();
  await page.mouse.move(cur.x, cur.y);
  for (const sc of cfg.scenes) {
    const from = n;
    for (const s of sc.steps || [{ wait: 2 }]) await step(s);
    for (let i = 0; i < frames(sc.hold ?? 0.6); i++) await frame();
    if (sc.caption) caps.push({ text: sc.caption, from: from / FPS, to: n / FPS });
  }

  // ---------- 창틀, 자막, 끝 화면 ----------
  const esc = t => t.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/\*([^*]+)\*/g, `<b style="color:${C.hi}">$1</b>`).replace(/\n/g, '<br>');
  const stage = await (await browser.newContext({ viewport: { width: L.w, height: L.h } })).newPage();
  const draw = async (name, html, clear) => {
    await stage.setContent(`<style>*{box-sizing:border-box;margin:0}body{font-family:${FONT};color:${C.fg};word-break:keep-all;overflow:hidden}b{font-weight:inherit}</style>${html}`);
    await stage.evaluate(() => document.fonts.ready.then(() => 0));
    await stage.screenshot({ path: join(dir, name), omitBackground: clear });
  };
  await draw('frame.png', `<div style="position:absolute;left:${wx}px;top:${wy}px;width:${ww}px;height:${wh}px;border-radius:20px;box-shadow:0 0 0 4000px ${C.bg}"></div>
    <div style="position:absolute;left:${wx}px;top:${wy}px;width:${ww}px;height:${BAR}px;border-radius:20px 20px 0 0;background:#2b2e36;display:flex;align-items:center;justify-content:center;font-size:22px;color:#c9ccd4">
      <span style="position:absolute;left:24px;display:flex;gap:10px">${['#ff5f57', '#febc2e', '#28c840'].map(c => `<i style="width:15px;height:15px;border-radius:50%;background:${c}"></i>`).join('')}</span>${esc(cfg.title || '')}</div>`, true);
  for (const [i, c] of caps.entries())
    await draw(`cap${i}.png`, `<div style="position:absolute;left:${L.cap[0]}px;top:${L.cap[1]}px;width:${L.cap[2]}px;height:${L.cap[3]}px;display:flex;align-items:center;justify-content:center;text-align:center;font-size:${L.size}px;font-weight:800;line-height:1.3"><div>${esc(c.text)}</div></div>`, true);
  const endSec = cfg.end ? cfg.end.sec || 2.6 : 0;
  if (cfg.end) await draw('end.png', `<div style="position:absolute;inset:0;background:${C.bg};display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;gap:28px;padding:80px">
      <div style="font-size:${L.size * 1.5}px;font-weight:800">${esc(cfg.end.name || '')}</div><div style="font-size:${L.size * 0.75}px">${esc(cfg.end.line || '')}</div>
      <div style="font-size:${L.size * 0.6}px;line-height:1.7;opacity:.85">${(cfg.end.points || []).map(esc).join('<br>')}</div>
      <div style="font-size:${L.size * 0.7}px;font-weight:700;color:${C.hi}">${esc(cfg.end.url || '')}</div></div>`, false);

  // ---------- 합치기 ----------
  const body = n / FPS, total = body + endSec, rate = String(FPS / SKIP), img = f => ['-loop', '1', '-framerate', rate, '-t', String(total), '-i', join(dir, f)];
  const inputs = ['-framerate', rate, '-i', join(dir, 'f%05d.jpg'), ...img('frame.png'), ...caps.flatMap((_, i) => img(`cap${i}.png`)), ...(cfg.end ? img('end.png') : [])];
  const g = [`color=c=black:s=${L.w}x${L.h}:r=${rate}:d=${total},format=gbrp[bg]`, `[0:v]scale=${ww}:${wh - BAR}:flags=lanczos,setsar=1,tpad=stop_mode=clone:stop_duration=${endSec + 1}[v]`,
    `[bg][v]overlay=${wx}:${wy + BAR}:format=gbrp:shortest=0[p0]`, '[p0][1:v]overlay=0:0:format=gbrp[p1]'];
  let last = 'p1';
  caps.forEach((c, i) => {
    g.push(`[${i + 2}:v]format=rgba,fade=t=in:st=${c.from}:d=0.2:alpha=1,fade=t=out:st=${Math.max(c.from, c.to - 0.2)}:d=0.2:alpha=1[c${i}]`, `[${last}][c${i}]overlay=0:0:format=gbrp:enable='between(t,${c.from},${c.to})'[q${i}]`);
    last = `q${i}`;
  });
  if (cfg.end) { g.push(`[${caps.length + 2}:v]format=rgba,fade=t=in:st=${body}:d=0.35:alpha=1[e]`, `[${last}][e]overlay=0:0:format=gbrp:enable='gte(t,${body})'[z]`); last = 'z'; }
  g.push(`[${last}]scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[out]`);
  const video = CHECK ? join(dir, 'check.mp4') : OUT;
  execFileSync('ffmpeg', ['-nostdin', '-y', '-v', 'error', ...inputs, '-filter_complex', g.join(';'), '-map', '[out]', '-t', String(total), '-c:v', 'libx264', '-crf', '18', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', video], { stdio: 'inherit' });
  if (CHECK) {
    const png = OUT.replace(/\.mp4$/, '') + '-check.png', cols = 5, count = Math.ceil(total);
    execFileSync('ffmpeg', ['-nostdin', '-y', '-v', 'error', '-i', video, '-vf', `fps=1,scale=${L.w > L.h ? 480 : 300}:-2,tile=${cols}x${Math.ceil(count / cols)}:padding=8:color=white`, '-frames:v', '1', png], { stdio: 'inherit' });
    console.log(`장면 모음: ${png}`);
  } else console.log(`영상: ${OUT}`);
  console.log(`길이 ${total.toFixed(1)}초, ${L.w}x${L.h}`);
  caps.forEach((c, i) => console.log(`  ${i + 1}. ${c.from.toFixed(1)}~${c.to.toFixed(1)}초  ${c.text.replace(/\n/g, ' ')}`));
} catch (e) {
  console.error(`멈췄습니다 (${(n / FPS).toFixed(1)}초 지점): ${e.message.split('\n')[0]}`);
  process.exitCode = 1;
} finally {
  await browser.close();
  rmSync(dir, { recursive: true, force: true });
}
