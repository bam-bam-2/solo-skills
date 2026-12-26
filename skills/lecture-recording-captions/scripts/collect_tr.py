#!/usr/bin/env python3
"""10분씩 받아쓴 조각을 한 줄로 잇고, 지어낸 말을 걸러 교정할 수 있는 형태로 만든다.

  python3 collect_tr.py <작업 폴더>      <작업 폴더>/tr/a*.json -> segs_new.json, chunks/
"""
import glob
import json
import os
import re
import sys

from common import save_for_fix

STEP = int(os.environ.get("CHUNK_SEC", 600))


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    work = sys.argv[1]
    segs = []
    for path in sorted(glob.glob(os.path.join(work, "tr", "a*.json"))):
        n = int(re.search(r"a(\d+)\.json$", path).group(1))
        chars = 0
        for s in json.load(open(path, encoding="utf-8"))["segments"]:
            text = s["text"].strip()
            core = re.sub(r"[\s.,!?~]", "", text)
            if not core or (len(core) >= 3 and len(set(core)) <= 2):                     # "하하하하" 류
                continue
            if s.get("no_speech_prob", 0) > 0.85 and len(core) < 6:
                continue
            if s.get("compression_ratio", 0) > 2.6:                                      # 같은 말을 되풀이한 구간
                continue
            chars += len(core)
            words = [{"w": w["word"].strip(), "s": round(w["start"] + n * STEP, 2), "e": round(w["end"] + n * STEP, 2)}
                     for w in s.get("words", []) if w["word"].strip()]
            segs.append({"s": round(s["start"] + n * STEP, 2), "e": round(s["end"] + n * STEP, 2), "t": text, "words": words})
        print("조각 {}: {}자".format(n + 1, chars))                                       # 유난히 적은 조각은 다시 받아쓴다
    segs.sort(key=lambda x: x["s"])
    kept = []
    for s in segs:
        if kept and s["t"] == kept[-1]["t"] and s["s"] - kept[-1]["e"] < 3:
            continue
        kept.append(s)
    save_for_fix(kept, work)


if __name__ == "__main__":
    main()
