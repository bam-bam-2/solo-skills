#!/usr/bin/env node
// 내 스레드 글과 성과를 공식 API로 전부 받아 JSON 한 파일로 저장한다. 읽기만 한다.
//
//   THREADS_TOKEN=... node fetch_posts.mjs [저장할 파일]      (threads_basic, threads_manage_insights 권한)
//
// 다시 돌리면 새 글을 더하고, 최근 30일 글의 성과를 새로 읽는다. 전부 새로 읽으려면 --all 을 붙인다.
import { copyFileSync, existsSync, readFileSync, writeFileSync } from 'node:fs';

const TOKEN = process.env.THREADS_TOKEN;
if (!TOKEN) { console.error('THREADS_TOKEN 환경변수가 없습니다.'); process.exit(2); }
const API = process.env.THREADS_API_BASE || 'https://graph.threads.com/v1.0';
const args = process.argv.slice(2);
const ALL = args.includes('--all');
const FIELDS = 'id,text,timestamp,media_type,permalink,is_quote_post';
const METRICS = ['views', 'likes', 'replies', 'reposts', 'quotes', 'shares'];
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function get(url, tries = 4) {
  for (let i = 1; ; i++) {
    try {
      const r = await fetch(url);
      const j = await r.json();
      if (!r.ok || j.error) throw Object.assign(new Error(j.error?.message || `HTTP ${r.status}`), { code: j.error?.code || r.status });
      return j;
    } catch (e) {
      if (i >= tries || e.code === 190) throw e;      // 190 = 토큰 만료. 다시 해도 안 된다.
      await sleep(1000 * 2 ** i);
    }
  }
}
const link = (path, params) => `${API}${path}?${new URLSearchParams({ ...params, access_token: TOKEN })}`;

const me = await get(link('/me', { fields: 'username' }));
const out = args.find(a => !a.startsWith('--')) || `threads-${me.username}.json`;
const old = existsSync(out) ? new Map(JSON.parse(readFileSync(out, 'utf8')).map(p => [p.id, p])) : new Map();

const posts = [];
for (let url = link('/me/threads', { fields: FIELDS, limit: 100 }); url;) {
  const page = await get(url);
  posts.push(...page.data);
  console.error(`글 ${posts.length}편 읽음`);
  url = page.paging?.next;
}
const mine = posts.filter(p => p.media_type !== 'REPOST_FACADE');       // 남의 글을 다시 올린 것은 뺀다
const fresh = Date.now() - 30 * 864e5;
let failed = 0;
for (let i = 0; i < mine.length; i += 20) {
  await Promise.all(mine.slice(i, i + 20).map(async p => {
    const had = old.get(p.id);
    if (!ALL && had?.views !== undefined && Date.parse(p.timestamp) < fresh) { for (const m of METRICS) p[m] = had[m]; return; }
    try {
      const r = await get(link(`/${p.id}/insights`, { metric: METRICS.join(',') }));
      for (const m of r.data) p[m.name] = m.values?.[0]?.value ?? m.total_value?.value ?? null;
    } catch (e) {
      if (e.code === 190) throw e;
      failed++;                                                          // 0으로 채우지 않는다. 0과 '못 읽음'은 다르다.
      for (const m of METRICS) p[m] = had?.[m] ?? null;
    }
  }));
  await sleep(300);
}
if (existsSync(out)) copyFileSync(out, out + '.bak');
writeFileSync(out, JSON.stringify(mine, null, 1));
console.log(`@${me.username} 글 ${mine.length}편을 ${out} 에 저장했습니다.${failed ? ` 성과를 못 읽은 글 ${failed}편은 빈 값입니다.` : ''}`);
