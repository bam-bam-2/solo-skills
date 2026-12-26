#!/usr/bin/env python3
"""승인받은 답글을 하나씩 간격을 두고 올린다. 기본은 미리보기이고 --go 를 붙여야 올라간다.

  python3 post_replies.py pending.json          올릴 답글을 본다
  python3 post_replies.py pending.json --go     30~45초 간격으로 올린다

입력은 collect.py pending 결과에 reply 를 채운 JSON이다. reply 가 빈 댓글은 건너뛴다.
올리기 직전에 댓글이 그대로 있는지, 쓴 사람이 맞는지, 내가 이미 답했는지 다시 확인한다.
결과는 <입력 파일>.log.jsonl 에 한 줄씩 남고, 다시 돌리면 이미 올린 댓글은 건너뛴다.
"""
import argparse
import json
import os
import random
import sys
import time

from threads_api import call


def main():
    ap = argparse.ArgumentParser(description="스레드 답글 올리기 (기본은 미리보기)")
    ap.add_argument("file")
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--gap", type=float, nargs=2, default=[30, 45], metavar=("최소초", "최대초"))
    ap.add_argument("--max", type=int, default=50, help="한 번에 올릴 최대 개수")
    args = ap.parse_args()

    rows = [r for r in json.load(open(args.file, encoding="utf-8")) if (r.get("reply") or "").strip()]
    log_path = args.file + ".log.jsonl"
    done = set()
    if os.path.exists(log_path):
        for line in open(log_path, encoding="utf-8"):
            row = json.loads(line)
            if row["result"] in ("posted", "unknown"):
                done.add(row["comment_id"])
    todo = [r for r in rows if r["comment_id"] not in done][:args.max]

    seen = {}
    for n, r in enumerate(todo, 1):
        text = r["reply"].strip()
        same = seen.get(text)
        seen.setdefault(text, n)
        print("[{}] @{}: {}\n     -> {}{}".format(n, r["user"], r["text"].replace("\n", " ")[:80], text,
                                               "   (주의: {}번과 똑같은 답글)".format(same) if same else ""))
    if not args.go:
        print("\n{}개를 올릴 예정입니다. 미리보기예요. 올리려면 --go 를 붙이세요.".format(len(todo)))
        return

    me = call("/me", fields="username")["username"]

    def log(row, result, **extra):
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(comment_id=row["comment_id"], user=row["user"], reply=row["reply"], result=result,
                                    at=time.strftime("%F %T"), **extra), ensure_ascii=False) + "\n")

    count = {"posted": 0, "skipped": 0, "failed": 0}
    for n, r in enumerate(todo, 1):
        cid = r["comment_id"]
        try:
            now = call("/" + cid, fields="username")
            kids = call("/{}/replies".format(cid), fields="username").get("data", [])
        except RuntimeError as e:
            count["skipped"] += 1; log(r, "gone", why=str(e)); print("[{}] 댓글을 읽을 수 없어 건너뜀: {}".format(n, e)); continue
        if now.get("username") != r["user"]:
            count["skipped"] += 1; log(r, "mismatch", actual=now.get("username")); print("[{}] 쓴 사람이 달라 건너뜀".format(n)); continue
        if any(k.get("username") == me for k in kids):
            count["skipped"] += 1; log(r, "already"); print("[{}] 이미 답한 댓글이라 건너뜀".format(n)); continue
        try:
            box = call("/me/threads", method="POST", media_type="TEXT", text=r["reply"].strip(), reply_to_id=cid)
            for _ in range(20):
                time.sleep(float(os.environ.get("THREADS_POLL_MS", 3000)) / 1000)
                if call("/" + box["id"], fields="status").get("status") == "FINISHED":
                    break
        except RuntimeError as e:
            count["failed"] += 1; log(r, "failed", why=str(e)); print("[{}] 실패: {}".format(n, e)); continue
        try:
            done_id = call("/me/threads_publish", method="POST", creation_id=box["id"])["id"]
            count["posted"] += 1; log(r, "posted", reply_id=done_id); print("[{}] 올림 @{}".format(n, r["user"]))
        except RuntimeError as e:
            # 발행 요청이 실패로 돌아와도 실제로는 올라갔을 수 있다. 자동으로 다시 올리지 않는다.
            count["failed"] += 1; log(r, "unknown", why=str(e)); print("[{}] 올라갔는지 확실하지 않음. 계정에서 확인하세요: {}".format(n, e))
        if n < len(todo):
            time.sleep(random.uniform(*args.gap))
    print("올림 {posted} / 건너뜀 {skipped} / 실패 {failed}".format(**count))
    sys.exit(1 if count["failed"] else 0)


if __name__ == "__main__":
    main()
