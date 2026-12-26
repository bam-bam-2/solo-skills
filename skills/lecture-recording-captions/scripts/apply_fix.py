#!/usr/bin/env python3
"""고친 문장을 원래 시각에 다시 얹는다.

  python3 apply_fix.py <작업 폴더>      segs_new.json + fixed/*.tsv -> segs_final.json
"""
import glob
import json
import os
import sys

from common import spread


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    work = sys.argv[1]
    segs = json.load(open(os.path.join(work, "segs_new.json"), encoding="utf-8"))
    fixed = {}
    for path in sorted(glob.glob(os.path.join(work, "fixed", "c*.tsv"))):
        for line in open(path, encoding="utf-8"):
            n, sep, text = line.rstrip("\n").partition("\t")
            if sep and n.isdigit() and int(n) < len(segs):
                fixed[int(n)] = text.strip()
    changed = dropped = 0
    for i, text in fixed.items():
        s = segs[i]
        if text == s["t"]:
            continue
        old, tokens = s["words"], text.split()
        if not tokens:
            s["words"] = []; dropped += 1
        elif len(tokens) == len(old):
            for w, tok in zip(old, tokens):
                w["w"] = tok
            changed += 1
        else:
            s["words"] = spread(text, old[0]["s"] if old else s["s"], old[-1]["e"] if old else s["e"]); changed += 1
        s["t"] = text
    out = [s for s in segs if s["words"]]
    with open(os.path.join(work, "segs_final.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False)
    print("문장 {}개 중 {}개 고침, {}개 비움 (교정된 범위 {}/{})".format(len(segs), changed, dropped, len(fixed), len(segs)))


if __name__ == "__main__":
    main()
