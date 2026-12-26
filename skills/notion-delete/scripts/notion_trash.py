#!/usr/bin/env python3
"""노션 페이지를 휴지통으로 보낸다. 기본은 미리보기이고, --go 를 붙여야 실제로 옮긴다.

  python3 notion_trash.py <페이지 주소 또는 ID> [...]             무엇이 지워질지 보기만 한다
  python3 notion_trash.py --go <페이지 주소 또는 ID> [...]        휴지통으로 옮긴다
  python3 notion_trash.py --restore --go <페이지 주소 또는 ID>    휴지통에서 되살린다

토큰은 환경변수 NOTION_TOKEN(또는 NOTION_API_KEY)에서 읽는다. --env-file 로 .env 파일을 지정할 수도 있다.
완전 삭제는 노션 API가 지원하지 않는다. 휴지통에 있는 동안은 되살릴 수 있다.
표준 라이브러리만 쓴다.
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("NOTION_API_BASE", "https://api.notion.com/v1")
VERSION = "2026-12-01"
HEX32 = re.compile(r"[0-9a-f]{32}", re.I)


def page_id(raw):
    """주소나 ID에서 페이지 ID 32자리를 꺼낸다.

    데이터베이스 안에서 페이지를 옆으로 열면 주소가 .../<DB ID>?v=<보기 ID>&p=<페이지 ID> 꼴이다.
    이때 앞의 ID를 쓰면 엉뚱한 대상이 되므로 p 값을 먼저 본다.
    """
    text = raw.strip()
    if "://" in text:
        parts = urllib.parse.urlsplit(text)
        query = urllib.parse.parse_qs(parts.query)
        if query.get("p"):
            found = HEX32.findall(query["p"][0].replace("-", ""))
            if found:
                return found[-1].lower()
        if query.get("v"):
            raise ValueError("데이터베이스 보기 주소입니다. 지울 페이지를 연 다음 그 주소를 넣으세요: " + text)
        text = parts.path
    found = HEX32.findall(text.replace("-", ""))
    if not found:
        raise ValueError("페이지 ID를 찾을 수 없습니다: " + raw)
    return found[-1].lower()


def read_token(env_file):
    for key in ("NOTION_TOKEN", "NOTION_API_KEY"):
        if os.environ.get(key):
            return os.environ[key]
    if env_file:
        with open(os.path.expanduser(env_file), encoding="utf-8") as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                if key in ("NOTION_TOKEN", "NOTION_API_KEY") and value:
                    return value.strip().strip("\"'")
    return None


def call(method, path, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method, headers={
        "Authorization": "Bearer " + token,
        "Content-Type": "application/json",
        "Notion-Version": VERSION,
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as res:
                return json.load(res)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            if e.code == 429 and attempt < 3:
                time.sleep(float(e.headers.get("Retry-After") or 1))
                continue
            try:
                detail = json.loads(detail).get("message", detail)
            except ValueError:
                pass
            hint = " (페이지를 연결에 공유했는지 확인하세요)" if e.code == 404 else ""
            raise RuntimeError("노션 응답 {}: {}{}".format(e.code, detail, hint))


def title_of(page):
    for prop in (page.get("properties") or {}).values():
        if prop.get("type") == "title":
            return "".join(t.get("plain_text", "") for t in prop.get("title", [])) or "(제목 없음)"
    return "(제목 없음)"


def children(pid, token):
    """함께 휴지통으로 가는 하위 페이지·데이터베이스 이름. 첫 100개 블록만 본다."""
    try:
        rows = call("GET", "/blocks/{}/children?page_size=100".format(pid), token).get("results", [])
    except RuntimeError:
        return []
    names = []
    for b in rows:
        kind = b.get("type")
        if kind in ("child_page", "child_database"):
            names.append((b.get(kind) or {}).get("title") or "(제목 없음)")
    return names


def main():
    ap = argparse.ArgumentParser(description="노션 페이지를 휴지통으로 보낸다 (기본은 미리보기)")
    ap.add_argument("pages", nargs="+", help="페이지 주소 또는 ID")
    ap.add_argument("--go", action="store_true", help="실제로 실행한다")
    ap.add_argument("--restore", action="store_true", help="휴지통에서 되살린다")
    ap.add_argument("--env-file", help="토큰이 들어 있는 .env 파일")
    args = ap.parse_args()

    token = read_token(args.env_file)
    if not token:
        sys.exit("NOTION_TOKEN 환경변수가 없습니다. --env-file 로 .env 파일을 지정해도 됩니다.")

    want = not args.restore
    word = "휴지통으로" if want else "되살리기"
    failed = 0
    for raw in args.pages:
        try:
            pid = page_id(raw)
            page = call("GET", "/pages/" + pid, token)
            name = title_of(page)
            print("- {} | 마지막 수정 {} | {}".format(name, page.get("last_edited_time", "?")[:10], page.get("url", pid)))
            if bool(page.get("in_trash")) == want:
                print("  이미 그 상태라 건너뜁니다.")
                continue
            if want:
                subs = children(pid, token)
                if subs:
                    print("  하위 페이지 {}개도 함께 갑니다: {}".format(len(subs), ", ".join(subs[:5]) + (" ..." if len(subs) > 5 else "")))
            if not args.go:
                continue
            done = call("PATCH", "/pages/" + pid, token, {"in_trash": want})
            if bool(done.get("in_trash")) != want:
                raise RuntimeError("요청은 받아졌지만 상태가 바뀌지 않았습니다.")
            print("  완료: " + word)
        except (ValueError, RuntimeError, urllib.error.URLError) as e:
            failed += 1
            print("  실패: {}".format(e), file=sys.stderr)
    if not args.go:
        print("\n미리보기입니다. 실제로 하려면 --go 를 붙이세요. ({})".format(word))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
