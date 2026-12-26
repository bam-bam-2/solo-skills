#!/usr/bin/env python3
"""모집 메일을 받으면 안 되는 사람을 걸러 명단을 만든다. 메일을 보내지는 않는다.

  python3 pick_recipients.py --from 후보.csv --exclude 신청자.csv --exclude 기존멤버.csv --exclude 수신거부.csv -o 받을사람.csv

CSV 첫 줄에 '이름'(name)과 '이메일'(email) 칸 이름이 있어야 한다. 이름 칸은 없어도 된다.
결과는 2개다: 받을사람.csv, 그리고 누구를 왜 뺐는지 적은 받을사람.excluded.csv
"""
import argparse
import csv
import re
import sys
from pathlib import Path

NAME, MAIL = ("이름", "성함", "name"), ("이메일", "메일", "email", "e-mail")


def rows(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        heads = {(h or "").strip().lower(): h for h in reader.fieldnames or []}
        name = next((heads[k] for k in NAME if k in heads), None)
        mail = next((heads[k] for k in MAIL if k in heads), None)
        if not mail and not name:
            sys.exit("{}: 첫 줄에서 이름·이메일 칸을 찾지 못했습니다.".format(path))
        for r in reader:
            yield (r.get(name) or "").strip() if name else "", (r.get(mail) or "").strip() if mail else ""


def key(mail):
    """비교용 주소. 지메일은 점과 + 뒤를 무시하므로 같은 사람으로 본다."""
    local, _, host = mail.lower().partition("@")
    if host in ("gmail.com", "googlemail.com"):
        local, host = local.split("+")[0].replace(".", ""), "gmail.com"
    return local + "@" + host


def near(a, b):
    """앞부분이 두 글자 이내로 다른 주소. 오타이거나 같은 사람의 다른 주소일 수 있다."""
    if abs(len(a) - len(b)) > 2 or min(len(a), len(b)) < 6:
        return False
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        now = [i]
        for j, y in enumerate(b, 1):
            now.append(min(prev[j] + 1, now[-1] + 1, prev[j - 1] + (x != y)))
        prev = now
    return prev[-1] <= 2


def main():
    ap = argparse.ArgumentParser(description="모집 메일 받을 사람 고르기")
    ap.add_argument("--from", dest="source", required=True)
    ap.add_argument("--exclude", action="append", default=[], required=True, help="빼야 할 사람 명단. 여러 번 쓸 수 있다")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    mails, names = {}, {}
    for path in args.exclude:
        label = Path(path).stem
        for name, mail in rows(path):
            if "@" in mail:
                mails.setdefault(key(mail), label)
            if name:
                names.setdefault(re.sub(r"\s", "", name), label)

    keep, drop, seen = [], [], set()
    for name, mail in rows(args.source):
        flat, k = re.sub(r"\s", "", name), key(mail)
        reason = None
        if not re.fullmatch(r"[^@\s,;]+@[^@\s,;]+\.[^@\s,;]+", mail):
            reason = "이메일 형식이 이상함"
        elif k in seen:
            reason = "후보 안에서 겹침"
        elif k in mails:
            reason = "이메일이 {} 에 있음".format(mails[k])
        elif flat and flat in names:
            reason = "이름이 {} 에 있음".format(names[flat])
        else:
            local = k.split("@")[0]
            twin = next((m for m in mails if near(local, m.split("@")[0])), None)
            part = next((n for n in names if len(flat) >= 2 and len(n) >= 2 and flat != n and (flat in n or n in flat)), None)
            if twin:
                reason = "확인 필요: {} 의 주소와 비슷함".format(mails[twin])
            elif part:
                reason = "확인 필요: {} 의 이름과 일부 같음".format(names[part])
        if reason:
            drop.append((name, mail, reason))
        else:
            seen.add(k); keep.append((name, mail))

    out = Path(args.out)
    with open(out, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("이름", "이메일"), *keep])
    side = out.with_suffix(".excluded.csv")
    with open(side, "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows([("이름", "이메일", "뺀 이유"), *drop])

    print("받을 사람 {}명: {}".format(len(keep), out))
    print("뺀 사람 {}명: {}".format(len(drop), side))
    count = {}
    for *_, reason in drop:
        count[reason] = count.get(reason, 0) + 1
    for reason, n in sorted(count.items(), key=lambda x: -x[1]):
        print("  {}명  {}".format(n, reason))


if __name__ == "__main__":
    main()
