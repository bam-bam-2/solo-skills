#!/usr/bin/env python3
"""디스코드 채널이나 DM에 글을 올리고, 다시 읽어 제대로 올라갔는지 확인한다.

  python3 discord_post.py --channel 채널번호 --text 공지.txt                      미리보기
  python3 discord_post.py --channel 채널번호 --text 공지.txt --role 역할번호 --go    올리기
  python3 discord_post.py --user 사람번호 --text 글.txt --file report.pdf --go      DM으로 보내기
  python3 discord_post.py --channel 채널번호 --edit 메시지번호 --text 글.txt --go     올린 글 고치기

환경변수 DISCORD_BOT_TOKEN 이 있어야 한다. --go 가 없으면 아무것도 올리지 않는다.
"""
import argparse
import datetime
import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.request
import uuid

API = os.environ.get("DISCORD_API_BASE", "https://discord.com/api/v10")
LIMIT_TEXT, LIMIT_FILE = 2000, 20 * 1024 * 1024


def call(method, path, body=None, files=()):
    headers = {
        "Authorization": "Bot " + os.environ["DISCORD_BOT_TOKEN"],
        # 기본 User-Agent로 부르면 Cloudflare가 403(1010)으로 막는다
        "User-Agent": "DiscordBot (https://github.com/bam-bam-2/solo-skills, 2.0)",
    }
    data = None
    if files:
        edge = uuid.uuid4().hex
        parts = ['--{}\r\nContent-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json\r\n\r\n{}\r\n'
                 .format(edge, json.dumps(body)).encode()]
        for i, f in enumerate(files):
            kind = mimetypes.guess_type(f)[0] or "application/octet-stream"
            parts.append('--{}\r\nContent-Disposition: form-data; name="files[{}]"; filename="{}"\r\nContent-Type: {}\r\n\r\n'
                         .format(edge, i, os.path.basename(f), kind).encode())
            with open(f, "rb") as fh:
                parts.append(fh.read())
            parts.append(b"\r\n")
        data = b"".join(parts) + "--{}--\r\n".format(edge).encode()
        headers["Content-Type"] = "multipart/form-data; boundary=" + edge
    elif body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    for _ in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path, data=data, headers=headers, method=method), timeout=60) as r:
                raw = r.read()
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            text = e.read().decode("utf-8", "replace")
            if e.code != 429:
                sys.exit("디스코드 응답 {}: {}".format(e.code, text[:300]))
            try:                                    # 너무 빨리 부르면 기다릴 시간을 알려 준다
                wait = float(json.loads(text).get("retry_after", 2))
            except ValueError:
                wait = 2
            time.sleep(min(wait, 60) + 0.5)
    sys.exit("디스코드가 계속 기다리라고 합니다. 나중에 다시 하세요.")


def main():
    p = argparse.ArgumentParser(description="디스코드에 글 올리기")
    to = p.add_mutually_exclusive_group(required=True)
    to.add_argument("--channel", help="채널 번호")
    to.add_argument("--user", help="DM을 받을 사람 번호")
    p.add_argument("--text", required=True, help="본문 파일")
    p.add_argument("--file", action="append", default=[], help="붙일 파일. 여러 번 쓸 수 있다")
    p.add_argument("--role", help="부를 역할 번호. 그 역할을 가진 사람 모두에게 알림이 간다")
    p.add_argument("--edit", help="고칠 메시지 번호. 이 봇이 쓴 글이어야 한다")
    p.add_argument("--again", action="store_true", help="최근에 같은 글이 있어도 올린다")
    p.add_argument("--go", action="store_true", help="실제로 올린다")
    a = p.parse_args()
    if not os.environ.get("DISCORD_BOT_TOKEN"):
        sys.exit("DISCORD_BOT_TOKEN 환경변수가 없습니다.")

    with open(a.text, encoding="utf-8") as f:
        text = f.read().strip()
    if a.role:
        text = "<@&{}>\n{}".format(a.role, text)
    if not text and not a.file:
        sys.exit("본문이 비어 있습니다.")
    if len(text) > LIMIT_TEXT:
        sys.exit("{:,}자입니다. 디스코드는 한 번에 {:,}자까지 됩니다.".format(len(text), LIMIT_TEXT))
    for f in a.file:
        name = os.path.basename(f)
        if not name.isascii() or '"' in name:
            sys.exit("파일 이름을 영문과 숫자로 바꾸세요. 한글 이름은 잘릴 수 있습니다: " + name)
        if os.path.getsize(f) > LIMIT_FILE:
            sys.exit("파일이 20MiB를 넘습니다: " + name)

    me = call("GET", "/users/@me")
    if a.user:
        who = call("GET", "/users/" + a.user)
        where, channel, guild = "DM: {} ({})".format(who.get("global_name") or who["username"], who["username"]), None, "@me"
    else:
        channel, info = a.channel, call("GET", "/channels/" + a.channel)
        guild = info.get("guild_id", "@me")
        server = call("GET", "/guilds/" + guild)["name"] if guild != "@me" else "DM"
        where = "{} > #{}".format(server, info.get("name", "?"))

    print("보내는 봇  {}\n받는 곳    {}".format(me["username"], where))
    if a.file:
        print("붙일 파일  " + ", ".join("{} ({:,}KB)".format(os.path.basename(f), os.path.getsize(f) // 1024) for f in a.file))
    if a.role:
        print("알림       역할 {} 전체".format(a.role))
        if not 8 <= datetime.datetime.now().hour < 21:
            print("           지금은 밤입니다. 아침에 올리는 편이 낫습니다.")
    if a.edit:
        old = call("GET", "/channels/{}/messages/{}".format(channel, a.edit)) if channel else sys.exit("--edit는 --channel과 함께 씁니다.")
        if old["author"]["id"] != me["id"]:
            sys.exit("이 봇이 쓴 글이 아닙니다. 고칠 수 없습니다.")
        print("고칠 글    {}...".format(old["content"][:60].replace("\n", " ")))
    print("-" * 40 + "\n" + text + "\n" + "-" * 40)
    if not a.go:
        print("미리보기입니다. 올리려면 --go 를 붙이세요.")
        return

    if a.user:
        channel = call("POST", "/users/@me/channels", {"recipient_id": a.user})["id"]
    body = {"content": text, "allowed_mentions": {"parse": [], "roles": [a.role] if a.role else []}}
    if a.edit:
        sent = call("PATCH", "/channels/{}/messages/{}".format(channel, a.edit), body)
    else:
        same = [m for m in call("GET", "/channels/{}/messages?limit=30".format(channel))
                if m["author"]["id"] == me["id"] and m["content"] == text]
        if same and not a.again:
            sys.exit("같은 글이 이미 있습니다 ({}). 그래도 올리려면 --again 을 붙이세요.".format(same[0]["timestamp"][:16]))
        sent = call("POST", "/channels/{}/messages".format(channel), body, a.file)

    now = call("GET", "/channels/{}/messages/{}".format(channel, sent["id"]))     # 다시 읽어 확인한다
    ok = now["content"] == text and (a.edit or len(now.get("attachments", [])) == len(a.file))
    print(("확인했습니다: " if ok else "올렸지만 내용이 다릅니다. 직접 보세요: ") + "https://discord.com/channels/{}/{}/{}".format(guild, channel, sent["id"]))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
