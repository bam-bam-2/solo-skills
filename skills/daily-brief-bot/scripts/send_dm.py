#!/usr/bin/env python3
"""표준입력으로 받은 글을 디스코드 DM으로 보낸다. 2,000자가 넘으면 줄 단위로 나눠 보낸다.

  python3 send_dm.py < brief.md

환경변수: DISCORD_BOT_TOKEN, DISCORD_USER_ID (봇과 받는 사람이 같은 서버에 있어야 한다)
"""
import json
import os
import sys
import urllib.error
import urllib.request

API = os.environ.get("DISCORD_API_BASE", "https://discord.com/api/v10")


def post(path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": "Bot " + os.environ["DISCORD_BOT_TOKEN"],
        "Content-Type": "application/json",
        # User-Agent가 없으면 Cloudflare가 403으로 막는다
        "User-Agent": "DiscordBot (https://github.com/bam-bam-2/solo-skills, 2.0)",
    })
    try:
        with urllib.request.urlopen(req, timeout=30) as res:
            return json.load(res)
    except urllib.error.HTTPError as e:
        sys.exit("디스코드 응답 {}: {}".format(e.code, e.read().decode("utf-8", "replace")[:200]))


def split(text, limit=1900):
    parts, now = [], ""
    for line in text.splitlines(keepends=True):
        if now and len(now) + len(line) > limit:
            parts.append(now)
            now = ""
        while len(line) > limit:          # 한 줄이 통째로 긴 경우만 중간에서 자른다
            parts.append(line[:limit])
            line = line[limit:]
        now += line
    return [p for p in parts + [now] if p.strip()]


def main():
    for key in ("DISCORD_BOT_TOKEN", "DISCORD_USER_ID"):
        if not os.environ.get(key):
            sys.exit(key + " 환경변수가 없습니다.")
    text = sys.stdin.read().strip()
    if not text:
        sys.exit("보낼 글이 비어 있습니다.")
    channel = post("/users/@me/channels", {"recipient_id": os.environ["DISCORD_USER_ID"]})["id"]
    parts = split(text)
    for part in parts:
        post("/channels/{}/messages".format(channel), {"content": part, "allowed_mentions": {"parse": []}})
    print("보냈습니다 ({}개로 나눔)".format(len(parts)))


if __name__ == "__main__":
    main()
