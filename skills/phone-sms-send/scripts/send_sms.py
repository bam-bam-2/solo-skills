#!/usr/bin/env python3
"""맥 메시지 앱으로 내 휴대폰 번호에서 문자를 한 명씩 보낸다. 기본은 미리보기이고 --go 를 붙여야 나간다.

  python3 send_sms.py 명단.csv 본문.txt            누구에게 어떤 글이 어떤 길로 갈지 본다
  python3 send_sms.py 명단.csv 본문.txt --go       한 명씩 보내고 기록한다
  python3 send_sms.py 명단.csv 본문.txt --check    보낸 결과를 메시지 앱 기록에서 확인한다

명단은 '이름,번호' 두 칸짜리 CSV다. 본문의 {이름} 은 그 사람 이름으로 바뀐다.
보낸 사람은 <명단>.sent.jsonl 에 바로 적는다. 중간에 끊겨도 다시 돌리면 남은 사람에게만 간다.

준비: 아이폰 설정에서 이 맥으로 '문자 메시지 전달'을 켠다. 실행하는 앱에 자동화(메시지)와 전체 디스크 접근 권한을 준다.
계정을 이름으로 찾지 못하는 맥에서는 SMS_ACCOUNT_ID, IMESSAGE_ACCOUNT_ID 환경변수에 계정 id 를 넣는다.
"""
import argparse
import csv
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import unicodedata
from datetime import datetime

DB = os.path.expanduser(os.environ.get("IMSG_DB", "~/Library/Messages/chat.db"))
APPLE = 978307200
SCRIPT = '''
on run argv
  set msg to read (POSIX file (item 2 of argv)) as «class utf8»
  set kind to item 3 of argv
  set acc to item 4 of argv
  tell application "Messages"
    if acc is not "" then
      set svc to account id acc
    else if kind is "iMessage" then
      set svc to 1st account whose service type = iMessage
    else
      set svc to 1st account whose service type = SMS
    end if
    send msg to (participant (item 1 of argv) of svc)
  end tell
end run
'''


def normalize(raw):
    d = re.sub(r"\D", "", raw)
    if d.startswith("82"):
        d = "0" + d[2:].lstrip("0")
    return "+82" + d[1:] if re.fullmatch(r"01[016789]\d{7,8}", d) else None


def last_service(phone):
    """이 번호와 마지막으로 주고받은 방식. 아이메시지로 대화하던 번호에 SMS로 보내면 실패할 수 있다."""
    try:
        with sqlite3.connect("file:{}?mode=ro".format(DB), uri=True) as c:
            row = c.execute("SELECT m.service FROM message m JOIN handle h ON m.handle_id=h.ROWID "
                            "WHERE h.id=? AND m.error=0 ORDER BY m.date DESC LIMIT 1", (phone,)).fetchone()
    except sqlite3.Error as e:
        sys.exit("메시지 기록을 읽을 수 없습니다 ({}). 전체 디스크 접근 권한을 확인하세요.".format(e))
    return "iMessage" if row and row[0] == "iMessage" else "SMS"


def result_of(phone, since):
    with sqlite3.connect("file:{}?mode=ro".format(DB), uri=True) as c:
        row = c.execute("SELECT m.service, m.is_sent, m.is_delivered, m.error FROM message m JOIN handle h ON m.handle_id=h.ROWID "
                        "WHERE h.id=? AND m.is_from_me=1 AND m.date>=? ORDER BY m.date DESC LIMIT 1",
                        (phone, int((since - APPLE - 5) * 1e9))).fetchone()
    if not row:
        return "기록 없음"
    service, sent, delivered, error = row
    if error:
        return "실패 (오류 {})".format(error)
    if delivered:
        return "도착 ({})".format(service)
    return "보냄, 도착 신호 없음 ({})".format(service) if sent else "보내는 중"


def main():
    ap = argparse.ArgumentParser(description="맥 메시지 앱으로 문자 한 명씩 보내기 (기본은 미리보기)")
    ap.add_argument("people"); ap.add_argument("message")
    ap.add_argument("--go", action="store_true"); ap.add_argument("--check", action="store_true")
    ap.add_argument("--gap", type=float, default=8, help="사람 사이 간격(초)")
    args = ap.parse_args()

    # 한글이 자모로 쪼개진 채(NFD) 나가면 안드로이드에서 글자와 링크가 깨진다. 항상 완성형으로 맞춘다.
    template = unicodedata.normalize("NFC", open(args.message, encoding="utf-8").read().strip())
    log_path = args.people + ".sent.jsonl"
    log = {}
    if os.path.exists(log_path):
        for line in open(log_path, encoding="utf-8"):
            row = json.loads(line); log[row["phone"]] = row

    people, seen, bad = [], set(), 0
    for row in csv.reader(open(args.people, encoding="utf-8-sig")):
        if len(row) < 2 or row[0].strip() in ("이름", "name"):
            continue
        name, phone = unicodedata.normalize("NFC", row[0].strip()), normalize(row[1])
        if not phone:
            print("번호가 이상해서 뺐습니다: {} {}".format(name, row[1])); bad += 1; continue
        if phone in seen:
            print("번호가 겹쳐서 뺐습니다: {}".format(name)); continue
        seen.add(phone); people.append((name, phone))

    if args.check:
        for name, phone in people:
            r = log.get(phone)
            print("{}: {}".format(name, result_of(phone, r["ts"]) if r else "아직 안 보냄"))
        return

    todo = [(n, p, last_service(p)) for n, p in people if p not in log]
    print("명단 {}명, 이미 보냄 {}명, 이번에 보낼 사람 {}명\n".format(len(people), len(people) - len(todo), len(todo)))
    for n, p, s in todo:
        print("- {} {} ({})".format(n, p[:6] + "****" + p[-4:], s))
    if todo:
        print("\n보낼 글 (첫 사람 기준)\n----\n{}\n----".format(template.replace("{이름}", todo[0][0])))
    left = re.findall(r"\{[^}]*\}", template.replace("{이름}", ""))
    if left:
        sys.exit("본문에 채워지지 않은 칸이 있습니다: " + ", ".join(left))
    if not args.go:
        print("미리보기입니다. 보내려면 --go 를 붙이세요."); return
    if bad:
        sys.exit("번호가 이상한 사람이 있습니다. 명단을 고친 다음 보내세요.")

    tmp = "/tmp/send_sms_{}.txt".format(os.getpid())
    for i, (name, phone, service) in enumerate(todo):
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(template.replace("{이름}", name))
        account = os.environ.get("IMESSAGE_ACCOUNT_ID" if service == "iMessage" else "SMS_ACCOUNT_ID", "")
        now = time.time()
        r = subprocess.run(["osascript", "-", phone, tmp, service, account], input=SCRIPT, text=True, capture_output=True, timeout=60)
        if r.returncode:
            # 오류가 나도 실제로 나갔을 수 있다. 같은 사람에게 자동으로 다시 보내지 않는다.
            print("{}: 메시지 앱 오류. 여기서 멈춥니다.\n{}".format(name, r.stderr.strip()), file=sys.stderr)
            print("이 사람에게 갔는지 메시지 앱에서 눈으로 확인한 다음 이어서 하세요.", file=sys.stderr)
            os.remove(tmp); sys.exit(1)
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"name": name, "phone": phone, "service": service, "ts": now, "at": datetime.now().strftime("%F %T")}, ensure_ascii=False) + "\n")
        print("{}/{} {}".format(i + 1, len(todo), name))
        if i < len(todo) - 1:
            time.sleep(args.gap)
    os.remove(tmp)
    print("\n실패 표시는 1~2분 뒤에 찍히기도 합니다. 2분 뒤에 --check 로 확인하세요.")


if __name__ == "__main__":
    main()
