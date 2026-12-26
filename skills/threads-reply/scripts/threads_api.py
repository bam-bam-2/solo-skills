"""스레드 공식 API를 부르는 공통 함수. 다른 스크립트가 가져다 쓴다."""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API = os.environ.get("THREADS_API_BASE", "https://graph.threads.com/v1.0")


def token():
    value = os.environ.get("THREADS_TOKEN")
    if not value:
        sys.exit("THREADS_TOKEN 환경변수가 없습니다.")
    return value


def call(path, method="GET", **params):
    """path는 '/me' 같은 경로이거나, API가 돌려준 다음 쪽 주소 전체다."""
    if path.startswith("http"):
        url, data = path, None
    else:
        query = urllib.parse.urlencode(dict(params, access_token=token()))
        url = API + path + ("?" + query if method == "GET" else "")
        data = query.encode() if method == "POST" else None
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method), timeout=40) as res:
                return json.load(res)
        except urllib.error.HTTPError as e:
            try:
                message = json.load(e)["error"]["message"]
            except Exception:
                message = "HTTP {}".format(e.code)
            # 쓰기 요청은 다시 보내지 않는다. 이미 올라갔는데 응답만 실패했을 수 있다.
            if method == "POST" or e.code in (400, 401, 403) or attempt == 2:
                raise RuntimeError(message)
        except urllib.error.URLError as e:
            if method == "POST" or attempt == 2:
                raise RuntimeError(str(e))
        time.sleep(2 * (attempt + 1))


def pages(path, limit=None, **params):
    rows, nxt = [], path
    while nxt:
        page = call(nxt, **(params if nxt == path else {}))
        rows += page.get("data", [])
        if limit and len(rows) >= limit:
            return rows[:limit]
        nxt = (page.get("paging") or {}).get("next")
    return rows


def conversation(post_id):
    # 댓글이 100개를 넘으면 다음 쪽이 있다. 끝까지 읽지 않으면 최근 댓글이 통째로 빠진다.
    return pages("/{}/conversation".format(post_id), fields="id,text,username,timestamp,replied_to")
