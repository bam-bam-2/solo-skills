#!/usr/bin/env python3
"""맥 메시지 앱에 동기화된 아이폰 문자·아이메시지를 읽는다. 읽기만 하고 보내거나 지우지 않는다.

  python3 imsg.py recent [-n 20]            최근 메시지
  python3 imsg.py chats  [-n 20]            최근 대화 상대
  python3 imsg.py read <이름 또는 번호>       한 사람과 나눈 대화
  python3 imsg.py search <낱말>              본문에서 찾기
  python3 imsg.py code   [-n 5]             최근에 받은 인증번호만
  python3 imsg.py spam   [--days 365]       광고 문자를 보내는 곳과 수신거부 번호

공통 옵션: --json   --days N(최근 N일)   --me(내가 보낸 것)   --them(받은 것)

실행하는 앱(터미널 등)에 '전체 디스크 접근 권한'이 있어야 한다.
표준 라이브러리만 쓴다. pytypedstream 이 깔려 있으면 본문을 더 정확히 읽는다.
"""
import argparse, json, os, re, sqlite3, sys, glob
from datetime import datetime, timedelta

CHAT_DB = os.path.expanduser("~/Library/Messages/chat.db")
AB_GLOB = os.path.expanduser(
    "~/Library/Application Support/AddressBook/Sources/*/AddressBook-v22.abcddb")
APPLE_EPOCH = 978307200  # 2001-01-01


# ---------- 본문 디코딩 ----------
def _decode_heuristic(blob):
    try:
        s = blob.split(b"NSString")[1][5:]
        if s[0] == 0x81:
            n = int.from_bytes(s[1:3], "little"); s = s[3:]
        else:
            n = s[0]; s = s[1:]
        return s[:n].decode("utf-8", "replace")
    except Exception:
        return None


try:
    from typedstream.stream import TypedStreamReader

    def _decode_lib(blob):
        out = []
        for ev in TypedStreamReader.from_data(blob):
            if isinstance(ev, bytes):
                try:
                    out.append(ev.decode("utf-8"))
                except UnicodeDecodeError:
                    pass
        return max(out, key=len) if out else None
except Exception:
    _decode_lib = None


def body_of(text, blob):
    if text:
        return text
    if not blob:
        return None
    if _decode_lib:
        v = _decode_lib(blob)
        if v:
            return v
    return _decode_heuristic(blob)


# ---------- 연락처 ----------
def norm(num):
    if not num:
        return ""
    d = re.sub(r"[^0-9+]", "", num)
    if d.startswith("+82"):
        d = "0" + d[3:]
    elif d.startswith("82") and len(d) > 10:
        d = "0" + d[2:]
    return d[-10:] if len(d) >= 10 else d


def load_contacts():
    book = {}
    for path in glob.glob(AB_GLOB):
        try:
            c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            q = """SELECT p.ZFULLNUMBER, r.ZFIRSTNAME, r.ZLASTNAME, r.ZORGANIZATION
                   FROM ZABCDPHONENUMBER p JOIN ZABCDRECORD r ON p.ZOWNER = r.Z_PK"""
            for num, fn, ln, org in c.execute(q):
                name = ((ln or "") + (fn or "")).strip() or (org or "").strip()
                if num and name:
                    book.setdefault(norm(num), name)
            c.close()
        except Exception:
            pass
    return book


# ---------- 조회 ----------
def connect():
    if not os.path.exists(CHAT_DB):
        sys.exit("chat.db를 찾을 수 없습니다. 메시지 앱을 한 번 실행해 주세요.")
    try:
        return sqlite3.connect(f"file:{CHAT_DB}?mode=ro", uri=True)
    except sqlite3.OperationalError as e:
        sys.exit(f"chat.db를 열 수 없습니다 ({e}). 시스템 설정 > 개인정보 보호 및 보안 > 전체 디스크 접근 권한에 이 터미널을 추가하세요.")


BASE = """
SELECT m.date, m.is_from_me, m.service, h.id, m.text, m.attributedBody,
       c.display_name, m.cache_has_attachments
FROM message m
LEFT JOIN handle h ON m.handle_id = h.ROWID
LEFT JOIN chat_message_join cmj ON cmj.message_id = m.ROWID
LEFT JOIN chat c ON c.ROWID = cmj.chat_id
"""


def fetch(conn, where="", params=(), limit=20, days=None):
    conds = [w for w in [where] if w]
    if days:
        cut = int((datetime.now() - timedelta(days=days)).timestamp() - APPLE_EPOCH) * 10**9
        conds.append("m.date > ?")
        params = tuple(params) + (cut,)
    sql = BASE + ("WHERE " + " AND ".join(conds) if conds else "") + \
        " ORDER BY m.date DESC LIMIT ?"
    rows = conn.execute(sql, tuple(params) + (limit,)).fetchall()
    book = load_contacts()
    out = []
    for date, me, svc, handle, text, blob, disp, att in rows:
        body = body_of(text, blob)
        if not body and att:
            body = "[첨부파일]"
        who = disp or book.get(norm(handle)) or handle or "알 수 없음"
        out.append({
            "time": datetime.fromtimestamp(date / 10**9 + APPLE_EPOCH).strftime("%Y-%m-%d %H:%M"),
            "dir": "보냄" if me else "받음",
            "service": svc,
            "who": who,
            "number": handle or "",
            "text": (body or "").strip(),
        })
    return out


def show(rows, as_json=False, width=None):
    if as_json:
        print(json.dumps(rows, ensure_ascii=False, indent=1)); return
    if not rows:
        print("결과 없음"); return
    for r in reversed(rows):
        head = f"[{r['time']}] {r['dir']} · {r['who']}"
        if r["service"] != "iMessage":
            head += f" ({r['service']})"
        print(head)
        body = r["text"] or "(내용 없음)"
        if width:
            body = body[:width] + ("…" if len(body) > width else "")
        for line in body.splitlines():
            print("   " + line)
        print()


# ---------- 인증번호 ----------
CODE_HINT = re.compile(r"인증번호|인증코드|확인번호|승인번호|보안코드|일회용|verification|verify code|OTP", re.I)
CODE_SKIP = re.compile(r"상품명|주문|배송|출고|택배|결제금액|승인금액|할인|쿠폰")
NOISE = re.compile(r"^\s*(\[Web발신\]|\[광고\]|\(광고\))\s*$")

STRONG = [
    re.compile(r"[\[\u3010(]\s*([0-9]{4,8})\s*[\]\u3011)]"),
    re.compile(r"(?:인증|승인|확인|보안)\s*(?:번호|코드)?\s*[:은는]?\s*([0-9]{4,8})"),
    re.compile(r"(?:code|OTP|PIN)\s*[:=]?\s*([0-9]{4,8})", re.I),
]
WEAK = re.compile(r"(?<![0-9-])([0-9]{4,8})(?![0-9-])")


def pick_code(t):
    for pat in STRONG:
        m = pat.search(t)
        if m:
            return m.group(1)
    bad = set(re.findall(r"20[0-9]{2}", t)) | set(re.findall(r"01[0-9]{8,9}", t))
    cands = [c for c in WEAK.findall(t) if c not in bad and not c.startswith("01")]
    if not cands:
        return None
    return sorted(cands, key=lambda c: (len(c) != 6, len(c) != 4, -len(c)))[0]


def preview(t, code):
    lines = [l.strip() for l in t.splitlines() if l.strip() and not NOISE.match(l)]
    for l in lines:
        if code and code in l:
            return l[:52]
    return lines[0][:52] if lines else ""


def cmd_code(conn, args):
    rows = fetch(conn, "m.is_from_me = 0", (), limit=400, days=args.days or 3)
    found = []
    for r in rows:
        t = r["text"]
        if not t or not CODE_HINT.search(t):
            continue
        if CODE_SKIP.search(t):
            continue
        code = pick_code(t)
        if not code:
            continue
        found.append({**r, "code": code, "preview": preview(t, code)})
        if len(found) >= args.n:
            break
    if args.json:
        print(json.dumps(found, ensure_ascii=False, indent=1)); return
    if not found:
        print(f"최근 {args.days or 3}일 안에 인증번호로 보이는 문자가 없습니다."); return
    for f in found:
        print(f"  {f['code']:<8} {f['time']}  {f['who']}")
        print(f"           {f['preview']}")



# ---------- 광고 분석 ----------
AD_PAT = re.compile(r"\(광고\)|\[광고\]|무료거부|무료수신거부|수신거부")
OPT_PAT = re.compile(r"(?:무료\s*)?(?:수신)?거부\s*[:\s]*(080[-\s]?\d{3,4}[-\s]?\d{3,4}|\d{4}[-\s]?\d{3,4}[-\s]?\d{0,4})")
BRAND_PAT = re.compile(r"[\[(]([^\]\)]{2,14})[\])]")
CARRIER = {"114", "100", "106", "101", "1004"}


def cmd_spam(conn, args):
    import collections
    days = args.days or 365
    cut = int((datetime.now() - timedelta(days=days)).timestamp() - APPLE_EPOCH) * 10**9
    rows = conn.execute(
        "SELECT h.id, m.text, m.attributedBody FROM message m "
        "LEFT JOIN handle h ON m.handle_id=h.ROWID "
        "WHERE m.is_from_me=0 AND m.date>?", (cut,)).fetchall()
    per = collections.defaultdict(
        lambda: {"n": 0, "br": collections.Counter(), "opt": collections.Counter()})
    total = 0
    for hid, t, blob in rows:
        body = body_of(t, blob)
        if not body:
            continue
        total += 1
        if not AD_PAT.search(body):
            continue
        num = (hid or "?").replace("+82", "0")
        d = per[num]; d["n"] += 1
        for m in BRAND_PAT.findall(body):
            if m not in ("광고", "Web발신", "웹발신") and not m.isdigit():
                d["br"][m] += 1
        for o in OPT_PAT.findall(body):
            d["opt"][re.sub(r"[-\s]", "", o)] += 1

    ads = sum(d["n"] for d in per.values())
    out = []
    for num, d in sorted(per.items(), key=lambda x: -x[1]["n"]):
        out.append({
            "number": num,
            "count": d["n"],
            "optout": d["opt"].most_common(1)[0][0] if d["opt"] else None,
            "brand": ", ".join(b for b, _ in d["br"].most_common(2)),
            "carrier": num in CARRIER,
        })
    if args.json:
        print(json.dumps({"days": days, "received": total, "ads": ads, "senders": out},
                         ensure_ascii=False, indent=1)); return

    pct = ads * 100 // max(total, 1)
    print(f"최근 {days}일: 받은 문자 {total}건 중 광고 {ads}건 ({pct}%), 발신처 {len(per)}곳\n")
    have = [o for o in out if o["optout"]][:args.n]
    print("── 수신거부 전화로 끊을 수 있는 곳 ──")
    for o in have:
        print(f"{o['count']:>3}건  {o['number']:<13} 거부 {o['optout']:<12} {o['brand'][:30]}")
    rest = [o for o in out if not o["optout"] and not o["carrier"]][:args.n]
    if rest:
        print("\n── 거부번호 없음 · 차단 대상 ──")
        for o in rest:
            print(f"{o['count']:>3}건  {o['number']:<13} {o['brand'][:30]}")
    carr = [o for o in out if o["carrier"]]
    if carr:
        print("\n── 통신사 발신 (차단하지 말 것) ──")
        for o in carr:
            print(f"{o['count']:>3}건  {o['number']:<13} {o['brand'][:30]}")


# ---------- 명령 ----------
def main():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true")
    common.add_argument("-n", type=int, default=20, help="개수")
    common.add_argument("--days", type=int, help="최근 N일만")
    common.add_argument("--me", action="store_true", help="내가 보낸 것만")
    common.add_argument("--them", action="store_true", help="받은 것만")

    p = argparse.ArgumentParser(prog="imsg.py", parents=[common],
                                description="아이폰 문자·아이메시지 읽기")
    sub = p.add_subparsers(dest="cmd")
    sub.add_parser("recent", parents=[common], help="최근 메시지")
    sub.add_parser("chats", parents=[common], help="최근 대화 상대")
    r = sub.add_parser("read", parents=[common], help="특정 상대와의 대화"); r.add_argument("who")
    s = sub.add_parser("search", parents=[common], help="본문 검색"); s.add_argument("kw")
    sub.add_parser("code", parents=[common], help="인증번호 추출")
    sub.add_parser("spam", parents=[common], help="광고 문자 분석·수신거부 번호")
    args = p.parse_args()
    if not args.cmd:
        p.print_help(); return

    conn = connect()
    where, params = "", ()
    if args.me:
        where = "m.is_from_me = 1"
    elif args.them:
        where = "m.is_from_me = 0"

    if args.cmd == "recent":
        show(fetch(conn, where, params, args.n, args.days), args.json)

    elif args.cmd == "chats":
        book = load_contacts()
        q = """SELECT h.id, MAX(m.date), COUNT(*)
               FROM message m JOIN handle h ON m.handle_id=h.ROWID
               GROUP BY h.id ORDER BY MAX(m.date) DESC LIMIT ?"""
        out = []
        for handle, last, cnt in conn.execute(q, (args.n,)):
            out.append({
                "who": book.get(norm(handle)) or handle,
                "number": handle,
                "last": datetime.fromtimestamp(last / 10**9 + APPLE_EPOCH).strftime("%Y-%m-%d %H:%M"),
                "count": cnt,
            })
        if args.json:
            print(json.dumps(out, ensure_ascii=False, indent=1))
        else:
            for o in out:
                print(f"  {o['last']}  {o['who']:<22} {o['count']:>5}건")

    elif args.cmd == "read":
        book = load_contacts()
        targets = [n for n, nm in book.items() if args.who in nm]
        cond = "(h.id LIKE ?" + "".join(" OR h.id LIKE ?" for _ in targets) + ")"
        prm = (f"%{args.who}%",) + tuple(f"%{t[-8:]}%" for t in targets)
        if where:
            cond += " AND " + where
        show(fetch(conn, cond, prm, args.n, args.days), args.json)

    elif args.cmd == "search":
        cond = "(m.text LIKE ? OR CAST(m.attributedBody AS TEXT) LIKE ?)"
        prm = (f"%{args.kw}%", f"%{args.kw}%")
        if where:
            cond += " AND " + where
        rows = [r for r in fetch(conn, cond, prm, args.n * 3, args.days)
                if args.kw.lower() in (r["text"] or "").lower()][:args.n]
        show(rows, args.json)

    elif args.cmd == "code":
        cmd_code(conn, args)

    elif args.cmd == "spam":
        cmd_spam(conn, args)


if __name__ == "__main__":
    main()
