#!/usr/bin/env python3
"""네이버 메일을 브라우저 없이 읽고 보낸다 (IMAP / SMTP).

  python3 naver_mail.py list [-n 20] [--from someone@example.com] [--unread] [--sent]
  python3 naver_mail.py read 1234 [--save 폴더]          본문을 보고, 첨부를 폴더에 저장한다
  python3 naver_mail.py send --to a@example.com --subject "제목" --body-file 본문.txt [--attach 파일] [--reply 1234] [--go]

보내기는 기본이 미리보기다. --go 를 붙여야 실제로 나가고, 나간 뒤 보낸메일함에서 다시 확인한다.
읽어도 '읽음'으로 바뀌지 않는다. 지우거나 옮기는 기능은 없다.

환경변수 (또는 --env-file 로 지정한 .env 파일)
  NAVER_MAIL_USER           네이버 아이디 또는 메일 주소
  NAVER_MAIL_APP_PASSWORD   애플리케이션 비밀번호 (네이버 로그인 비밀번호가 아니다)
표준 라이브러리만 쓴다.
"""
import argparse
import email
import html
import imaplib
import mimetypes
import os
import re
import smtplib
import ssl
import sys
import time
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.utils import formataddr, make_msgid
from pathlib import Path

IMAP = os.environ.get("MAIL_IMAP_HOST", "imap.naver.com")
SMTP = os.environ.get("MAIL_SMTP_HOST", "smtp.naver.com")


def account(env_file):
    values = dict(os.environ)
    if env_file:
        for line in Path(env_file).expanduser().read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#"):
                values.setdefault(key.strip(), value.strip().strip("\"'"))
    user, pw = values.get("NAVER_MAIL_USER"), values.get("NAVER_MAIL_APP_PASSWORD")
    if not user or not pw:
        sys.exit("NAVER_MAIL_USER 와 NAVER_MAIL_APP_PASSWORD 가 필요합니다. --env-file 로 .env 를 지정해도 됩니다.")
    return (user if "@" in user else user + "@naver.com"), pw


def text(value):
    return str(make_header(decode_header(value or ""))).replace("\n", " ").strip()


def open_box(user, pw, sent=False):
    box = imaplib.IMAP4_SSL(IMAP, 993)
    box.login(user, pw)
    name = "INBOX"
    if sent:
        names = [b.decode("utf-8", "replace") for b in box.list()[1]]
        hit = next((n for n in names if "\\Sent" in n), None) or next((n for n in names if "Sent" in n), None)
        if not hit:
            sys.exit("보낸메일함을 찾지 못했습니다.")
        name = hit.rsplit('"/"', 1)[-1].strip().strip('"')
    if box.select('"{}"'.format(name), readonly=True)[0] != "OK":
        sys.exit("메일함을 열지 못했습니다: " + name)
    return box


def fetch(box, uid, what="(BODY.PEEK[])"):
    data = box.uid("fetch", str(uid), what)[1]
    if not data or not isinstance(data[0], tuple):
        sys.exit("그 번호의 메일이 없습니다: {}".format(uid))
    return email.message_from_bytes(data[0][1])


def cmd_list(args):
    box = open_box(*account(args.env_file), sent=args.sent)
    query = []
    if args.sender:
        query += ["FROM", '"{}"'.format(args.sender)]
    if args.unread:
        query += ["UNSEEN"]
    uids = box.uid("search", None, *(query or ["ALL"]))[1][0].split()[-args.n:]
    for uid in reversed(uids):
        m = fetch(box, uid.decode(), "(BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
        print("{} | {} | {} | {}".format(uid.decode(), text(m["Date"])[:22], text(m["To"] if args.sent else m["From"])[:40], text(m["Subject"])))
    print("{}통".format(len(uids)))


def body_of(msg):
    plain = rich = ""
    for part in msg.walk():
        if part.get_filename() or part.is_multipart():
            continue
        raw = part.get_payload(decode=True) or b""
        s = raw.decode(part.get_content_charset() or "utf-8", "replace")
        if part.get_content_type() == "text/plain":
            plain += s
        elif part.get_content_type() == "text/html":
            rich += s
    if not plain.strip() and rich:
        s = re.sub(r"(?is)<(script|style).*?</\1>", "", rich)
        s = re.sub(r"(?i)<br\s*/?>|</(p|div|tr|li|h\d)>", "\n", s)
        plain = re.sub(r"\n\s*\n+", "\n\n", html.unescape(re.sub(r"<[^>]+>", "", s)))
    return plain.strip(), rich


def cmd_read(args):
    msg = fetch(open_box(*account(args.env_file), sent=args.sent), args.uid)
    plain, rich = body_of(msg)
    for key in ("From", "To", "Cc", "Date", "Subject"):
        if msg[key]:
            print("{}: {}".format(key, text(msg[key])))
    print("\n" + plain + "\n")
    for part in msg.walk():
        if not part.get_filename():
            continue
        name = Path(text(part.get_filename())).name
        data = part.get_payload(decode=True) or b""
        print("첨부: {} ({:,} 바이트)".format(name, len(data)))
        if args.save:
            folder = Path(args.save).expanduser()
            folder.mkdir(parents=True, exist_ok=True)
            target = folder / name
            n = 1
            while target.exists():
                target = folder / "{}-{}{}".format(Path(name).stem, n, Path(name).suffix)
                n += 1
            target.write_bytes(data)
            print("  저장: {}".format(target))
    # 대용량 첨부는 메일에 들어 있지 않고 본문에 링크로만 온다. 기한이 지나면 받을 수 없다.
    links = sorted(set(re.findall(r"https?://bigfile\.mail\.naver\.com/[^\s\"'<>]+", html.unescape(rich))))
    for link in links:
        print("대용량 첨부 링크: " + link)


def cmd_send(args):
    user, pw = account(args.env_file)
    body = Path(args.body_file).expanduser().read_text(encoding="utf-8")
    msg = EmailMessage()
    msg["From"] = formataddr((args.name, user)) if args.name else user
    msg["To"] = ", ".join(args.to)
    if args.cc:
        msg["Cc"] = ", ".join(args.cc)
    msg["Subject"] = args.subject
    msg["Message-ID"] = make_msgid(domain=user.split("@")[1])
    if args.reply:
        # 원래 메일의 Message-ID를 넣어야 상대 메일함에서 한 대화로 묶인다.
        origin = fetch(open_box(user, pw), args.reply, "(BODY.PEEK[HEADER.FIELDS (MESSAGE-ID REFERENCES)])")
        mid = " ".join((origin["Message-ID"] or "").split())
        msg["In-Reply-To"] = mid
        msg["References"] = " ".join(((origin["References"] or "") + " " + mid).split())
    if args.html:
        msg.set_content("HTML 메일입니다. HTML을 볼 수 있는 앱에서 열어 주세요.")
        msg.add_alternative(body, subtype="html")
    else:
        msg.set_content(body)
    for raw in args.attach:
        path = Path(raw).expanduser()
        kind, sub = (mimetypes.guess_type(path.name)[0] or "application/octet-stream").split("/", 1)
        msg.add_attachment(path.read_bytes(), maintype=kind, subtype=sub, filename=path.name)

    size = len(msg.as_bytes())
    print("보내는 사람: {}\n받는 사람: {}{}\n제목: {}\n첨부: {}\n크기: {:.1f}MB\n\n{}\n".format(
        msg["From"], msg["To"], "\n참조: " + msg["Cc"] if args.cc else "", args.subject,
        ", ".join(Path(a).name for a in args.attach) or "없음", size / 1e6, body))
    if not args.go:
        print("미리보기입니다. 보내려면 --go 를 붙이세요.")
        return
    with smtplib.SMTP_SSL(SMTP, 465, context=ssl.create_default_context(), timeout=60) as s:
        s.login(user, pw)
        refused = s.send_message(msg)
    print("보냈습니다." + (" 거절된 주소: {}".format(refused) if refused else ""))
    want = len(args.attach)
    for _ in range(5):
        time.sleep(4)
        box = open_box(user, pw, sent=True)
        for uid in reversed(box.uid("search", None, "ALL")[1][0].split()[-10:]):
            got = fetch(box, uid.decode())
            if got["Message-ID"] and got["Message-ID"].strip() == msg["Message-ID"]:
                have = sum(1 for p in got.walk() if p.get_filename())
                print("보낸메일함에서 확인했습니다. 첨부 {}개{}".format(have, "" if have == want else " (보낸 것은 {}개)".format(want)))
                return
    print("보낸메일함에서 아직 찾지 못했습니다. 메일함에서 직접 확인하세요. 바로 다시 보내지 마세요.", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser(description="네이버 메일 읽기·보내기")
    ap.add_argument("--env-file")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.set_defaults(run=cmd_list)
    p.add_argument("-n", type=int, default=20); p.add_argument("--from", dest="sender")
    p.add_argument("--unread", action="store_true"); p.add_argument("--sent", action="store_true")
    p = sub.add_parser("read"); p.set_defaults(run=cmd_read)
    p.add_argument("uid"); p.add_argument("--save"); p.add_argument("--sent", action="store_true")
    p = sub.add_parser("send"); p.set_defaults(run=cmd_send)
    p.add_argument("--to", action="append", required=True); p.add_argument("--cc", action="append", default=[])
    p.add_argument("--subject", required=True); p.add_argument("--body-file", required=True)
    p.add_argument("--name", help="보내는 사람 이름"); p.add_argument("--html", action="store_true")
    p.add_argument("--attach", action="append", default=[]); p.add_argument("--reply", metavar="메일번호")
    p.add_argument("--go", action="store_true")
    args = ap.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
