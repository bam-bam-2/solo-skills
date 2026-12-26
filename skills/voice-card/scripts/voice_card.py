#!/usr/bin/env python3
"""내가 쓴 글에서 말투를 재고, 새 초안이 평소 글과 얼마나 다른지 알려 준다. 글은 밖으로 보내지 않는다.

  python3 voice_card.py measure 내글폴더/ -o voice.json          한 편이 파일 하나인 폴더 (.txt .md)
  python3 voice_card.py measure posts.json -o voice.json         ["글", ...] 또는 [{"text": "글"}, ...]
  python3 voice_card.py compare 초안.txt --card voice.json        평소 범위를 벗어난 것만 보여 준다

'평소 범위'는 내 글을 한 편씩 재서 가운데 80%가 들어오는 폭이다. 남이 정한 기준이 아니라 내 글이 기준이다.
끝값  0 평소 글과 비슷함 / 1 다름 / 2 파일을 못 읽음
"""
import argparse, collections, json, pathlib, re, statistics, sys

ENDS = [('합니다체', r'(?:니다|니까|십시오)$'), ('해요체', r'(?:요|죠)$'), ('한다체', r'(?:다|까|라)$'), ('반말', r'(?:어|아|야|지|네|냐|니|자|군|걸|해|돼|래|데|거든|잖아)$')]
LINK = r'(?:고|며|면서|지만|는데|은데|어서|아서|해서|니까|거나|도록|려고|면)'


def split(text):
    flat = re.sub(r'https?://\S+', '', text)
    return [s.strip() for s in re.split(r'(?<=[.!?…~])\s+|\n+', flat) if re.search(r'[가-힣]', s)]


def ending(s):
    w = re.sub(r'[^가-힣]+$', '', re.sub(r'[ㄱ-ㅎㅏ-ㅣ]+', '', s))
    return next((k for k, p in ENDS if re.search(p, w)), '명사나 토막')


def one(text):
    """글 한 편의 숫자. 이름이 곧 카드에 적힐 말이다."""
    s = split(text); n = max(1, len(s)); lens = [len(x) for x in s] or [0]
    lines = [l for l in text.split('\n')]; full = [l for l in lines if l.strip()]
    ends = collections.Counter(ending(x) for x in s); per = lambda p: 100 * len(re.findall(p, text)) / n
    linked = len(re.findall(r'[가-힣]' + LINK + r'(?=[, ])', text))
    m = {
        '글자 수': len(text.strip()), '문장 수': len(s), '문장 길이(글자)': statistics.median(lens), '가장 긴 문장(글자)': max(lens), '첫 문장 길이(글자)': lens[0],
        '한 줄 길이(글자)': statistics.median([len(l.strip()) for l in full] or [0]), '빈 줄 비율(%)': 100 * (len(lines) - len(full)) / max(1, len(lines)),
        '물음표(문장 100개당)': per(r'\?'), '느낌표(문장 100개당)': per(r'!+'), '웃음과 울음(문장 100개당)': per(r'ㅋ+|ㅎ{2,}|[ㅠㅜ]+'), '말줄임(문장 100개당)': per(r'\.{2,}|…'), '괄호(문장 100개당)': per(r'\([^)\n]+\)'), '이모지(문장 100개당)': per('[\U0001F300-\U0001FAFF\u2600-\u27BF]'),
        '쉼표(문장 100개당)': per(r','), '숫자(문장 100개당)': per(r'\d+'), '나를 드러내는 말(문장 100개당)': per(r'(?:^|(?<=[\s"“‘]))(?:저는|제가|저도|제|나는|내가|나도|내|난|전)(?=\s)'),
    }
    if linked >= 5: m['이어 주는 말끝 뒤 쉼표(%)'] = 100 * len(re.findall(r'[가-힣]' + LINK + ',', text)) / linked
    for k in [e for e, _ in ENDS] + ['명사나 토막']: m['말끝: ' + k + '(%)'] = 100 * ends[k] / n
    return m


def load(path):
    p = pathlib.Path(path)
    if p.is_dir(): return [f.read_text(encoding='utf8') for f in sorted(p.rglob('*')) if f.suffix in ('.txt', '.md') and f.is_file()]
    t = p.read_text(encoding='utf8')
    if p.suffix == '.json': return [x if isinstance(x, str) else (x.get('text') or '') for x in json.loads(t)]
    return [t]


def band(v):
    v = sorted(v); q = lambda f: v[min(len(v) - 1, int(f * len(v)))]
    return {'가운데': round(statistics.median(v), 1), '아래': round(q(.1), 1), '위': round(q(.9), 1)}


def outside(m, nums):
    """평소 범위를 벗어난 숫자들. 글 길이는 쓰는 곳에 따라 달라서 뺀다."""
    return [(k, m[k], b) for k, b in nums.items() if k in m and k not in ('글자 수', '문장 수') and not (b['아래'] - .5 <= m[k] <= b['위'] + .5)]


def openers(posts):
    c = collections.Counter(); words = collections.Counter(); docs = collections.Counter()
    for t in posts:
        s = split(t)
        if s: c[' '.join(s[0].split()[:2])] += 1
        w = [x for x in re.findall(r'[가-힣A-Za-z0-9]+', re.sub(r'https?://\S+', '', t)) if len(x) > 1]
        words.update(w); docs.update(set(w))
    need = max(3, len(posts) // 20)
    return [k for k, v in c.most_common(12) if v > 1], [f'{w} {n}번' for w, n in words.most_common(200) if docs[w] >= need][:40]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='cmd', required=True)
    m = sub.add_parser('measure'); m.add_argument('source'); m.add_argument('-o', '--out', default='voice.json'); m.add_argument('--min', type=int, default=40, help='이보다 짧은 글은 뺀다(글자 수)')
    c = sub.add_parser('compare'); c.add_argument('draft'); c.add_argument('--card', default='voice.json')
    a = ap.parse_args()
    try:
        if a.cmd == 'measure':
            posts = [t for t in load(a.source) if len(t.strip()) >= a.min]
            if not posts: print('잴 글이 없습니다.', file=sys.stderr); return 2
            rows = [one(t) for t in posts]; keys = list(dict.fromkeys(k for r in rows for k in r)); first, often = openers(posts)
            nums = {k: band([r[k] for r in rows if k in r]) for k in keys if sum(k in r for r in rows) >= max(1, len(rows) // 10)}
            card = {'편수': len(posts), '숫자': nums, '내 글이 벗어나는 개수': band([len(outside(r, nums)) for r in rows]), '자주 여는 말': first, '자주 쓰는 말': often}
            pathlib.Path(a.out).write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding='utf8')
            print(f'{len(posts)}편을 재서 {a.out}에 적었습니다.' + ('' if len(posts) >= 30 else ' 30편보다 적어 범위가 흔들릴 수 있습니다.'))
            for k, b in card['숫자'].items(): print(f"  {k:<18} 가운데 {b['가운데']}  평소 {b['아래']}~{b['위']}")
            print('  자주 여는 말:', ', '.join(first[:8]) or '뚜렷하지 않음')
            print(f"  내 글도 열 편 가운데 아홉 편은 {card['내 글이 벗어나는 개수']['위']:.0f}군데까지 범위를 벗어납니다."); return 0
        card = json.loads(pathlib.Path(a.card).read_text(encoding='utf8')); now = one(load(a.draft)[0])
    except (OSError, ValueError, AttributeError) as e:
        print('읽지 못했습니다:', e, file=sys.stderr); return 2
    out = outside(now, card['숫자']); usual = card['내 글이 벗어나는 개수']
    for k, v, b in out: print(f"  {k}  이 글 {v:.0f}, 평소 {b['아래']:.0f}~{b['위']:.0f}")
    print(f"{len(out)}군데가 평소 범위 밖입니다. 내 글도 열 편 가운데 아홉 편은 {usual['위']:.0f}군데까지 벗어납니다.")
    if len(out) > usual['위']: print('평소 글과 다릅니다. 숫자를 맞추려고 문장을 비틀지 말고, 소리 내어 읽어 걸리는 줄부터 고치세요.'); return 1
    print('평소 글과 비슷합니다. 그래도 소리 내어 한 번 읽어 보세요.'); return 0


if __name__ == '__main__':
    sys.exit(main())
