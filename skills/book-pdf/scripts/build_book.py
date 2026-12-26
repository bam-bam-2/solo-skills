#!/usr/bin/env python3
"""마크다운 원고를 책 모양 PDF로 만든다. 표지, 표제지, 쪽번호가 달린 차례, 장 제목 머리글, 판권까지 붙인다.

  python3 build_book.py 원고.md --title "책 제목" --author "지은이" -o out/book.pdf
      [--subtitle 부제] [--cover 표지.jpg] [--publisher 펴낸곳] [--date 2027-01-05] [--isbn ...]
      [--css my.css] [--toc-depth 2] [--engine vivliostyle|weasyprint] [--epub]

원고 쓰는 법
  # 장 제목            한 장. 새 쪽에서 시작한다
  # 1부 제목 {.part}   부를 나누는 쪽
  ## 소제목            차례에 함께 들어간다 (--toc-depth 1 이면 뺀다)

필요한 것: pandoc, 그리고 조판 엔진 하나
  vivliostyle (기본)  Node.js 22 이상. npx 로 알아서 받는다. 크롬이 깔려 있으면 그것을 쓴다
  weasyprint          brew install weasyprint. 브라우저 없이 빠르지만 제목이 낱말 중간에서 줄바꿈될 수 있다
"""
import argparse
import base64
import html
import mimetypes
import os
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def run(cmd, **kw):
    done = subprocess.run(cmd, **kw)
    if done.returncode:
        sys.exit("실패했습니다: " + " ".join(map(str, cmd[:4])) + " ...")
    return done


def body_and_toc(source, depth):
    """장·절 제목에 영문 id를 새로 매기고 차례를 만든다. 한글 id는 차례의 쪽번호가 비는 원인이 된다."""
    count = {"ch": 0, "sec": 0}
    toc = []

    def one(m):
        level, attrs, inner = m.group(1), m.group(2), m.group(3).strip()
        part = bool(re.search(r'class="[^"]*\bpart\b', attrs))
        if level == "1":
            count["ch"] += 1; count["sec"] = 0
            hid = "ch-{:02d}".format(count["ch"])
            names = ["part"] if part else []
        else:
            count["sec"] += 1
            hid, names = "ch-{:02d}-{:02d}".format(count["ch"], count["sec"]), []
        if level == "1" or depth >= 2:
            kind = "part" if part else "ch" if level == "1" else "sub"
            toc.append('<a class="{}" href="#{}">{}</a>'.format(kind, hid, re.sub(r"<[^>]+>", "", inner)))
        return '<h{0} id="{1}"{2}>{3}</h{0}>'.format(level, hid, ' class="{}"'.format(" ".join(names)) if names else "", inner)

    return re.sub(r"<h([12])([^>]*)>(.*?)</h\1>", one, source, flags=re.S), toc


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("manuscript"); ap.add_argument("--title", required=True); ap.add_argument("--author", required=True)
    ap.add_argument("-o", "--out", default="book.pdf")
    for name in ("subtitle", "cover", "publisher", "isbn", "contact"):
        ap.add_argument("--" + name, default="")
    ap.add_argument("--date", default=date.today().isoformat()); ap.add_argument("--css", action="append", default=[])
    ap.add_argument("--toc-depth", type=int, default=2, choices=(1, 2))
    ap.add_argument("--engine", default="vivliostyle", choices=("vivliostyle", "weasyprint")); ap.add_argument("--epub", action="store_true")
    a = ap.parse_args()

    if not shutil.which("pandoc"):
        sys.exit("pandoc이 없습니다. (brew install pandoc)")
    src, out = Path(a.manuscript).resolve(), Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    e = html.escape
    raw = run(["pandoc", str(src), "-f", "markdown", "-t", "html5", "--wrap=none"], capture_output=True, text=True).stdout
    body, toc = body_and_toc(raw, a.toc_depth)
    if not toc:
        sys.exit("원고에 '# 제목'이 하나도 없습니다.")
    sub = '<div class="s">{}</div>'.format(e(a.subtitle)) if a.subtitle else ""
    if a.cover:
        image = Path(a.cover).expanduser()
        cover = '<div class="cover"><img src="data:{};base64,{}" alt=""></div>'.format(
            mimetypes.guess_type(image.name)[0] or "image/jpeg", base64.b64encode(image.read_bytes()).decode())
    else:
        cover = '<div class="cover plain"><div class="t">{}</div>{}<div class="a">{}</div></div>'.format(e(a.title), sub, e(a.author))
    rows = [("지은이", a.author), ("펴낸 곳", a.publisher), ("펴낸 날", a.date), ("ISBN", a.isbn), ("문의", a.contact)]
    colophon = "".join("<p>{} {}</p>".format(k, e(v)) for k, v in rows if v)
    css = "\n".join(Path(c).expanduser().read_text(encoding="utf-8") for c in [HERE.parent / "assets" / "book.css"] + a.css)
    doc = """<!DOCTYPE html>
<html lang="ko"><head><meta charset="utf-8"><title>{t}</title><meta name="author" content="{au}"><style>
{css}
</style></head><body>
{cover}
<div class="front title-page"><div class="t">{t}</div>{sub}<div class="a">{au}</div></div>
<nav class="front toc" role="doc-toc"><h2>차례</h2>{toc}</nav>
{body}
<div class="colophon"><p class="t">{t}</p>{colophon}<p>© {year} {au}. 저작권법에 따라 보호받는 저작물입니다.</p></div>
</body></html>""".format(t=e(a.title), au=e(a.author), sub=sub, cover=cover, toc="\n".join(toc), body=body, colophon=colophon,
                         year=a.date[:4], css=css)
    # 원고 옆에 두어야 원고에 적은 그림 경로가 그대로 맞는다
    page = src.parent / (".{}.book.html".format(src.stem))
    page.write_text(doc, encoding="utf-8")
    try:
        if a.engine == "vivliostyle":
            cmd = ["npx", "--yes", "@vivliostyle/cli@11", "build", str(page), "-o", str(out), "--single-doc", "--timeout", "600"]
            browser = os.environ.get("CHROME_BIN") or (CHROME if os.path.exists(CHROME) else "")
            run(cmd + (["--executable-browser", browser] if browser else []))
        else:
            if not shutil.which("weasyprint"):
                sys.exit("weasyprint가 없습니다. (brew install weasyprint)")
            run(["weasyprint", str(page), str(out)])
    finally:
        page.unlink(missing_ok=True)
    print("만들었습니다: {}".format(out))
    if a.epub:
        book = out.with_suffix(".epub")
        run(["pandoc", str(src), "-f", "markdown", "-t", "epub3", "-o", str(book), "--toc", "--toc-depth=2", "--resource-path", str(src.parent),
             "-M", "title=" + a.title, "-M", "author=" + a.author, "-M", "lang=ko"] + (["--epub-cover-image", a.cover] if a.cover else []))
        print("만들었습니다: {}".format(book))
    print("다음: python3 {} {}".format(HERE / "check_book.py", out))


if __name__ == "__main__":
    main()
