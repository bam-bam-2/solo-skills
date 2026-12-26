#!/usr/bin/env python3
"""책 PDF를 받는 사람마다 다른 사본으로 만들고, 새어 나간 파일이 누구 것인지 찾는다.

  python3 named_copies.py make book.pdf --names names.csv --out copies/ [--owner "펴낸 곳"] [--font 한글글꼴.ttf] [--skip-visible 1,58]
  python3 named_copies.py trace 의심되는파일.pdf
  python3 named_copies.py trace --id 1a2b3c4d          사진이나 캡처에서 읽은 사본 번호로 찾기

names.csv 는 한 줄에 '이름,이메일(없어도 됨)'이다. 사본마다 여백에 이름과 사본 번호가 한 줄 들어가고,
보이지 않는 글자와 아주 옅은 대각선 글자로도 같은 번호를 남긴다. 어느 번호가 누구 것인지는 copies/manifest.csv 에 쌓인다.
manifest.csv 를 잃으면 찾을 수 없으니 지우지 않는다. PyMuPDF가 필요하다. (pip install pymupdf)

캡처나 사진으로 퍼지면 눈에 보이는 줄만 남는다. 새는 것을 막는 도구가 아니라 새어 나간 곳을 찾는 도구다.
"""
import argparse, csv, hashlib, os, re, secrets, sys, time, random
from datetime import datetime
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")
try:
    import pymupdf as fitz
except ImportError:
    import fitz

CONF = Path.home() / ".config" / "named_copies"
SALT = CONF / "salt"
REGISTRY = CONF / "manifests.txt"
MANIFEST_COLS = ["이름", "이메일", "사본ID", "파일명", "sha256", "생성시각"]
COPYRIGHT_KEYS = ["판권", "발행", "저작권", "ISBN", "©"]
ID_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-f]{8}(?![0-9a-fA-F])")


def get_salt():
    CONF.mkdir(parents=True, exist_ok=True)
    if not SALT.exists():
        SALT.write_text(secrets.token_hex(32))
    os.chmod(SALT, 0o600)
    return SALT.read_text().strip()


def parse_pages(s, n):
    out = set()
    for part in (s or "").split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1); out.update(range(int(a), int(b) + 1))
        else:
            out.add(int(part))
    return {p for p in out if 1 <= p <= n}


def find_font(src_pdf, given):
    folder = Path(src_pdf).resolve().parent
    cands = [given] if given else sorted(folder.glob("fonts/*.ttf")) + [
        Path.home() / "Library/Fonts/NanumGothic.ttf", "/System/Library/Fonts/Supplemental/AppleGothic.ttf"]
    for c in cands:
        if c and Path(c).exists():
            return c
    sys.exit("한글 글꼴 파일(.ttf)을 --font 로 정해 주세요.")


def content_rects(page):
    """쪽의 실제 내용(글·이미지·그림) 영역들. 쪽 전체 크기 배경은 제외."""
    W, H = page.rect.width, page.rect.height
    rs = []
    for b in page.get_text("dict")["blocks"]:
        r = fitz.Rect(b["bbox"])
        if b["type"] == 0:
            for ln in b["lines"]:
                for sp in ln["spans"]:
                    if sp["text"].strip():
                        rs.append(fitz.Rect(sp["bbox"]))
        else:
            rs.append(r)
    for im in page.get_image_info():
        rs.append(fitz.Rect(im["bbox"]))
    for d in page.get_drawings():
        r = d["rect"]
        if r.width >= W * 0.9 and r.height >= H * 0.9:
            continue
        if r.is_empty and r.width == 0 and r.height == 0:
            continue
        rs.append(fitz.Rect(r))
    return [r & page.rect for r in rs if not (r & page.rect).is_empty or r.width * r.height > 0]


def bg_is_dark(page, rect):
    pm = page.get_pixmap(clip=rect, dpi=30)
    px = pm.samples
    n = pm.n
    if not px:
        return False
    tot = cnt = 0
    for i in range(0, len(px) - n + 1, n):
        tot += 0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2]; cnt += 1
    return (tot / cnt) < 110


def fit_font_size(font, text, maxw, start, minsize=4.2):
    s = start
    while s > minsize and font.text_length(text, fontsize=s) > maxw:
        s -= 0.2
    return s


def read_names(path):
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.reader(f):
            if not r or not r[0].strip() or r[0].strip().startswith("#"):
                continue
            if r[0].strip() == "이름":
                continue
            r = [c.strip() for c in r] + ["", ""]
            rows.append((r[0], r[1], r[2]))
    return rows


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def stamp_copy(src, dst, name, cid, owner, font_path, skip_visible, skip_hidden):
    doc = fitz.open(src)
    n = doc.page_count
    font = fitz.Font(fontfile=font_path)
    rnd = random.Random(int(cid, 16))
    visible = f"{name}님께만 드리는 자료입니다 · 무단 배포·공유 금지 · {owner} · {cid}" if owner else \
        f"{name}님께만 드리는 자료입니다 · 무단 배포·공유 금지 · {cid}"
    notice = f"이 사본은 {name}님께 개별 전달된 것으로, 다른 사람에게 전달하거나 공개할 수 없습니다."
    warns = []
    copyright_done = False
    for pno in range(n):
        page = doc[pno]
        page.insert_font(fontname="nc", fontfile=font_path)
        W, H = page.rect.width, page.rect.height
        rects = content_rects(page)
        cbottom = max([r.y1 for r in rects if r.y1 < H - 3] or [0])
        pg = pno + 1
        # 보이는 줄
        if pg not in skip_visible:
            size = fit_font_size(font, visible, W - 2 * 40, 5.6)
            tw = font.text_length(visible, fontsize=size)
            y_base = H - 17.0  # 아래 여백 안쪽(판 밖 방지: 아래 11pt 이상 띄움)
            top = y_base - size * 0.95
            band = fitz.Rect((W - tw) / 2 - 1, top, (W + tw) / 2 + 1, y_base + size * 0.3)
            clash = [r for r in rects if (r & band).get_area() > 0 or (r.y1 > top - 2 and r.y0 < band.y1 and r.x1 > band.x0 and r.x0 < band.x1)]
            if clash:
                # 내용 최하단 아래로 밀어본다
                y_base = max(cbottom + 4 + size, y_base)
                top = y_base - size * 0.95
                band = fitz.Rect(band.x0, top, band.x1, y_base + size * 0.3)
                if band.y1 > H - 8:
                    warns.append(f"{pg}쪽: 보이는 줄 자리 없음")
                    clash = True
                else:
                    clash = [r for r in rects if (r & band).get_area() > 0]
                    if clash:
                        warns.append(f"{pg}쪽: 보이는 줄이 내용과 겹침")
            dark = bg_is_dark(page, fitz.Rect(band.x0, band.y0, band.x1, band.y1))
            col = (0.62, 0.62, 0.62) if not dark else (0.55, 0.55, 0.55)
            page.insert_text((band.x0 + 1, y_base), visible, fontname="nc", fontsize=size, fill=col, fill_opacity=0.9)
            # 판권 쪽 추가 안내
            if not copyright_done:
                t = page.get_text()
                if any(k in t for k in COPYRIGHT_KEYS) and ("©" in t or "판권" in t or "저작권" in t):
                    tb = [b for b in page.get_text("blocks") if b[4].strip()]
                    cb = max(b[3] for b in tb if b[3] < y_base - 6)
                    x0 = min(b[0] for b in tb)
                    s2 = fit_font_size(font, notice, W - x0 - 40, 6.8, 5)
                    y2 = cb + 14 + s2
                    if y2 < top - 4:
                        page.insert_text((x0, y2), notice, fontname="nc", fontsize=s2, fill=(0.45, 0.45, 0.45))
                        copyright_done = True
                    else:
                        warns.append(f"{pg}쪽: 판권 안내 자리 없음")
        else:
            dark = bg_is_dark(page, fitz.Rect(0, 0, W, H))
        # 투명 글씨 (a) 렌더 모드 3: 위·아래 여백(가장자리 3mm 안쪽)에 쪽마다 위치를 바꿔 4번
        if pg not in skip_hidden:
            tag = f"{name} {cid}"
            sz = 4.5
            tw = font.text_length(tag, fontsize=sz)
            half = W / 2
            for row_y in (17.0, H - 11.5):
                for lo, hi in ((16.0, half - tw - 4), (half + 4, W - tw - 16)):
                    x = rnd.uniform(lo, max(lo + 1, hi))
                    page.insert_text((x, row_y), tag, fontname="nc", fontsize=sz, render_mode=3)
            # (b) 아주 옅은 대각선 큰 글씨(불투명도 3%). 글자가 아니라 반투명 그림으로 넣어 본문 글자와 겹침 판정에 안 걸리게 한다
            big = f"{name}  {cid}"
            bs = 34
            bw = font.text_length(big, fontsize=bs)
            tmp = fitz.open(); tp = tmp.new_page(width=W, height=H)
            tp.insert_font(fontname="nc", fontfile=font_path)
            c = fitz.Point(W / 2 + rnd.uniform(-15, 15), H / 2 + rnd.uniform(-30, 30))
            tp.insert_text(fitz.Point(c.x - bw / 2, c.y), big, fontname="nc", fontsize=bs,
                           fill=(1, 1, 1) if dark else (0, 0, 0), fill_opacity=0.03,
                           morph=(c, fitz.Matrix(-35)))
            png = tp.get_pixmap(dpi=150, alpha=True).tobytes("png")
            tmp.close()
            page.insert_image(page.rect, stream=png, overlay=True)
    md = dict(doc.metadata or {})
    md["subject"] = f"사본 {cid}"
    md["keywords"] = f"copy-id:{cid}"
    doc.set_metadata(md)
    try:
        doc.subset_fonts()
    except Exception as e:
        print("  (폰트 서브셋 실패, 전체 임베드로 저장):", str(e)[:60])
    doc.save(dst, garbage=4, deflate=True)
    doc.close()
    return warns


def load_manifest(path):
    p = Path(path)
    if not p.exists():
        return []
    with open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def cmd_make(a):
    src = Path(a.pdf)
    if not src.exists():
        sys.exit("원본 없음")
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    names = read_names(a.names)
    if not names:
        sys.exit("names.csv에 사람이 없음")
    n = fitz.open(src).page_count
    skip_v = parse_pages(a.skip_visible, n)
    skip_h = parse_pages(a.skip_hidden, n)
    font_path = find_font(src, a.font)
    salt = get_salt()
    mpath = out / "manifest.csv"
    rows = load_manifest(mpath)
    existing = {r["사본ID"] for r in rows}
    new_file = not mpath.exists()
    for name, mail, memo in names:
        t0 = time.time()
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cid = hashlib.sha256(f"{name}|{ts}|{salt}".encode()).hexdigest()[:8]
        while cid in existing:
            cid = hashlib.sha256(f"{name}|{ts}|{salt}|{secrets.token_hex(4)}".encode()).hexdigest()[:8]
        existing.add(cid)
        fn = f"{src.stem}_{name}님.pdf"
        dst = out / fn
        warns = stamp_copy(str(src), str(dst), name, cid, a.owner, font_path, skip_v, skip_h)
        sh = sha256_file(dst)
        with open(mpath, "a", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(MANIFEST_COLS); new_file = False
            w.writerow([name, mail, cid, fn, sh, ts])
        print(f"{name}: {cid}  {fn}  {dst.stat().st_size/1e6:.2f}MB  {time.time()-t0:.1f}초" + (f"  경고 {warns}" if warns else ""))
    CONF.mkdir(parents=True, exist_ok=True)
    reg = REGISTRY.read_text().split("\n") if REGISTRY.exists() else []
    if str(mpath.resolve()) not in reg:
        with open(REGISTRY, "a") as f:
            f.write(str(mpath.resolve()) + "\n")
    print("manifest:", mpath)


def all_manifests(extra, hint=None):
    ps = []
    if extra:
        ps.append(Path(extra))
    if hint:
        ps.append(Path(hint).resolve().parent / "manifest.csv")
    ps.append(Path.cwd() / "manifest.csv")
    if REGISTRY.exists():
        ps += [Path(x) for x in REGISTRY.read_text().split("\n") if x.strip()]
    seen, rows = set(), []
    for p in ps:
        if str(p) in seen or not p.exists():
            continue
        seen.add(str(p))
        for r in load_manifest(p):
            r["_m"] = str(p); rows.append(r)
    return rows


def cmd_trace(a):
    ids = {}  # id -> [출처]
    if a.id:
        ids[a.id.lower().strip()] = ["직접 입력"]
        hint = None
    else:
        hint = a.target
        t = Path(a.target)
        if not t.exists():
            sys.exit("파일 없음")
        text = ""
        if t.suffix.lower() == ".pdf":
            d = fitz.open(t)
            md = d.metadata or {}
            mtxt = " ".join(str(v) for v in md.values() if v)
            for m in ID_RE.findall(mtxt):
                ids.setdefault(m, []).append("메타데이터")
            for i, p in enumerate(d):
                pt = p.get_text()
                for m in ID_RE.findall(pt):
                    ids.setdefault(m, []).append(f"{i+1}쪽 텍스트(보이는 줄·투명 글씨)")
        else:
            text = t.read_text(errors="ignore")
            for m in ID_RE.findall(text):
                ids.setdefault(m, []).append("텍스트")
    rows = all_manifests(a.manifest, hint)
    if not rows:
        print("manifest를 못 찾음 (--manifest 지정)")
    found = False
    for cid, srcs in ids.items():
        hit = [r for r in rows if r["사본ID"].lower() == cid]
        if not hit:
            continue
        found = True
        r = hit[0]
        from collections import Counter
        c = Counter("텍스트(%d쪽)" % len({x.split("쪽")[0] for x in srcs if "쪽" in x}) if "쪽" in x else x.split("(")[0] for x in srcs)
        print(f"일치: 사본ID {cid} → {r['이름']} ({r.get('이메일') or '이메일 없음'})  생성 {r['생성시각']}  파일 {r['파일명']}")
        print("  발견 위치:", ", ".join(f"{k} {v}회" for k, v in c.items()))
        if hint and hint.lower().endswith(".pdf"):
            print("  파일 sha256 일치(원본 그대로):", sha256_file(hint) == r["sha256"])
    if not found:
        print("manifest와 일치하는 사본 ID를 못 찾음. 후보 8자리:", list(ids)[:10])
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser(description="이름별 사본 만들기와 추적")
    sp = ap.add_subparsers(dest="cmd", required=True)
    m = sp.add_parser("make"); m.add_argument("pdf"); m.add_argument("--names", required=True); m.add_argument("--out", required=True)
    m.add_argument("--owner", default=""); m.add_argument("--skip-visible", default="1"); m.add_argument("--skip-hidden", default="")
    m.add_argument("--font", default="")
    t = sp.add_parser("trace"); t.add_argument("target", nargs="?"); t.add_argument("--id"); t.add_argument("--manifest")
    a = ap.parse_args()
    if a.cmd == "trace" and not (a.target or a.id):
        sys.exit("파일 또는 --id 필요")
    {"make": cmd_make, "trace": cmd_trace}[a.cmd](a)


if __name__ == "__main__":
    main()
