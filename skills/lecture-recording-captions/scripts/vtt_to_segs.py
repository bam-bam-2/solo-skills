#!/usr/bin/env python3
"""줌 같은 회의 도구가 준 자막 파일(WEBVTT)을 교정할 수 있는 형태로 바꾼다. 받아쓰기를 따로 돌리지 않아도 된다.

  python3 vtt_to_segs.py meeting.vtt <작업 폴더>      -> segs_new.json, chunks/
"""
import re
import sys

from common import save_for_fix, spread

MAX_CHARS, MAX_SEC = 76, 6.0        # 이보다 길면 문장 단위로 나눈다


def sec(stamp):
    parts = [float(x) for x in stamp.strip().replace(",", ".").split(":")]
    return sum(v * 60 ** i for i, v in enumerate(reversed(parts)))


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    segs = []
    blocks = re.split(r"\n\s*\n", open(sys.argv[1], encoding="utf-8-sig").read().replace("\r\n", "\n"))
    for block in blocks:
        m = re.search(r"([\d:.,]+)\s+-->\s+([\d:.,]+)[^\n]*\n([\s\S]+)", block)
        if not m:
            continue
        start, end = sec(m.group(1)), sec(m.group(2))
        text = " ".join(m.group(3).split())
        text = re.sub(r"^[^:.?!]{1,30}:\s+", "", text)          # "이름: " 화자 표시를 뗀다
        text = re.sub(r"</?v[^>]*>", "", text).strip()
        if not text:
            continue
        parts = [text]
        if len(text) > MAX_CHARS or end - start > MAX_SEC:
            parts = [p for p in re.split(r"(?<=[.?!])\s+|(?<=요)\s+(?=[가-힣])", text) if p] or [text]
        total, t = sum(len(p) for p in parts), start
        for p in parts:
            stop = t + (end - start) * len(p) / total
            segs.append({"s": round(t, 2), "e": round(stop, 2), "t": p, "words": spread(p, t, stop)})
            t = stop
    save_for_fix(segs, sys.argv[2])


if __name__ == "__main__":
    main()
