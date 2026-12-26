#!/usr/bin/env python3
"""다 만든 책 PDF를 검사한다. 깨진 글자, 차례 쪽번호, 빈 쪽, 글꼴처럼 눈으로 놓치기 쉬운 것을 먼저 잡는다.

  python3 check_book.py book.pdf [--skip 1-3] [--trim 152x225] [--body-pt 10.5] [--out 폴더]

  --skip     일부러 비운 쪽(표지, 부 나누는 쪽, 뒤표지). 정말 의도한 쪽인지 먼저 눈으로 본다. 판권은 알아서 건너뛴다
  --trim     판형(mm)과 본문 글자 크기. 안 주면 가장 많이 나온 값을 기준으로 삼는다
  --body-pt

결과는 PDF 옆 qc/report.md 와 문제 쪽 그림으로 나온다. FAIL이 하나라도 있으면 종료 코드 1.
PyMuPDF가 필요하다. (pip install pymupdf)

검사 기준은 gongnyang/bookforge(MIT)의 품질 기준을 참고했고 코드는 새로 썼다.
"""
import argparse, os, re, statistics, subprocess, shutil, sys, collections
import warnings
warnings.filterwarnings("ignore")
try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz
    except ImportError:
        sys.exit("PyMuPDF가 없습니다: pip3 install pymupdf")

PT_MM = 25.4 / 72
FOLIO_RE = re.compile(r"^\s*[-–]?\s*(\d{1,4})\s*[-–]?\s*$")
OPEN_BR = set("([{<「『“‘〈《【〔（［｛")
CLOSE_START = set(")]}>」』”’〉》】〕）］｝.,、。,!?:;·…")  # 줄 첫머리 금지(말줄임·느낌표 포함)
KINSOKU_START = set(")]}>」』”’〉》】〕）］｝.,、。,")


def parse_skip(s):
    out = set()
    for part in (s or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return out


def norm(t):
    return re.sub(r"[\s\W_·•…]+", "", t, flags=re.UNICODE)


class Line:
    __slots__ = ("bbox", "text", "size", "font", "nchar")

    def __init__(self, bbox, text, size, font, nchar):
        self.bbox, self.text, self.size, self.font, self.nchar = bbox, text, size, font, nchar


def load_lines(page):
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            spans = [s for s in l["spans"] if s["text"].strip()]
            if not spans:
                continue
            text = "".join(s["text"] for s in l["spans"])
            tot = sum(len(s["text"].strip()) for s in spans)
            dom = max(spans, key=lambda s: len(s["text"].strip()))
            lines.append(Line(tuple(l["bbox"]), text, round(dom["size"], 1), dom["font"], tot))
    return lines


class Result:
    def __init__(self, name):
        self.name, self.items, self.note = name, [], ""

    def add(self, level, page, why):
        self.items.append((level, page, why))

    @property
    def status(self):
        lv = {i[0] for i in self.items}
        return "FAIL" if "FAIL" in lv else ("WARN" if "WARN" in lv else "PASS")


def fmt_pages(items, level):
    ps = sorted({p for l, p, _ in items if l == level and p})
    return ",".join(map(str, ps))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf")
    ap.add_argument("--trim")
    ap.add_argument("--body-pt", type=float)
    ap.add_argument("--skip")
    ap.add_argument("--out")
    a = ap.parse_args()

    doc = fitz.open(a.pdf)
    N = len(doc)
    skip = parse_skip(a.skip)
    out = a.out or os.path.join(os.path.dirname(os.path.abspath(a.pdf)), "qc")
    os.makedirs(out, exist_ok=True)
    PL = {i + 1: load_lines(doc[i]) for i in range(N)}
    W, H = doc[0].rect.width, doc[0].rect.height
    # 판권은 글이 몇 줄뿐이라 '장 끝에 남은 꼬리'로 잘못 걸린다. 마지막 두 쪽 안에서 찾으면 건너뛴다
    for p in range(max(1, N - 1), N + 1):
        t = " ".join(l.text for l in PL[p])
        if p not in skip and len(PL[p]) <= 24 and re.search(r"판권|저작권법|ISBN|펴낸\s*(?:곳|이|날)|발행\s*(?:처|인|일)", t):
            skip.add(p); print("판권 쪽으로 보고 건너뜁니다: PDF {}쪽".format(p))
    results = []

    # ---------- 기준값 ----------
    sizes_mm = {i + 1: (round(doc[i].rect.width * PT_MM, 1), round(doc[i].rect.height * PT_MM, 1)) for i in range(N)}
    if a.trim:
        tw, th = [float(x) for x in a.trim.lower().split("x")]
        trim_src = "지정"
    else:
        (tw, th), _ = collections.Counter(sizes_mm[p] for p in range(1, N + 1) if p not in skip).most_common(1)[0]
        trim_src = "최빈값"
    # 본문 크기: 글자수 가중 최빈값(0.1pt)
    cnt = collections.Counter()
    for p, ls in PL.items():
        if p in skip:
            continue
        for l in ls:
            cnt[l.size] += l.nchar
    mode_size = cnt.most_common(1)[0][0] if cnt else 10.0
    body_pt = a.body_pt if a.body_pt else mode_size
    body_src = "지정" if a.body_pt else "최빈값"
    # 본문 크기 군: 최빈 크기 ±0.7pt(Paged.js 반올림·강조 변형 허용)
    def is_body(l):
        return abs(l.size - mode_size) <= 0.7 and l.nchar >= 1

    # 머리글·쪽번호 영역
    def in_margin_zone(l):
        return l.bbox[3] < 0.085 * H or l.bbox[1] > 0.905 * H

    def content_lines(p):
        return [l for l in PL[p] if not in_margin_zone(l)]

    body_pages = [p for p in range(1, N + 1) if p not in skip and sum(1 for l in content_lines(p) if is_body(l)) >= 8]
    tops, bots = [], []
    for p in body_pages:
        bl = [l for l in content_lines(p) if is_body(l)]
        tops.append(min(l.bbox[1] for l in bl))
        bots.append(max(l.bbox[3] for l in bl))
    if bots:
        f_top = statistics.median(tops)
        f_bot = sorted(bots)[int(len(bots) * 0.9)]
    else:
        f_top, f_bot = 0.1 * H, 0.9 * H
    frame_h = max(f_bot - f_top, 1)

    def images(p):
        r = []
        for im in doc[p - 1].get_image_info():
            b = im["bbox"]
            if (b[2] - b[0]) * (b[3] - b[1]) > 0.04 * W * H:
                r.append(b)
        return r

    def reach(p):
        ys = [l.bbox[3] for l in content_lines(p)]
        ys += [b[3] for b in images(p) if b[3] < 0.95 * H]
        for dr in doc[p - 1].get_drawings():  # 벡터 그림(QR·도해·박스)도 지면을 채운 것으로 본다
            rc = dr["rect"]
            if rc.width * rc.height < 0.8 * W * H and rc.height > 6 and rc.y1 < 0.9 * H and rc.width > 6:
                ys.append(rc.y1)
        return (max(ys) - f_top) / frame_h if ys else 0.0

    # ---------- 1. 판형 ----------
    r = Result("1 판형")
    r.note = f"기준 {tw}x{th}mm ({trim_src}), ±0.5mm"
    for p in range(1, N + 1):
        w, h = sizes_mm[p]
        if abs(w - tw) > 0.5 or abs(h - th) > 0.5:
            r.add("WARN", p, f"{w}x{h}mm")
    results.append(r)

    # ---------- 2. 폰트 ----------
    r = Result("2 폰트")
    fams = collections.defaultdict(set)
    seen = {}
    for i in range(N):
        for fo in doc[i].get_fonts(full=True):
            xref, ext, typ, base, name = fo[0], fo[1], fo[2], fo[3], fo[4]
            if xref in seen:
                continue
            seen[xref] = (typ, base)
            if typ == "Type3":
                t3 = [x for x in doc[i].get_fonts(full=True) if x[2] == "Type3"]
                if not any(it[1] == i + 1 for it in r.items if "Type 3" in it[2]):
                    r.add("FAIL", i + 1, f"Type 3 폰트 {len(t3)}개 사용(글자를 그림처럼 넣은 폰트, 예: {t3[0][4]}) - 폰트를 TTF/OTF로 임베드해 다시 출력")
            elif ext == "n/a" or not base:
                r.add("FAIL", i + 1, f"임베드 안 된 폰트 {base or name or '(이름없음)'}")
            else:
                fams[re.sub(r"[-,].*$", "", re.sub(r"^[A-Z]{6}\+", "", base))].add(base)
    r.note = f"폰트 {len(seen)}개, 서체(가족) {len(fams)}종: {', '.join(sorted(fams))}"
    results.append(r)

    # ---------- 3. 깨진 글자 ----------
    r = Result("3 깨진 글자")
    for p in range(1, N + 1):
        txt = doc[p - 1].get_text()
        bad = [c for c in txt if c == "\ufffd" or "\ue000" <= c <= "\uf8ff"]
        if bad:
            r.add("FAIL", p, "U+FFFD/사설영역 글자 %d개(%s)" % (len(bad), " ".join("U+%04X" % ord(c) for c in sorted(set(bad))[:4])))
    results.append(r)

    # ---------- 4. 차례 쪽번호 ----------
    r = Result("4 차례 쪽번호")
    # 폴리오 지도
    folio = {}
    for p in range(1, N + 1):
        for l in PL[p]:
            m = FOLIO_RE.match(l.text)
            if m and in_margin_zone(l):
                folio.setdefault(int(m.group(1)), p)
                break

    def pdf_page_of(num):
        """차례 쪽번호 -> PDF 쪽. 폴리오가 직접 있으면 그것, 없으면(부 오프너 등 폴리오 생략 쪽)
        바로 앞 폴리오 쪽의 오프셋으로 계산."""
        if num in folio:
            return folio[num]
        lower = [k for k in folio if k < num]
        if not lower:
            return None
        k = max(lower)
        p = folio[k] + (num - k)
        return p if p <= N and p not in folio.values() else None

    def rows_of(p):
        words = doc[p - 1].get_text("words")
        rows = []
        for w in sorted(words, key=lambda w: (w[1] + w[3]) / 2):
            yc = (w[1] + w[3]) / 2
            for row in rows:
                if abs(row["y"] - yc) <= 3.0:
                    row["w"].append(w)
                    break
            else:
                rows.append({"y": yc, "w": [w]})
        return rows

    def toc_entries(p):
        ents = []
        for row in rows_of(p):
            ws = sorted(row["w"], key=lambda w: w[0])
            # 점선과 쪽번호가 한 덩어리("......12")로 붙어 나오는 도구도 있어서 줄 전체로 본다
            m = re.match(r"(.*?)(?:[.·…]{2,}\s*|\s+)(\d{1,4})$", " ".join(w[4] for w in ws))
            if m and ws[-1][2] > 0.7 * W:
                title = re.sub(r"[.·…]{2,}", " ", m.group(1)).strip()
                if len(norm(title)) >= 2:
                    ents.append((title, int(m.group(2))))
        # 같은 줄에 안 붙고 번호만 세로로 나열된 차례(번호 블록과 제목 블록이 따로) 대비: 위 방식이 이미 y로 묶음
        return ents

    toc_pages, toc_ents = [], []
    for p in range(1, N + 1):
        head = " ".join(l.text for l in PL[p] if l.bbox[1] < 0.3 * H)
        es = toc_entries(p)
        is_head = bool(re.search(r"차례|목차|contents", head, re.I))
        if (is_head and len(es) >= 3) or (toc_pages and p == toc_pages[-1] + 1 and len(es) >= 3):
            toc_pages.append(p)
            toc_ents += [(p, t, n) for t, n in es]
    pagetext = {p: norm(doc[p - 1].get_text()) for p in range(1, N + 1)}
    if not toc_ents:
        r.add("WARN", None, "차례 쪽을 못 찾음(차례/목차 제목 + '제목 … 숫자' 줄 3개 이상 필요)")
        r.note = "검사 못 함"
    else:
        use_folio = len(folio) >= 0.5 * N * 0.6
        big = lambda p: ["".join(norm(l.text) for l in PL[p] if l.size >= mode_size * 1.3 and not in_margin_zone(l))]
        ok = 0
        for tp, title, num in toc_ents:
            key = norm(title)[:12]
            if use_folio:
                tgt = pdf_page_of(num)
                method = "폴리오"
            else:
                tgt = None
                method = "큰글자"
            if use_folio and tgt is None:
                r.add("FAIL", tp, f"'{title}' → 차례 {num}쪽인데 폴리오 {num}인 쪽이 없음")
                continue
            if not use_folio:
                cand = [p for p in range(1, N + 1) if p not in toc_pages and any(key[:8] in b for b in big(p))]
                if not cand:
                    r.add("WARN", tp, f"'{title}' 제목이 큰 글자로 나오는 쪽을 못 찾음")
                    continue
                first = cand[0]
                # 쪽번호 오프셋은 알 수 없으니 차례 숫자 간 차이로 비교
                tgt = first
            if key in pagetext[tgt]:
                ok += 1
            else:
                allp = [p for p in range(1, N + 1) if p not in toc_pages and key in pagetext[p]]
                where = [p for p in allp if any(key[:8] in b for b in big(p))] 
                hint = f", 실제 제목은 PDF {where[0]}쪽(폴리오 {[k for k, v in folio.items() if v == where[0]][:1] or '없음'})" if where else ", 어느 쪽에서도 제목을 못 찾음"
                r.add("FAIL", tp, f"'{title}' 차례 {num}쪽 → PDF {tgt}쪽에 제목 없음{hint}")
        r.note = f"차례 쪽 {toc_pages}, 항목 {len(toc_ents)}개 중 일치 {ok}개 (방식: {'폴리오' if use_folio else '큰 글자'})"
        # 차례 쪽번호가 오름차순인지
        nums = [n for _, _, n in toc_ents]
        for i in range(1, len(nums)):
            if nums[i] < nums[i - 1]:
                r.add("FAIL", toc_ents[i][0], f"차례 쪽번호 역순: {nums[i-1]} → {nums[i]}")
    results.append(r)
    # 장 시작 PDF 쪽(차례에서 얻음)
    chap_starts = []
    if toc_ents and len(folio) >= 5:
        for _, t, n in toc_ents:
            pp = pdf_page_of(n)
            if pp:
                chap_starts.append(pp)
    if not chap_starts:
        chap_starts = sorted({e[2] - 1 + 1 for e in doc.get_toc()}) if doc.get_toc() else []
        chap_starts = sorted({e[2] for e in doc.get_toc()})
    chap_starts = sorted(set(chap_starts))

    # ---------- 5. 빈 쪽·장 끝 꼬리 ----------
    r = Result("5 빈 쪽·장 끝 꼬리")
    cands = [p for p in range(1, N + 1) if p not in skip]
    for p in cands:
        if p in toc_pages:
            continue
        cl = content_lines(p)
        if not cl and not images(p):
            r.add("WARN", p, "내용 없는 쪽(빈 쪽 의심)")
            continue
        if p in body_pages and reach(p) < 0.35:
            r.add("WARN", p, f"글자 최하단이 판면의 {reach(p)*100:.0f}% (35% 미만)")
    # 장 끝: 장 시작 목록으로 구간 분할(시작 쪽 자체는 오프너라 제외하지 않음)
    ends = []
    starts = [s for s in chap_starts]
    for i, s in enumerate(starts):
        e = (starts[i + 1] - 1) if i + 1 < len(starts) else N
        while e >= s and (e in skip):
            e -= 1
        if e > s or (e == s and False):
            ends.append((s, e))
    for s, e in ends:
        if e in toc_pages:
            continue
        nb = sum(1 for l in content_lines(e) if l.size < mode_size * 1.3)
        has_img = any((b[3] - b[1]) > 0.25 * H for b in images(e))
        if nb < 6 and not has_img:
            r.add("FAIL", e, f"장 마지막 쪽(장 시작 {s}쪽) 본문 {nb}줄 (6줄 미만, 박스·캡션 줄 포함)")
    r.note = f"장 구간 {len(ends)}개(차례 기준), 판면 상단 {f_top*PT_MM:.0f}mm~하단 {f_bot*PT_MM:.0f}mm"
    results.append(r)

    # ---------- 6. 제목 고립 ----------
    r = Result("6 제목 고립")
    r.note = "제목 = 본문의 1.25배 이상 글자 + 본문 왼쪽선에 붙은 줄(가운데 정렬 인용문·박스 안 글은 제외)"
    left_x = statistics.median([min(l.bbox[0] for l in content_lines(p) if is_body(l)) for p in body_pages]) if body_pages else 0
    for p in cands:
        if p in toc_pages:
            continue
        cl = sorted(content_lines(p), key=lambda l: l.bbox[3])
        if len(cl) < 2:
            continue
        last = cl[-1]
        # 같은 줄에 걸린 조각 처리: 맨 아래 줄 중 가장 큰 글자
        bottom = [l for l in cl if abs(l.bbox[3] - last.bbox[3]) < 4]
        top = max(bottom, key=lambda l: l.size)
        if top.size >= mode_size * 1.25 and abs(top.bbox[0] - left_x) <= 6 and any(is_body(l) and l.bbox[3] < top.bbox[1] for l in cl):
            if not any(is_body(l) and l.bbox[1] > top.bbox[1] for l in cl):
                r.add("FAIL", p, f"맨 아래 '{top.text.strip()[:20]}'({top.size}pt)이 제목인데 뒤에 본문 없음")
    results.append(r)

    # ---------- 7. 본문 글자 크기 ----------
    r = Result("7 본문 글자 크기")
    r.note = f"기준 {body_pt}pt ({body_src}), 실제 최빈 {mode_size}pt, 허용 ±0.3pt"
    if abs(mode_size - body_pt) > 0.3:
        r.add("FAIL", None, f"본문 최빈 크기 {mode_size}pt가 기준 {body_pt}pt와 {abs(mode_size-body_pt):.1f}pt 차이")
    # 쪽별 본문 크기 이탈(몰래 축소): 쪽 안에서 글자수 최빈이 기준에서 0.3 넘게 벗어남
    for p in body_pages:
        c = collections.Counter()
        for l in content_lines(p):
            c[l.size] += l.nchar
        top_sz = c.most_common(1)[0][0]
        if p not in toc_pages and abs(top_sz - body_pt) > 0.3 and abs(top_sz - body_pt) <= 1.5:
            r.add("FAIL", p, f"이 쪽 본문 최빈 {top_sz}pt (기준 {body_pt}pt)")
    results.append(r)

    # ---------- 8. 판 밖 글자 ----------
    r = Result("8 판 밖 글자")
    m3 = 3 / PT_MM
    for p in range(1, N + 1):
        if p in skip:
            continue
        pw, ph = doc[p - 1].rect.width, doc[p - 1].rect.height
        for l in PL[p]:
            x0, y0, x1, y1 = l.bbox
            if x0 < 0 or y0 < 0 or x1 > pw or y1 > ph:
                r.add("FAIL", p, f"글자 상자가 쪽 밖: '{l.text.strip()[:15]}'")
                break
            if x0 < m3 or y0 < m3 or x1 > pw - m3 or y1 > ph - m3:
                r.add("FAIL", p, f"가장자리 3mm 안: '{l.text.strip()[:15]}'")
                break
    results.append(r)

    # ---------- 9. 글자 겹침 ----------
    r = Result("9 글자 겹침")
    for p in range(1, N + 1):
        if p in skip:
            continue
        ls = [l for l in PL[p] if l.text.strip()]
        hit = None
        for i in range(len(ls)):
            for j in range(i + 1, len(ls)):
                A, B = ls[i].bbox, ls[j].bbox
                ow = min(A[2], B[2]) - max(A[0], B[0])
                oh = min(A[3], B[3]) - max(A[1], B[1])
                if ow > 2 and oh > 0.5 * min(A[3] - A[1], B[3] - B[1]):
                    hit = (ls[i], ls[j])
                    break
            if hit:
                break
        if hit:
            r.add("WARN", p, f"'{hit[0].text.strip()[:12]}' 와 '{hit[1].text.strip()[:12]}' 겹침")
    results.append(r)

    # ---------- 10. 금칙 ----------
    r = Result("10 금칙")
    for p in cands:
        if p in toc_pages:
            continue
        for l in content_lines(p):
            t = l.text.strip()
            if len(t) < 2 or not is_body(l):
                continue
            if t[0] in KINSOKU_START and not re.match(r"^\.\d", t):
                r.add("WARN", p, f"줄 첫머리 '{t[0]}': {t[:14]}")
            elif t[-1] in OPEN_BR:
                r.add("WARN", p, f"줄 끝 여는 괄호 '{t[-1]}': …{t[-12:]}")
    results.append(r)

    # ---------- 11. 참고 수치 ----------
    r = Result("11 참고 수치")
    cpl, lead = [], []
    for p in body_pages:
        bl = sorted([l for l in content_lines(p) if is_body(l)], key=lambda l: l.bbox[1])
        if not bl:
            continue
        maxw = max(l.bbox[2] - l.bbox[0] for l in bl)
        for l in bl:
            if (l.bbox[2] - l.bbox[0]) >= 0.95 * maxw:
                cpl.append(len(l.text.strip()))
        for x, y in zip(bl, bl[1:]):
            d = ((y.bbox[1] + y.bbox[3]) - (x.bbox[1] + x.bbox[3])) / 2
            if 0.9 * mode_size * 1.2 < d < 2.6 * mode_size:
                lead.append(d / mode_size)
    msg = []
    if cpl:
        m = statistics.median(cpl)
        msg.append(f"한 줄 글자 수 중앙값 {m:.0f}")
        if not 28 <= m <= 36:
            r.add("WARN", None, f"한 줄 글자 수 {m:.0f}자 (참고 28~36자)")
    if lead:
        m = statistics.median(lead) * 100
        msg.append(f"행간 {m:.0f}%")
        if not 170 <= m <= 190:
            r.add("WARN", None, f"행간 {m:.0f}% (참고 170~190%)")
    msg.append(f"서체 {len(fams)}종")
    if len(fams) > 3:
        r.add("WARN", None, f"서체 {len(fams)}종 (참고 3종 이하): {', '.join(sorted(fams))}")
    r.note = ", ".join(msg)
    results.append(r)

    # ---------- 보고서 ----------
    bad_pages = sorted({p for r in results for l, p, _ in r.items if p and l in ("FAIL", "WARN")})
    pngs = []
    prog = shutil.which("pdftoppm")
    for p in bad_pages[:40]:
        base = os.path.join(out, f"p{p:03d}")
        try:
            if prog:
                subprocess.run([prog, "-r", "60", "-f", str(p), "-l", str(p), "-png", "-singlefile", a.pdf, base], check=True, capture_output=True)
            else:
                doc[p - 1].get_pixmap(dpi=60).save(base + ".png")
            pngs.append(p)
        except Exception:
            pass
    has_fail = any(r.status == "FAIL" for r in results)
    L = [f"# 전자책 검사 보고서", "", f"- 파일: `{a.pdf}`", f"- 쪽 수: {N}, 판형 기준 {tw}x{th}mm({trim_src}), 본문 {body_pt}pt({body_src}), 건너뛴 쪽: {sorted(skip) or '없음'}",
         f"- 종합: **{'FAIL' if has_fail else ('WARN' if any(r.status=='WARN' for r in results) else 'PASS')}**", "",
         "| 항목 | 판정 | FAIL 쪽 | WARN 쪽 |", "|---|---|---|---|"]
    for r in results:
        L.append(f"| {r.name} | {r.status} | {fmt_pages(r.items,'FAIL') or '-'} | {fmt_pages(r.items,'WARN') or '-'} |")
    L.append("")
    for r in results:
        L.append(f"## {r.name}: {r.status}")
        if r.note:
            L.append(f"- 기준/요약: {r.note}")
        shown = r.items[:60]
        for lv, p, why in shown:
            L.append(f"- [{lv}] {('PDF %d쪽' % p) if p else '전체'}: {why}")
        if len(r.items) > 60:
            L.append(f"- … 외 {len(r.items)-60}건")
        L.append("")
    if pngs:
        L.append("## 문제 쪽 미리보기 (60dpi)")
        L.append(", ".join(f"p{p:03d}.png" for p in pngs))
    with open(os.path.join(out, "report.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L) + "\n")
    print("\n".join(L[:6 + len(results) + 2]))
    print(f"\n보고서: {os.path.join(out,'report.md')}")
    sys.exit(1 if has_fail else 0)


if __name__ == "__main__":
    main()
