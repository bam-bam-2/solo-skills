#!/usr/bin/env node
// 스레드 연작(타래)을 공식 API로 순서대로 올린다. 기본은 미리보기이고 --go 를 붙여야 올라간다.
//
//   node publish-thread.mjs draft.txt          나뉜 편과 글자 수만 본다
//   node publish-thread.mjs draft.txt --go     실제로 올린다
//
// 원고 형식: "━━━ 1 ━━━" 같은 구분선으로 편을 나눈다. 제목에 '댓글'이 들어간 블록은 첫 글에 다는 댓글이 된다.
// 토큰: 환경변수 THREADS_TOKEN (threads_basic, threads_content_publish 권한)
//
// 중간에 끊기면 draft.txt.published.json 에 어디까지 올렸는지 남는다. 같은 명령을 다시 돌리면 그 다음 편부터 이어 올린다.
import { existsSync, readFileSync, writeFileSync } from 'node:fs';

const args = process.argv.slice(2);
const GO = args.includes('--go');
const file = args.find(a => !a.startsWith('--'));
if (!file) { console.error('사용: node publish-thread.mjs <원고.txt> [--go]'); process.exit(2); }

const API = process.env.THREADS_API_BASE || 'https://graph.threads.com/v1.0';
const POLL_MS = Number(process.env.THREADS_POLL_MS || 3000);
const GAP_MS = Number(process.env.THREADS_GAP_MS || 5000);
const LIMIT = 500;

// 이모지는 UTF-8 바이트 수로 센다 (스레드 API 기준)
const seg = new Intl.Segmenter('ko', { granularity: 'grapheme' });
const count = t => [...seg.segment(t)].reduce((n, { segment }) =>
  n + (/\p{Extended_Pictographic}/u.test(segment) ? Buffer.byteLength(segment) : segment.length), 0);

const raw = readFileSync(file, 'utf8').replace(/\r\n/g, '\n');
const blocks = [];
const re = /━{3,}[ \t]*(.+?)[ \t]*━{3,}\n([\s\S]*?)(?=━{3,}|$)/g;
for (let m; (m = re.exec(raw)) !== null;) blocks.push({ head: m[1], body: m[2].trim() });
if (!blocks.length) { console.error('"━━━ 1 ━━━" 형식의 구분선을 찾지 못했습니다.'); process.exit(2); }
const posts = blocks.filter(b => !b.head.includes('댓글') && b.body).map(b => b.body);
const comment = blocks.find(b => b.head.includes('댓글'))?.body || null;

console.log(`본문 ${posts.length}편${comment ? ' + 첫 댓글 1개' : ''}`);
let bad = 0;
[...posts, ...(comment ? [comment] : [])].forEach((t, i) => {
  const n = count(t);
  if (n > LIMIT) bad++;
  console.log(`\n[${i < posts.length ? i + 1 : '첫 댓글'}] ${n}자${n > LIMIT ? '  <- 500자를 넘습니다' : ''}\n${t}`);
});
if (bad) { console.error(`\n500자를 넘는 편이 ${bad}개 있습니다. 줄인 다음 다시 하세요.`); process.exit(1); }
if (!GO) { console.log('\n미리보기입니다. 올리려면 --go 를 붙이세요.'); process.exit(0); }

const TOKEN = process.env.THREADS_TOKEN;
if (!TOKEN) { console.error('THREADS_TOKEN 환경변수가 없습니다.'); process.exit(2); }

const sleep = ms => new Promise(r => setTimeout(r, ms));
async function call(path, params, method = 'GET') {
  const q = new URLSearchParams({ ...params, access_token: TOKEN });
  const r = method === 'GET' ? await fetch(`${API}${path}?${q}`) : await fetch(`${API}${path}`, { method, body: q });
  const j = await r.json().catch(() => ({}));
  if (!r.ok || j.error) throw new Error(j.error?.message || `HTTP ${r.status}`);
  return j;
}

const statePath = `${file}.published.json`;
const state = existsSync(statePath) ? JSON.parse(readFileSync(statePath, 'utf8')) : { ids: [], comment: null };
const save = () => writeFileSync(statePath, JSON.stringify(state, null, 1));

async function post(text, replyTo) {
  const c = await call('/me/threads', { media_type: 'TEXT', text, ...(replyTo ? { reply_to_id: replyTo } : {}) }, 'POST');
  // 컨테이너가 준비될 때까지 기다린다. 준비 전에 발행하면 실패하거나 편이 빠진다.
  for (let i = 0; ; i++) {
    await sleep(POLL_MS);
    const s = await call(`/${c.id}`, { fields: 'status,error_message' });
    if (s.status === 'FINISHED') break;
    if (s.status === 'ERROR' || s.status === 'EXPIRED') throw new Error(s.error_message || s.status);
    if (i >= 20) throw new Error('준비가 끝나지 않습니다 (1분 넘음)');
  }
  return (await call('/me/threads_publish', { creation_id: c.id }, 'POST')).id;
}

const me = await call('/me', { fields: 'id,username' });
console.log(`\n@${me.username} 계정에 올립니다.${state.ids.length ? ` ${state.ids.length}편은 이미 올라가 있어서 그 다음부터 합니다.` : ''}`);
try {
  for (let i = state.ids.length; i < posts.length; i++) {
    state.ids.push(await post(posts[i], state.ids[i - 1]));
    save();
    console.log(`  ${i + 1}/${posts.length} 올림`);
    if (i < posts.length - 1) await sleep(GAP_MS);
  }
  if (comment && !state.comment) { state.comment = await post(comment, state.ids[0]); save(); console.log('  첫 댓글 올림'); }
} catch (e) {
  save();
  console.error(`\n멈췄습니다: ${e.message}\n같은 명령을 다시 돌리면 ${state.ids.length + 1}편부터 이어 올립니다. 그 전에 계정에서 마지막 편이 올라갔는지 눈으로 확인하세요.`);
  process.exit(1);
}
const first = await call(`/${state.ids[0]}`, { fields: 'permalink' });
console.log(`\n끝났습니다: ${first.permalink}`);
