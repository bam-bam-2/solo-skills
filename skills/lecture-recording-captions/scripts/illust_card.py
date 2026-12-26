#!/usr/bin/env python3
"""화면 한쪽에 띄울 정보 카드(620x400, 투명 배경)를 만든다. ImageMagick이 필요하다.

  python3 illust_card.py --out card.png --font 글꼴.ttf --title "수입은 두 갈래" --line "1. 멤버십" --line "2. 행사" --warn "섞지 않는다"

글꼴에 없는 기호(화살표, 동그라미 숫자, 가운뎃점)는 빈칸으로 나온다. 만든 뒤 반드시 눈으로 본다.
"""
import argparse
import shutil
import subprocess
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--title", required=True)
    ap.add_argument("--font", required=True, help="한글이 들어 있는 글꼴 파일")
    ap.add_argument("--line", action="append", default=[], help="3줄까지")
    ap.add_argument("--warn", default=""); ap.add_argument("--note", default="")
    ap.add_argument("--accent", default="#FFD400"); ap.add_argument("--background", default="#12121AE6"); ap.add_argument("--text", default="#FFFFFF")
    a = ap.parse_args()
    magick = shutil.which("magick") or shutil.which("convert")
    if not magick:
        sys.exit("ImageMagick이 없습니다. (brew install imagemagick)")
    q = lambda s: s.replace("\\", "\\\\").replace("'", "\\'")
    write = lambda x, y, s: ["-draw", "text {},{} '{}'".format(x, y, q(s))]
    cmd = [magick, "-size", "620x400", "xc:none", "-fill", a.background, "-stroke", a.accent, "-strokewidth", "3",
           "-draw", "roundrectangle 4,4 616,396 20,20", "-stroke", "none", "-font", a.font,
           "-fill", a.accent, "-pointsize", "34", *write(40, 72, a.title)]
    y, step = 130, 90 if len(a.line) < 3 else 64
    if a.line:
        last = y + step * (len(a.line) - 1)
        cmd += ["-stroke", a.accent, "-strokewidth", "6", "-draw", "line 70,{} 70,{}".format(y - 20, last + 20)]
        for i in range(len(a.line)):
            cmd += ["-draw", "line 70,{0} 140,{0}".format(y + step * i)]
        cmd += ["-stroke", "none", "-fill", a.text, "-pointsize", "32"]
        for i, s in enumerate(a.line):
            cmd += write(160, y + step * i + 12, s)
        y = last + step
    if a.warn:
        cmd += ["-fill", "#FF9D9D", "-pointsize", "28", *write(160, min(y + 10, 330), a.warn)]
        y += 60
    if a.note:
        cmd += ["-fill", "#B9B4C0", "-pointsize", "24", *write(40, min(y + 30, 372), a.note)]
    subprocess.run(cmd + [a.out], check=True)
    print("만들었습니다: " + a.out)


if __name__ == "__main__":
    main()
