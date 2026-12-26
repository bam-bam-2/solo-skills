#!/usr/bin/env node
// 블로그 초안에서 빠뜨리기 쉬운 것을 찾는다. 글을 고치지는 않는다.
//
//   node check_draft.mjs draft.md --keyword "검색어" [--sponsored] [--virtual]
//
//   --sponsored  돈·물건·할인·수수료를 받았거나 받기로 한 글
//   --virtual    사람처럼 보이는 AI 인물이 나오는 글
// 고칠 것이 있으면 종료 코드 1.
import { readFileSync } from 'node:fs';

const args = process.argv.slice(2);
const at = args.indexOf('--keyword');
const keyword = at >= 0 ? args[at + 1] : '';
const file = args.find((a, i) => !a.startsWith('--') && (at < 0 || i !== at + 1));
if (!file) { console.error('사용법: node check_draft.mjs draft.md --keyword "검색어" [--sponsored] [--virtual]'); process.exit(2); }

const raw = readFileSync(file, 'utf8').replace(/\r/g, '').normalize('NFC');
const title = (raw.match(/^#\s+(.+)$/m) || [, ''])[1].trim();
const body = raw.replace(/^#\s+.+$/m, '').trim();
const PHOTO = /!\[[^\]]*\]\([^)]*\)|\[사진[^\]]*\]/g;
const text = body.replace(PHOTO, '').replace(/```[\s\S]*?```/g, '');
const blocks = body.split(/\n\s*\n/).map(s => s.trim()).filter(Boolean);
const top = title + '\n' + (blocks.find(b => !b.replace(PHOTO, '').trim() === false) || '');
const count = (s, re) => (s.match(re) || []).length;
const fix = [], look = [];

// 분량과 모양 (좋고 나쁨을 판정하지 않는다. 위쪽 글을 잰 값과 견준다)
const urls = [...new Set(text.match(/https?:\/\/[^\s)\]>"']+/g) || [])];
const outside = urls.filter(u => !/^https?:\/\/([^/]+\.)?naver\.(com|me)/.test(u));
const nospace = s => s.replace(/\s/g, '');
console.log(`글자 수 ${nospace(text).length}자(공백 제외), 사진 ${count(body, PHOTO)}장, 소제목 ${count(body, /^##+\s/gm)}개, 바깥 링크 ${outside.length}개`);

// 제목
if (!title) fix.push('제목(# 으로 시작하는 줄)이 없다');
if (/완벽\s*(가이드|정리)|총\s*정리|꿀팁|충격|이것만 (알면|보면)|\bZIP\b/i.test(title)) fix.push(`제목에 낚시로 읽히는 말이 있다: ${title}`);
if (keyword) {
  const k = nospace(keyword).toLowerCase(), inTitle = nospace(title).toLowerCase().includes(k);
  const words = keyword.split(/\s+/).filter(Boolean), missing = words.filter(w => !text.includes(w));
  const n = nospace(text).toLowerCase().split(k).length - 1;
  console.log(`검색어 '${keyword}': 제목에 ${inTitle ? '있음' : '없음'}, 본문에 ${n}번`);
  if (missing.length) fix.push(`검색어 가운데 본문에 없는 말: ${missing.join(', ')}`);
  if (!inTitle && !words.every(w => title.includes(w))) look.push('제목에 검색어가 없다');
  if (n > 8) look.push(`같은 검색어가 ${n}번 나온다. 소리 내어 읽어 어색하면 줄인다`);
}

// 읽기
const long = text.split(/\n\s*\n/).filter(p => !/^[|#>-]/.test(p.trim()) && nospace(p).length > 180);
if (long.length) look.push(`긴 문단 ${long.length}개. 첫 번째: "${long[0].trim().slice(0, 30)}..."`);
if (/^(안녕하세요|반갑습니다)/.test(blocks[0] || '')) look.push('인사말로 시작한다');
if (outside.length > 2) look.push(`바깥 링크가 ${outside.length}개다. 꼭 필요한 것만 남긴다`);
const todo = body.match(/TODO|\[확인[^\]]*\]|○○|OOO|XXX/g);
if (todo) fix.push(`다 쓰지 않은 곳이 있다: ${[...new Set(todo)].join(', ')}`);

// 협찬
const CLEAR = /광고|협찬|대가|원고료|수수료를?\s*(받|지급)|무료로 (받|제공)|무상|제공받|지원받|할인(을|받)/;
const VAGUE = /체험단|서포터즈|기자단|선물|앰버서더/;
if (args.includes('--sponsored')) {
  if (!CLEAR.test(top)) fix.push(VAGUE.test(top) ? "'체험단', '선물'은 표시로 인정되지 않는다. '광고', '협찬'처럼 받은 것이 드러나게 적는다" : '제목이나 글 맨 앞에 협찬 표시가 없다');
  if (/받을 수 (있|도)/.test(top)) fix.push("'받을 수 있음'처럼 확실하지 않은 표현은 인정되지 않는다");
  if (/내돈\s*내산/.test(raw)) fix.push("협찬 글에 '내돈내산'이 있다");
} else if (CLEAR.test(text) || VAGUE.test(text) || /coupa\.ng|link\.coupang|파트너스/.test(text)) {
  look.push('협찬이나 제휴로 보이는 말이 있다. 받은 것이 있으면 --sponsored를 붙여 다시 점검한다');
}
if (args.includes('--virtual') && !/가상\s*인물/.test(top)) fix.push("제목이나 글 맨 앞에 '가상인물' 표시가 없다");

// 개인정보
const mask = s => s.replace(/\d(?=\d{0,3}$)/g, '*');
for (const [name, re] of [
  ['휴대폰 번호', /01[016789][-. ]?\d{3,4}[-. ]?\d{4}/g],
  ['주민등록번호', /\d{6}-[1-8]\d{6}/g],
  ['계좌로 보이는 번호', /(?<![\d-])\d{3,6}-\d{2,6}-\d{4,8}(?![\d-])/g],
  ['차 번호', /(?<!\d)\d{2,3}[가-힣]\s?\d{4}(?!\d)/g],
]) {
  const hit = [...new Set((raw.match(re) || []))].filter(h => !(name.startsWith('계좌') && /^0\d{1,2}-/.test(h)));
  if (hit.length) fix.push(`${name}가 있다: ${hit.map(mask).join(', ')}`);
}

for (const x of fix) console.log(`고칠 것: ${x}`);
for (const x of look) console.log(`볼 것: ${x}`);
if (!fix.length && !look.length) console.log('걸리는 것이 없다. 사실이 맞는지는 사람이 본다.');
process.exit(fix.length ? 1 : 0);
