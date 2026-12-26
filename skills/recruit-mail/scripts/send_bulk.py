#!/usr/bin/env python3
"""메일을 한 사람씩 따로 보낸다. 기본은 미리보기이고 --go 를 붙여야 나간다.

  python3 send_bulk.py --html 메일.html --subject "(광고) 제목" --to 받을사람.csv              점검만 한다
  python3 send_bulk.py --html 메일.html --subject "(광고) 제목" --test me@example.com --go     나에게 한 통
  python3 send_bulk.py --html 메일.html --subject "(광고) 제목" --to 받을사람.csv --go          실제로 보낸다

받을사람.csv 는 pick_recipients.py 가 만든 '이름,이메일' 파일이다. 본문과 제목의 {이름} 은 그 사람 이름으로 바뀐다.
보낸 사람은 <받을사람.csv>.sent.jsonl 에 남고, 다시 돌리면 남은 사람에게만 간다.

환경변수: SMTP_HOST(기본 smtp.naver.com), SMTP_USER(메일 주소), SMTP_PASSWORD(앱 비밀번호)
"""
import argparse
import csv
import html
import json
import os
import re
import smtplib
import ssl
import sys
import time
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path


def plain(source):
    s = re.sub(r"(?is)<(script|style|head).*?</\1>", "", source)
    s = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", s)
    s = html.unescape(re.sub(r"<[^>]+>", "", s))
    return "\n".join(l.strip() for l in s.splitlines() if l.strip())


def check(subject, body, ad):
    """광고 메일은 제목 맨 앞 (광고), 본문에 보내는 사람 정보와 수신거부 방법이 있어야 한다 (정보통신망법 제50조)."""
    stop = []
    if ad and not subject.startswith("(광고)"):
        stop.append("제목이 (광고)로 시작하지 않습니다")
    if ad and not re.search(r"수신\s*거부", body):
        stop.append("본문에 수신거부 안내가 없습니다")
    if ad and not re.search(r"unsubscribe", body, re.I):
        stop.append("본문에 영문 수신거부(unsubscribe) 안내가 없습니다")
    if ad and not re.search(r"\d{2,4}-\d{3,4}-\d{4}|\d{4}-\d{4}", body):
        stop.append("본문에 보내는 곳 전화번호가 없습니다")
    left = set(re.findall(r"\{[^{}\s]{1,20}\}", subject + body)) - {"{이름}"}
    if left:
        stop.append("채워지지 않은 칸이 있습니다: " + ", ".join(sorted(left)))
    return stop


def main():
    ap = argparse.ArgumentParser(description="메일 한 사람씩 보내기 (기본은 미리보기)")
    ap.add_argument("--html", required=True); ap.add_argument("--subject", required=True)
    where = ap.add_mutually_exclusive_group(required=True)
    where.add_argument("--to", help="받을사람.csv"); where.add_argument("--test", help="시험 메일을 받을 주소")
    ap.add_argument("--name", default="", help="보내는 사람 이름")
    ap.add_argument("--not-ad", action="store_true", help="광고가 아닌 안내 메일 (표시 점검을 건너뛴다)")
    ap.add_argument("--no-name", default="안녕하세요", help="이름이 없는 사람에게 {이름} 대신 넣을 말")
    ap.add_argument("--gap", type=float, default=2.0); ap.add_argument("--go", action="store_true")
    args = ap.parse_args()

    source = Path(args.html).expanduser().read_text(encoding="utf-8")
    text = plain(source)
    stop = check(args.subject, text, not args.not_ad)
    if args.test:
        people, log_path = [("", args.test)], None
    else:
        with open(args.to, encoding="utf-8-sig", newline="") as f:
            people = [(r["이름"].strip(), r["이메일"].strip()) for r in csv.DictReader(f)]
        log_path = args.to + ".sent.jsonl"
    done = set()
    if log_path and os.path.exists(log_path):
        done = {json.loads(l)["mail"].lower() for l in open(log_path, encoding="utf-8")}
    todo = [p for p in people if p[1].lower() not in done]

    print("제목: {}\n\n{}\n".format(args.subject, text))
    print("받을 사람 {}명 (이미 보낸 {}명 제외)".format(len(todo), len(people) - len(todo)))
    for name, mail in todo[:5]:
        print("  {} {}".format(name or "(이름 없음)", mail))
    if len(todo) > 5:
        print("  ... 외 {}명".format(len(todo) - 5))
    if stop:
        print("\n보낼 수 없습니다.\n- " + "\n- ".join(stop), file=sys.stderr); sys.exit(1)
    if not args.go:
        print("\n미리보기입니다. 보내려면 --go 를 붙이세요."); return

    user, pw = os.environ.get("SMTP_USER", ""), os.environ.get("SMTP_PASSWORD", "")
    if "@" not in user or not pw:
        sys.exit("SMTP_USER(메일 주소)와 SMTP_PASSWORD 환경변수가 필요합니다.")
    host = os.environ.get("SMTP_HOST", "smtp.naver.com")
    failed = []
    for i, (name, mail) in enumerate(todo, 1):
        fill = lambda s: s.replace("{이름}", name or args.no_name)
        msg = EmailMessage()
        msg["From"] = formataddr((args.name, user)); msg["To"] = mail; msg["Subject"] = fill(args.subject)
        msg["Message-ID"] = make_msgid(domain=user.split("@")[1])
        msg["List-Unsubscribe"] = "<mailto:{}?subject=unsubscribe>".format(user)
        msg.set_content(fill(text)); msg.add_alternative(fill(source).replace("\r\n", "\n"), subtype="html")
        try:
            with smtplib.SMTP_SSL(host, 465, context=ssl.create_default_context(), timeout=60) as s:
                s.login(user, pw); s.send_message(msg)
        except smtplib.SMTPAuthenticationError:
            sys.exit("로그인에 실패했습니다. 앱 비밀번호를 확인하세요.")
        except Exception as e:
            failed.append(mail); print("{}/{} 실패 {} ({})".format(i, len(todo), mail, e)); continue
        if log_path:
            with open(log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"mail": mail, "id": msg["Message-ID"], "at": time.strftime("%F %T")}) + "\n")
        print("{}/{} 보냄 {}".format(i, len(todo), mail))
        if i < len(todo):
            time.sleep(args.gap)
    print("\n보냄 {}명, 실패 {}명. 서버가 받았다는 뜻이고 도착했다는 뜻은 아닙니다. 반송 메일을 확인하세요.".format(len(todo) - len(failed), len(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
