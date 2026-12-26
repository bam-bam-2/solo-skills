#!/usr/bin/env node
// 관심 있는 곳의 새 글을 모아 state/new-날짜.json 으로 저장한다. (RSS / Atom)
//
//   node collect.mjs [작업 폴더]
//
// 작업 폴더의 feeds.txt 에 피드 주소를 한 줄에 하나씩 적는다. # 으로 시작하는 줄은 건너뛴다.
// 한 번 본 글은 state/seen.json 에 적어 두고 다음 날 다시 싣지 않는다.
import { mkdirSync, existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const dir = process.argv[2] || '.';
const state = join(dir, 'state');
mkdirSync(state, { recursive: true });
const today = new Date().toLocaleDateString('sv-SE', { timeZone: process.env.BRIEF_TZ || 'Asia/Seoul' });
const feeds = readFileSync(join(dir, 'feeds.txt'), 'utf8').split('\n').map(s => s.trim()).filter(s => s && !s.startsWith('#'));
const seenPath = join(state, 'seen.json');
const known = new Set(existsSync(seenPath) ? JSON.parse(readFileSync(seenPath, 'utf8')) : []);
const UA = { 'user-agent': 'daily-brief-bot (personal reader)' };

const decode = s => s.replace(/<!\[CDATA\[([\s\S]*?)\]\]>/g, '$1').replace(/&lt;/g, '<').replace(/&gt;/g, '>')
  .replace(/&quot;/g, '"').replace(/&#(\d+);/g, (_, n) => String.fromCodePoint(+n)).replace(/&#x([0-9a-f]+);/gi, (_, n) => String.fromCodePoint(parseInt(n, 16)))
  .replace(/&apos;/g, "'").replace(/&nbsp;/g, ' ').replace(/&amp;/g, '&');
const strip = h => decode(decode(h).replace(/<(script|style|nav|header|footer)[\s\S]*?<\/\1>/gi, ' ').replace(/<[^>]+>/g, ' ')).replace(/\s+/g, ' ').trim();
const pick = (xml, ...tags) => { for (const t of tags) { const m = xml.match(new RegExp(`<${t}(?:\\s[^>]*)?>([\\s\\S]*?)</${t}>`, 'i')); if (m) return m[1]; } return ''; };
const get = async url => { const r = await fetch(url, { headers: UA, signal: AbortSignal.timeout(20000) }); if (!r.ok) throw new Error(`HTTP ${r.status}`); return r.text(); };

const items = [];
let broken = 0;
for (const feed of feeds) {
  try {
    const xml = await get(feed);
    const source = strip(pick(xml.replace(/<(item|entry)[\s>][\s\S]*/i, ''), 'title')) || new URL(feed).host;
    for (const [entry] of xml.matchAll(/<(item|entry)[\s>][\s\S]*?<\/\1>/gi)) {
      const link = decode(pick(entry, 'link')
        || entry.match(/<link[^>]*rel=["']alternate["'][^>]*href=["']([^"']+)/i)?.[1]
        || entry.match(/<link[^>]*href=["']([^"']+)/i)?.[1] || '').trim();
      if (!/^https?:/.test(link) || known.has(link)) continue;
      known.add(link);
      items.push({ source, title: strip(pick(entry, 'title')), url: link, date: strip(pick(entry, 'pubDate', 'published', 'updated', 'dc:date')),
        body: strip(pick(entry, 'content:encoded', 'content', 'description', 'summary')).slice(0, 12000) });
    }
  } catch (e) { broken++; console.error(`읽지 못함: ${feed} (${e.message})`); }
}
// 피드에 요약만 있으면 원문을 읽어 온다
for (const it of items.slice(0, 60)) {
  if (it.body.length >= 600) continue;
  try { const page = strip(await get(it.url)); if (page.length > it.body.length) it.body = page.slice(0, 12000); } catch { /* 요약만 쓴다 */ }
}
// 전부 못 읽었으면 저장하지 않는다. 저장하면 오늘은 '새 글 없음'으로 굳어 버린다.
if (feeds.length && broken === feeds.length) { console.error('피드를 하나도 읽지 못했습니다.'); process.exit(1); }
writeFileSync(join(state, `new-${today}.json`), JSON.stringify(items, null, 1));
writeFileSync(seenPath, JSON.stringify([...known].slice(-5000)));
console.log(items.length);
console.error(`새 글 ${items.length}건, 피드 ${feeds.length}곳${broken ? ` (못 읽은 곳 ${broken})` : ''}`);
