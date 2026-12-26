#!/usr/bin/env python3
"""내보내기 전에 기계가 잡을 수 있는 것만 잡는다. 글을 고치지 않고 자리와 까닭만 알려 준다.

  python3 check_text.py 글.txt                          표기, 띄어쓰기, 문장 부호, 기계 말투 후보
  python3 check_text.py 고친글.txt --before 원래글.txt    숫자, 주소, 이름표, 인용이 바뀌지 않았는지도 본다
  python3 check_text.py 글.txt --keep 그대로.txt          한 줄에 하나씩 적은 말은 걸지 않는다
  ... --json                                             다른 도구가 읽을 꼴로 낸다

끝값  0 걸린 것 없음 / 1 걸린 것 있음 / 2 파일을 못 읽음
"""
import argparse, collections, json, pathlib, re, sys

HERE = pathlib.Path(__file__).resolve().parent
WORDS = HERE.parent / 'references' / 'words.tsv'


def tail(ch):
    """한글 한 글자의 받침 번호. 0은 받침 없음, 4는 ㄴ, 8은 ㄹ."""
    return (ord(ch) - 0xAC00) % 28 if '가' <= ch <= '힣' else -1


# ---------- 1. 뜻이 바뀌지 않았는지 ----------
FACTS = {
    '주소': r'https?://[^\s)\]>"”’]+', '메일': r'[\w.+-]+@[\w-]+\.[\w.]+', '계정': r'(?<![\w.])@[\w.]+', '해시태그': r'#[\w가-힣]+',
    '숫자': r'\d[\d,.:/%~-]*\d%?|\d%?', '영문': r"[A-Za-z][A-Za-z0-9'&.+-]*", '인용': r'“[^”\n]{2,}”|‘[^’\n]{2,}’|"[^"\n]{2,}"|『[^』\n]+』|「[^」\n]+」',
}


def facts(text):
    out, rest = {}, text
    for k, p in FACTS.items():
        out[k] = collections.Counter(x.rstrip('.,').replace(',', '') if k == '숫자' else x.rstrip('.') for x in re.findall(p, rest))
        if k not in ('숫자', '인용'):
            rest = re.sub(p, ' ', rest)
    return out


def compare(before, after):
    a, b = facts(before), facts(after)
    return [{'종류': k, '사라짐': sorted((a[k] - b[k]).elements()), '새로 생김': sorted((b[k] - a[k]).elements())} for k in FACTS if a[k] != b[k]]


# ---------- 2. 표기 ----------
# 앞말이 '~할, ~을'처럼 꾸미는 말일 때만 띄어 쓴다. 이름씨 뒤의 '뿐, 만큼'은 조사라 붙여 쓴다(처벌뿐만, 오늘만큼).
NOUN = r'(?<!역)(?<!분)(?<!관)(?<!가)(?<!마)(?<!노)(?<!고)(?<!매)(?<!생)(?<!휴)(?<!내)(?<!평)(?<!요)'
SPACING = [  # (꾸미는 말의 끝 글자 꼴, 붙어 있는 말, 띄어 쓸 말)
    (r'[가-힣]', r'수(?= ?(?:있|없)|밖에)', '수'), (r'[가-힣]', r'것(?=[은을이도만입과.,]| ?같|처럼|$)', '것'), (r'[가-힣]', r'거(?=야|예요|에요|라고|라는|같|다(?![가-힣]))', '거'),
    (r'[가-힣]', r'때(?=[는마까부에도,. ]|$)', '때'), (r'[가-힣]', r'줄(?= ?(?:알|모|몰|아))', '줄'),
    (NOUN + r'[을할될일볼갈줄]', r'뿐(?=[만이입])', '뿐'), (NOUN + r'[을할될볼갈줄럴]', r'만큼', '만큼'),
]
WHOLE = {'실수', '필수', '별수', '골수', '술수', '홀수', '탈수', '철수', '살수', '별것', '들것', '탈것', '날것', '별거', '물때', '절때', '별때'}
CONJ = '그리고|그러나|그런데|그러므로|하지만|그래서|따라서|또한|그렇지만'


def words():
    rows = [l.rstrip('\n').split('\t') for l in WORDS.read_text(encoding='utf8').splitlines() if l and not l.startswith('#')]
    return sorted(((r + [''])[:4] for r in rows), key=lambda r: -len(r[0]))


def notation(text):
    hits, taken = [], []
    def add(i, j, fix, why, note=''):
        if any(i < b and a < j for a, b in taken):
            return
        taken.append((i, j)); hits.append((i, '표기', text[i:j], fix, why, note))
    for wrong, right, why, note in words():
        for m in re.finditer(re.escape(wrong), text):
            add(m.start(), m.end(), right, why, '문맥 확인: ' + note if note else '')
    for m in re.finditer(r'[가-힣]께(?=요|[.!?~]|\n|$)', text):       # 할께요 → 할게요. '여러분들께'의 '께'는 조사라 뺀다
        if tail(m.group()[0]) == 8 and m.group()[0] not in '들딸':
            add(m.start(), m.end(), m.group()[0] + '게', '한글 맞춤법 제53항')
    for m in re.finditer(r'[가-힣]([가-힣])([율률])(?![가-힣]*[율률])', text):   # 모음이나 ㄴ 뒤는 율, 나머지는 률
        want = '율' if tail(m.group(1)) in (0, 4) else '률'
        if m.group(2) != want:
            add(m.start(), m.end(), m.group()[:-1] + want, '한글 맞춤법 제11항')
    for m in re.finditer(r'(?<=[가-힣]) (뿐)(?=[만이입인])', text):              # 것 뿐만 → 것뿐만. 꾸미는 말(할 뿐)과 '-다 뿐이지'는 띄어 쓴다
        if tail(text[m.start() - 1]) != 8 and text[m.start() - 1] != '다':
            add(m.start() - 1, m.end(), text[m.start() - 1] + '뿐', '한글 맞춤법 제41항')
    for m in re.finditer(r'[가-힣]때문(?=에|이|인|입)', text):
        add(m.start(), m.end(), m.group()[0] + ' 때문', '한글 맞춤법 제42항')
    for head, pat, word in SPACING:
        for m in re.finditer('(' + head + ')(' + pat + ')', text):
            if tail(m.group(1)) == 8 and m.group(1) + word not in WHOLE and text[m.start(2):m.start(2) + 2] != '거리':
                add(m.start(1), m.end(2), m.group(1) + ' ' + word, '한글 맞춤법 제42항')
    for m in re.finditer(r'(는|던|한|된|본|쓴|준|온)(것(?=[은을이도만입과.,]| ?같|처럼|$)|대로(?=[ ,.]|$))', text):
        add(m.start(), m.end(), m.group(1) + ' ' + m.group(2), '한글 맞춤법 제42항')
    for m in re.finditer(r'(?:^|(?<=[.!?\n]) *)(' + CONJ + r'),', text, re.M):
        add(m.start(1), m.end(), m.group(1), '문장 부호 해설 4.(4)', '접속 부사 뒤 쉼표는 없는 편이 자연스럽다')
    return hits


# ---------- 3. 기계 말투 ----------
# 기준은 references/tone.md에 적은 비교에서 나왔다. AI 글과 사람 글이 갈리지 않은 신호(쉼표, 문장 길이, 말끝)는 넣지 않았다.
HABIT = {'결국': '결국', '생각보다': '생각보다', '작은/작게': '작은|작게', '한 가지': '(?:한|두|세|몇|다섯) 가지', '어느새/비로소': '어느새|비로소|어느 순간', '선명/단단/든든': '선명|단단|든든', '오히려': '오히려', '꾸준히': '꾸준'}
CLOSING = re.compile(r'(?:혹시|지금|오늘|여러분|당신).{0,60}면.{0,80}(?:보세요|보자|바랍니다|싶다|싶어요)|(?:시작해|해|기억해|남겨|적어|보내|달아) ?보(?:세요|자|시길)|(?:시작됩니다|만듭니다|나갈 것이다)[^가-힣]*$')


def tone(text, markdown=False):
    out = []
    k = len(re.findall(r'(?:이|가|은|는|게|(?<!뿐)만) 아니라|(?:이|가|은|는|게) 아니(?:에요|다|었다|었어요|었습니다)[.]', text))
    if k >= 2:
        out.append(f"'A가 아니라 B' 꼴이 {k}번 나온다. 한 번만 남기거나 B만 바로 말한다")
    used = {w: len(re.findall(p, text)) for w, p in HABIT.items()}
    if sum(used.values()) * 1000 / max(1000, len(text)) >= 3:
        out.append('AI가 자주 쓰는 말이 몰려 있다: ' + ', '.join(f'{w} {c}번' for w, c in used.items() if c))
    if len(text) >= 250 and CLOSING.search(re.sub(r'\s+', ' ', text.strip())[-170:]):
        out.append('마지막이 교훈이나 권유로 끝난다. 있었던 일이나 다음에 할 일로 끝내 본다')
    m = len(re.findall(r'\*\*[^*\n]+\*\*|^#{1,4} ', text, re.M))
    if m and not markdown:
        out.append(f'굵게(**)나 제목(#) 기호가 {m}개 남아 있다. 붙여 넣을 곳에서 기호가 그대로 보일 수 있다')
    d = len(re.findall('[—–―]', text))
    if d:
        out.append(f'줄표가 {d}개 있다. 부제나 끼어든 말이 아니면 쉼표나 마침표로 바꾼다')
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('file'); ap.add_argument('--before'); ap.add_argument('--keep'); ap.add_argument('--markdown', action='store_true', help='마크다운으로 올리는 글이면 기호를 걸지 않는다'); ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    try:
        read = lambda p: (sys.stdin.read() if p == '-' else pathlib.Path(p).read_text(encoding='utf8'))
        text = read(a.file); before = read(a.before) if a.before else None
        keep = [l.strip() for l in read(a.keep).splitlines() if l.strip()] if a.keep else []
    except (OSError, UnicodeDecodeError) as e:
        print('파일을 읽지 못했습니다:', e, file=sys.stderr); return 2
    safe = [(m.start(), m.end()) for w in keep for m in re.finditer(re.escape(w), text)] + [(m.start(), m.end()) for m in re.finditer(FACTS['주소'] + '|' + FACTS['메일'] + '|' + FACTS['계정'] + '|' + FACTS['해시태그'], text)]
    found = [h for h in sorted(notation(text)) if not any(x <= h[0] < y for x, y in safe)]
    where = lambda i: (text.count('\n', 0, i) + 1, i - text.rfind('\n', 0, i))
    res = {'바뀐 사실': compare(before, text) if before is not None else None, '표기': [{'줄': where(h[0])[0], '칸': where(h[0])[1], '지금': h[2], '바른 표기': h[3], '근거': h[4], '덧붙임': h[5]} for h in found], '말투': tone(text, a.markdown or a.file.endswith('.md'))}
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        if before is not None:
            print('[바뀐 사실]' + ('' if res['바뀐 사실'] else ' 없음'))
            for r in res['바뀐 사실']:
                print(f"  {r['종류']}  사라짐 {r['사라짐'] or '없음'}  새로 생김 {r['새로 생김'] or '없음'}")
        print('[표기]' + ('' if found else ' 걸린 것 없음'))
        for r in res['표기']:
            print(f"  {r['줄']}줄 {r['칸']}칸  {r['지금']} → {r['바른 표기']}  ({r['근거']})" + (f"  {r['덧붙임']}" if r['덧붙임'] else ''))
        print('[말투]' + ('' if res['말투'] else ' 걸린 것 없음'))
        for t in res['말투']:
            print('  ' + t)
    return 1 if (res['바뀐 사실'] or found or res['말투']) else 0


if __name__ == '__main__':
    sys.exit(main())
