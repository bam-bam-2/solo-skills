#!/usr/bin/env python3
"""답글을 쓰기 위한 재료 2가지를 공식 API로 모은다. 읽기만 한다.

  python3 collect.py pairs   --since 2026-10-01 -o pairs.json      내가 예전에 단 답글 (댓글과 짝)
  python3 collect.py pending --since 2026-12-20 -o pending.json    아직 답하지 않은 댓글

토큰: 환경변수 THREADS_TOKEN (threads_basic, threads_read_replies 권한)
"""
import argparse
import json
import sys

from threads_api import call, conversation, pages


def main():
    ap = argparse.ArgumentParser(description="스레드 댓글과 내 답글 모으기")
    ap.add_argument("what", choices=["pairs", "pending"])
    ap.add_argument("--since", required=True, help="이 날짜 뒤에 올린 글만 본다 (예: 2026-12-01)")
    ap.add_argument("--posts", type=int, default=200, help="볼 글의 최대 개수")
    ap.add_argument("--skip", help="답하지 않기로 한 댓글 ID 목록 JSON")
    ap.add_argument("-o", "--out", required=True)
    args = ap.parse_args()

    me = call("/me", fields="username")["username"]
    skip = set(json.load(open(args.skip, encoding="utf-8"))) if args.skip else set()
    posts = pages("/me/threads", limit=args.posts, fields="id,text,timestamp,media_type,permalink", since=args.since)
    out = []
    for n, post in enumerate(posts, 1):
        items = conversation(post["id"])
        by_id = {c["id"]: c for c in items}
        parent = lambda c: (c.get("replied_to") or {}).get("id")
        mine = [c for c in items if c.get("username") == me]
        if args.what == "pairs":
            for c in mine:
                q = by_id.get(parent(c))
                if q and q.get("username") != me and q.get("text") and c.get("text"):
                    out.append({"comment": q["text"], "reply": c["text"], "at": c["timestamp"]})
        else:
            answered = {parent(c) for c in mine}
            talked = {by_id[parent(c)]["username"] for c in mine if parent(c) in by_id}
            for c in items:
                if c.get("username") == me or parent(c) != post["id"] or c["id"] in answered or c["id"] in skip:
                    continue
                out.append({
                    "comment_id": c["id"], "user": c["username"], "text": c.get("text", ""), "at": c["timestamp"],
                    "already_talked": c["username"] in talked,       # 같은 글에서 이미 주고받은 사람
                    "post_id": post["id"], "post_text": post.get("text", ""), "post_media": post.get("media_type"),
                    "permalink": post.get("permalink"),
                    "my_replies_here": [m["text"] for m in mine if m.get("text")][:15],
                    "reply": "",
                })
        print("글 {}/{} 확인, 모은 것 {}개".format(n, len(posts), len(out)), file=sys.stderr)
    out.sort(key=lambda x: x["at"])
    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("{}개를 {} 에 저장했습니다.".format(len(out), args.out))


if __name__ == "__main__":
    main()
