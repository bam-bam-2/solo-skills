#!/usr/bin/env node
// 브리핑에 적힌 링크가 오늘 실제로 모은 글인지 대조한다. 모델이 지어낸 링크를 걸러낸다.
//   node verify_links.mjs brief.md new.json      지어낸 링크가 있으면 종료 코드 1
import { readFileSync } from 'node:fs';
const [brief, collected] = process.argv.slice(2);
const real = new Set(JSON.parse(readFileSync(collected, 'utf8')).map(p => p.url));
const urls = [...new Set([...readFileSync(brief, 'utf8').matchAll(/https?:\/\/[^\s)\]>"']+/g)].map(m => m[0].replace(/[.,]+$/, '')))];
const fake = urls.filter(u => !real.has(u));
console.log(`링크 ${urls.length}개 중 모은 글에 없는 것 ${fake.length}개`);
fake.forEach(u => console.log(`  ${u}`));
process.exit(fake.length || !urls.length ? 1 : 0);
