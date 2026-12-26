#!/bin/bash
# 한 번만 울리는 리마인더를 맥(launchd)에 걸고, 그 시각에 디스코드 DM으로 받는다.
#
#   ./make-reminder.sh <이름> "2027-01-05 10:00" "보낼 말"
#   ./make-reminder.sh --list
#   ./make-reminder.sh --cancel <이름>
#
# 준비: ~/.config/discord-reminder/env 파일에 두 줄을 적고 chmod 600 한다.
#   DISCORD_BOT_TOKEN=...
#   DISCORD_USER_ID=...
#
# 등록할 때 디스코드에 DM 방을 한 번 열어 보므로, 토큰이 틀렸으면 그 자리에서 알 수 있다.
# 발송되면 스스로 지워진다. 맥이 꺼져 있었으면 다음 로그인 때 늦게라도 보낸다.

set -euo pipefail

BASE="${DISCORD_REMINDER_HOME:-$HOME/.local/share/discord-reminder}"
CONF="${DISCORD_REMINDER_ENV:-$HOME/.config/discord-reminder/env}"
AGENTS="${DISCORD_REMINDER_AGENTS:-$HOME/Library/LaunchAgents}"
API="${DISCORD_API_BASE:-https://discord.com/api/v10}"
UA="DiscordBot (https://github.com/bam-bam-2/solo-skills, 2.0)"
PREFIX="solo.reminder"

usage() { sed -n '2,8p' "$0" | sed 's/^# \{0,1\}//'; }

case "${1:-}" in
  ""|-h|--help) usage; exit 0 ;;
  --list)
    found=0
    for d in "$BASE"/items/*/; do
      [ -f "$d/at" ] || continue
      found=1
      printf '%s | %s | %s\n' "$(basename "$d")" "$(date -r "$(cat "$d/at")" '+%Y-%m-%d %H:%M')" "$(head -1 "$d/message.txt" | cut -c1-60)"
    done
    [ "$found" = 1 ] || echo "걸려 있는 리마인더가 없습니다."
    exit 0 ;;
  --cancel)
    NAME="${2:?취소할 이름을 적으세요}"
    [ -d "$BASE/items/$NAME" ] || { echo "그런 이름이 없습니다: $NAME" >&2; exit 1; }
    rm -f "$AGENTS/$PREFIX.$NAME.plist"
    launchctl bootout "gui/$(id -u)/$PREFIX.$NAME" 2>/dev/null || true
    rm -rf "${BASE:?}/items/$NAME"
    echo "취소했습니다: $NAME"
    exit 0 ;;
esac

NAME="$1"
WHEN="${2:?시각을 적으세요 (예: \"2027-01-05 10:00\")}"
MSG="${3:?보낼 말을 적으세요}"

[[ "$NAME" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "이름은 영문·숫자·하이픈·밑줄만 됩니다: $NAME" >&2; exit 1; }
[ ! -e "$BASE/items/$NAME" ] || { echo "같은 이름이 이미 있습니다. --cancel $NAME 먼저 하세요." >&2; exit 1; }

# 2027-02-30 같은 없는 날짜는 date가 3월로 넘겨 버린다. 되돌려 비교해서 막는다.
AT=$(date -j -f "%Y-%m-%d %H:%M:%S" "$WHEN:00" "+%s" 2>/dev/null) || { echo "시각을 읽을 수 없습니다: $WHEN" >&2; exit 1; }
[ "$(date -r "$AT" '+%Y-%m-%d %H:%M')" = "$WHEN" ] || { echo "없는 날짜입니다: $WHEN" >&2; exit 1; }
[ "$AT" -gt "$(date +%s)" ] || { echo "이미 지난 시각입니다: $WHEN" >&2; exit 1; }

[ -f "$CONF" ] || { echo "설정 파일이 없습니다: $CONF" >&2; exit 1; }
chmod 600 "$CONF"
# shellcheck disable=SC1090
. "$CONF"
: "${DISCORD_BOT_TOKEN:?설정 파일에 DISCORD_BOT_TOKEN 이 없습니다}"
: "${DISCORD_USER_ID:?설정 파일에 DISCORD_USER_ID 가 없습니다}"

ITEM="$BASE/items/$NAME"
mkdir -p "$ITEM" "$AGENTS"
trap 'rm -rf "$ITEM"' ERR
printf '%s\n' "$MSG" > "$ITEM/message.txt"
echo "$AT" > "$ITEM/at"

python3 - "$ITEM" <<'PYEOF'
import json, sys
item = sys.argv[1]
text = open(item + "/message.txt", encoding="utf-8").read().strip()
if len(text) > 2000:
    sys.exit("디스코드 메시지는 2,000자까지입니다. 지금 %d자예요." % len(text))
json.dump({"content": text, "allowed_mentions": {"parse": []}}, open(item + "/payload.json", "w"))
PYEOF

# DM 방을 열어 보면서 토큰과 받는 사람을 확인한다. User-Agent가 없으면 Cloudflare가 막는다.
RES=$(curl -sS -m 20 -X POST "$API/users/@me/channels" \
  -H "Authorization: Bot $DISCORD_BOT_TOKEN" -H "Content-Type: application/json" -H "User-Agent: $UA" \
  -d "{\"recipient_id\":\"$DISCORD_USER_ID\"}")
CH=$(printf '%s' "$RES" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("id",""))' 2>/dev/null || true)
if [ -z "$CH" ]; then
  echo "디스코드가 DM 방을 열어 주지 않았습니다. 토큰, 사용자 ID, 봇과 같은 서버에 있는지 확인하세요." >&2
  echo "응답: $(printf '%s' "$RES" | cut -c1-200)" >&2
  rm -rf "$ITEM"; exit 1
fi
echo "$CH" > "$ITEM/channel"

cat > "$BASE/fire.sh" <<FIRE
#!/bin/bash
# launchd가 부르는 발송 스크립트. 직접 실행할 일은 없다.
set -u
NAME="\$1"; ITEM="$BASE/items/\$NAME"; LABEL="$PREFIX.\$NAME"
[ -f "\$ITEM/at" ] || exit 0
# launchd에는 연도 조건이 없다. 예정보다 이르면 아무것도 하지 않는다.
[ "\$(date +%s)" -ge "\$(( \$(cat "\$ITEM/at") - 60 ))" ] || exit 0
if [ ! -f "\$ITEM/sent" ]; then
  . "$CONF"
  ok=0
  for wait in 0 20 60; do
    sleep "\$wait"
    code=\$(curl -sS -m 20 -o "\$ITEM/response.json" -w '%{http_code}' -X POST "$API/channels/\$(cat "\$ITEM/channel")/messages" \\
      -H "Authorization: Bot \$DISCORD_BOT_TOKEN" -H "Content-Type: application/json" -H "User-Agent: $UA" \\
      -d @"\$ITEM/payload.json")
    if [ "\$code" = 200 ]; then ok=1; break; fi
    echo "\$(date '+%F %T') \$NAME 실패 \$code"
  done
  # 실패하면 등록을 남겨 둔다. 다음 로그인 때 다시 시도한다.
  [ "\$ok" = 1 ] || exit 1
  touch "\$ITEM/sent"
  echo "\$(date '+%F %T') \$NAME 발송"
fi
# bootout은 이 스크립트까지 끝낸다. 파일 정리를 먼저 하고 맨 마지막에 부른다.
rm -f "$AGENTS/\$LABEL.plist"
rm -rf "\$ITEM"
launchctl bootout "gui/\$(id -u)/\$LABEL" 2>/dev/null
FIRE
chmod 700 "$BASE/fire.sh"

LABEL="$PREFIX.$NAME"
PLIST="$AGENTS/$LABEL.plist"
cat > "$PLIST" <<PLI
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>$BASE/fire.sh</string><string>$NAME</string></array>
  <key>RunAtLoad</key><true/>
  <key>StartCalendarInterval</key><dict>
    <key>Month</key><integer>$(date -r "$AT" '+%-m')</integer>
    <key>Day</key><integer>$(date -r "$AT" '+%-d')</integer>
    <key>Hour</key><integer>$(date -r "$AT" '+%-H')</integer>
    <key>Minute</key><integer>$(date -r "$AT" '+%-M')</integer>
  </dict>
  <key>StandardOutPath</key><string>$BASE/reminder.log</string>
  <key>StandardErrorPath</key><string>$BASE/reminder.log</string>
</dict></plist>
PLI
plutil -lint "$PLIST" >/dev/null

if [ "${DISCORD_REMINDER_NO_LAUNCHD:-0}" != 1 ]; then
  launchctl bootstrap "gui/$(id -u)" "$PLIST"
  launchctl print "gui/$(id -u)/$LABEL" >/dev/null
fi
trap - ERR

echo "걸었습니다: $NAME"
echo "  보낼 때: $WHEN ($(date +%Z))"
echo "  목록: $0 --list   취소: $0 --cancel $NAME"
