#!/usr/bin/env python3
"""줌 클라우드 녹화 목록을 보고, 화면·소리·자막 파일을 받는다. 읽기만 한다.

  python3 zoom_fetch.py                                  최근 30일 녹화 목록
  python3 zoom_fetch.py <회의 번호> <폴더>                그 회의의 파일 받기
      [--only audio_transcript,audio_only]  [--days 90]  [--user me@example.com]  [--env-file 파일]

ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET 을 환경변수나 --env-file 로 준다.
"""
import argparse
import base64
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, timedelta

API = os.environ.get("ZOOM_API_BASE", "https://api.zoom.us/v2")
DEFAULT = "shared_screen_with_speaker_view,shared_screen,active_speaker,audio_only,audio_transcript"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def load_env(path):
    for line in open(os.path.expanduser(path), encoding="utf-8"):
        k, sep, v = line.strip().partition("=")
        if sep and not k.startswith("#"):
            os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def fail(e, what):
    body = e.read().decode("utf-8", "replace")[:300]
    sys.exit("{} 실패 (HTTP {}): {}".format(what, e.code, body))


def token():
    try:
        account, cid, secret = (os.environ[k] for k in ("ZOOM_ACCOUNT_ID", "ZOOM_CLIENT_ID", "ZOOM_CLIENT_SECRET"))
    except KeyError as e:
        sys.exit("{} 가 없습니다. 환경변수나 --env-file 로 주세요.".format(e.args[0]))
    req = urllib.request.Request(
        os.environ.get("ZOOM_TOKEN_URL", "https://zoom.us/oauth/token"),
        urllib.parse.urlencode({"grant_type": "account_credentials", "account_id": account}).encode(),
        {"Authorization": "Basic " + base64.b64encode("{}:{}".format(cid, secret).encode()).decode()})
    try:
        return json.load(urllib.request.urlopen(req, timeout=30))["access_token"]
    except urllib.error.HTTPError as e:
        fail(e, "로그인")


def get(path, tok):
    try:
        return json.load(urllib.request.urlopen(urllib.request.Request(API + path, headers={"Authorization": "Bearer " + tok}), timeout=60))
    except urllib.error.HTTPError as e:
        fail(e, "조회")


def download(url, tok, dest):
    """첫 요청에만 토큰을 싣는다. 넘겨받은 주소에는 이미 서명이 들어 있다."""
    opener = urllib.request.build_opener(NoRedirect)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    for _ in range(5):
        try:
            res = opener.open(req, timeout=120)
            break
        except urllib.error.HTTPError as e:
            if e.code not in (301, 302, 303, 307, 308):
                fail(e, "내려받기")
            req = urllib.request.Request(urllib.parse.urljoin(req.full_url, e.headers["Location"]))
    else:
        sys.exit("주소가 계속 바뀌어 받지 못했습니다.")
    if "text/html" in res.headers.get("Content-Type", ""):
        sys.exit("파일이 아니라 웹 화면이 왔습니다. 앱 권한(cloud_recording:read)을 확인하세요.")
    part = dest + ".part"
    with open(part, "wb") as f:
        while True:
            chunk = res.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
    want = res.headers.get("Content-Length")
    if want and int(want) != os.path.getsize(part):
        sys.exit("받다가 끊겼습니다. 다시 실행하세요: " + part)
    os.replace(part, dest)


def main():
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("meeting", nargs="?"); ap.add_argument("folder", nargs="?", default=".")
    ap.add_argument("--only", default=DEFAULT); ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--user", default="me"); ap.add_argument("--env-file")
    a = ap.parse_args()
    if a.env_file:
        load_env(a.env_file)
    tok = token()
    if not a.meeting:
        end, found = date.today(), 0
        start = end - timedelta(days=a.days)
        while start <= end:                                          # 한 번에 한 달까지만 돌려준다
            to, page = min(start + timedelta(days=29), end), ""
            while True:
                data = get("/users/{}/recordings?page_size=100&from={}&to={}&next_page_token={}".format(
                    urllib.parse.quote(a.user), start, to, urllib.parse.quote(page)), tok)
                for m in data.get("meetings", []):
                    kinds = {f.get("recording_type") for f in m.get("recording_files", [])}
                    print("{}  {}  {:>4}분  {}  {}".format(
                        m["start_time"][:16].replace("T", " "), m["id"], m.get("duration", 0), "자막 있음" if "audio_transcript" in kinds else "자막 없음", m.get("topic", "")))
                    found += 1
                page = data.get("next_page_token") or ""
                if not page:
                    break
            start = to + timedelta(days=1)
        print("{}건 (시각은 협정 세계시. 한국은 9시간을 더한다)".format(found))
        return
    mid = a.meeting.replace(" ", "")
    if "/" in mid or mid.endswith("=="):
        mid = urllib.parse.quote(urllib.parse.quote(mid, safe=""), safe="")      # UUID는 두 번 감싸야 한다
    data, want = get("/meetings/{}/recordings".format(mid), tok), set(a.only.split(","))
    os.makedirs(a.folder, exist_ok=True)
    got = 0
    for i, f in enumerate(data.get("recording_files", [])):
        kind = f.get("recording_type") or f.get("file_type", "file").lower()
        if kind not in want or f.get("status") == "processing":
            continue
        dest = os.path.join(a.folder, "{:02d}_{}.{}".format(i + 1, kind, (f.get("file_extension") or "bin").lower()))
        if not (os.path.exists(dest) and os.path.getsize(dest) == f.get("file_size", -1)):
            download(f["download_url"], tok, dest)
        print("{}  {:.1f}MB".format(dest, os.path.getsize(dest) / 1e6))
        got += 1
    if not got:
        sys.exit("받을 파일이 없습니다. 있는 종류: " + ", ".join(sorted({f.get("recording_type") or f.get("file_type", "") for f in data.get("recording_files", [])})))


if __name__ == "__main__":
    main()
