"""전사 조각(세그먼트)을 다루는 공통 함수.

세그먼트 하나는 {"s": 시작초, "e": 끝초, "t": 문장, "words": [{"w": 어절, "s": 시작초, "e": 끝초}]} 꼴이다.
"""
import glob
import json
import os

CHUNK_LINES = 120


def spread(text, start, end):
    """어절마다 시각이 없을 때, 글자 수에 비례해 시간을 나눠 준다."""
    tokens = text.split()
    total = sum(len(t) for t in tokens) or 1
    words, done = [], 0
    for tok in tokens:
        a = start + (end - start) * done / total
        done += len(tok)
        words.append({"w": tok, "s": round(a, 2), "e": round(start + (end - start) * done / total, 2)})
    return words


def save_for_fix(segs, work):
    """segs_new.json 과, 교정에 넣을 chunks/*.tsv 를 만든다."""
    folder = os.path.join(work, "chunks")
    os.makedirs(folder, exist_ok=True)
    for old in glob.glob(os.path.join(folder, "*")) + glob.glob(os.path.join(work, "fixed", "*")):
        os.remove(old)
    with open(os.path.join(work, "segs_new.json"), "w", encoding="utf-8") as f:
        json.dump(segs, f, ensure_ascii=False)
    for i in range(0, len(segs), CHUNK_LINES):
        with open(os.path.join(folder, "c{:03d}.tsv".format(i // CHUNK_LINES)), "w", encoding="utf-8") as f:
            for j, seg in enumerate(segs[i:i + CHUNK_LINES]):
                f.write("{}\t{}\n".format(i + j, seg["t"].replace("\t", " ").replace("\n", " ")))
    print("문장 {}개, 마지막 {:.1f}분, 교정 묶음 {}개".format(
        len(segs), segs[-1]["e"] / 60 if segs else 0, (len(segs) + CHUNK_LINES - 1) // CHUNK_LINES))
