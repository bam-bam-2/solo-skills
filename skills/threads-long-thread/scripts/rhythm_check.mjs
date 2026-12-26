#!/usr/bin/env node
// 초안의 줄 길이와 말끝이 "내가 직접 쓴 글"과 얼마나 다른지 잰다.
//
//   node rhythm_check.mjs baseline my_posts.json > my_baseline.json     내 글로 기준을 만든다 (50편 이상 권장)
//   node rhythm_check.mjs draft.json --baseline my_baseline.json        초안을 기준과 견준다
//   node rhythm_check.mjs draft.json                                    숫자만 본다
//
// 입력은 글 한 편이 문자열 하나인 JSON 배열이다. API에서 받은 [{ "text": "..." }] 꼴도 된다.
//
// 줄을 이어 붙여 산문처럼 만들면 숫자는 좋아지지만 스레드 호흡은 죽는다. 그래서 문장 길이가 아니라 줄 길이 분포로 잰다.
// 남의 계정을 기준으로 쓰지 않는다. 잘 되는 계정이라도 줄 끊는 버릇은 사람마다 정반대일 수 있다.
import { readFileSync } from 'node:fs';

const BANDS = [['1-5', 5], ['6-10', 10], ['11-15', 15], ['16-20', 20], ['21-30', 30], ['31+', Infinity]];
const MARKS = {
  말줄임: /\.\.|…/, 느낌표: /!/, 웃음울음: /ㅋ|ㅎㅎ|[ㅠㅜ]/, 괄호: /\([^)]{2,30}\)/,
  군말: /(아 근데|아무튼|어쨌든|암튼|그니까|근데 뭐|사실 뭐|솔직히)/, 접속사시작: /^(그래서|그리고|근데|그런데|그러니까)/m,
};
const load = p => JSON.parse(readFileSync(p, 'utf8')).map(x => (typeof x === 'string' ? x : x.text || '')).filter(Boolean);
const round = n => Math.round(n * 10) / 10;

function measure(posts) {
  const lines = posts.flatMap(t => t.split('\n').map(l => l.trim()).filter(Boolean));
  const dist = Object.fromEntries(BANDS.map(([k]) => [k, 0]));
  for (const l of lines) { const n = l.replace(/\s/g, '').length; dist[BANDS.find(([, max]) => n <= max)[0]]++; }
  for (const k in dist) dist[k] = round((100 * dist[k]) / lines.length);
  const ends = {};
  for (const l of lines) if (l.length >= 3) { const e = l.slice(-3); ends[e] = (ends[e] || 0) + 1; }
  const total = Object.values(ends).reduce((a, b) => a + b, 0) || 1;
  const top3 = Object.values(ends).sort((a, b) => b - a).slice(0, 3).reduce((a, b) => a + b, 0);
  const marks = Object.fromEntries(Object.entries(MARKS).map(([k, r]) => [k, round((100 * posts.filter(t => r.test(t)).length) / posts.length)]));
  return { posts: posts.length, lines: lines.length, dist, top3Endings: round((100 * top3) / total), marks };
}

const argv = process.argv.slice(2);
if (!argv.length) { console.error('사용: node rhythm_check.mjs <초안.json> [--baseline 기준.json]  |  baseline <내 글.json>'); process.exit(2); }
if (argv[0] === 'baseline') {
  const m = measure(load(argv[1]));
  if (m.posts < 50) console.error(`글이 ${m.posts}편뿐이라 기준이 흔들릴 수 있습니다. 50편 이상을 권합니다.`);
  console.log(JSON.stringify(m, null, 1));
  process.exit(0);
}

const now = measure(load(argv[0]));
const show = d => Object.entries(d).map(([k, v]) => `${k}: ${v}%`).join('  ');
console.log(`편 ${now.posts} / 줄 ${now.lines}\n줄 길이  ${show(now.dist)}\n말끝 상위 3개가 차지하는 비율  ${now.top3Endings}%\n쓰인 편의 비율  ${show(now.marks)}`);
const i = argv.indexOf('--baseline');
if (i < 0) { console.log('\n기준 파일이 없어 숫자만 보여줬습니다. 내 글로 기준을 먼저 만드세요.'); process.exit(0); }

const base = JSON.parse(readFileSync(argv[i + 1], 'utf8'));
const gap = round(Object.keys(base.dist).reduce((a, k) => a + Math.abs((now.dist[k] || 0) - base.dist[k]), 0) / 2);
const rows = [[`줄 길이 분포 차이 ${gap} (20 이하)`, gap <= 20],
  [`말끝 쏠림 ${now.top3Endings}% (내 글 ${base.top3Endings}%, 10 넘게 높으면 단조로움)`, now.top3Endings <= base.top3Endings + 10]];
for (const k in base.marks) rows.push([`${k} ${now.marks[k]}% (내 글 ${base.marks[k]}%)`, Math.abs(now.marks[k] - base.marks[k]) <= Math.max(12, base.marks[k] * 0.6)]);
console.log('');
for (const [t, ok] of rows) console.log(`${ok ? '비슷함' : '다름  '}  ${t}`);
const miss = rows.filter(r => !r[1]).length;
console.log(miss ? `\n${miss}군데가 평소 글과 다릅니다. 숫자를 맞추려고 문장을 비틀지 말고, 소리 내어 읽어 어색한 줄부터 고치세요.` : '\n평소 글과 비슷합니다.');
