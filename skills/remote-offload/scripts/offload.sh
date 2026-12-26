#!/bin/bash
# 무거운 명령을 SSH로 다른 기기에 넘겨서 돌린다.
#
#   ./offload.sh "python3 scrape.py"                         끝날 때까지 기다린다
#   ./offload.sh --dir ~/Projects/app "npm run build"        폴더를 정한다
#   ./offload.sh --bg --name encode "ffmpeg -i in.mov out.mp4"   던져 놓고 돌아온다
#   ./offload.sh --jobs                                      던져 둔 작업 목록
#   ./offload.sh --log <작업 ID>                              그 작업의 로그 끝부분
#
# 대상은 --host 나 REMOTE_HOST 환경변수로 정한다. ~/.ssh/config 에 적어 둔 이름을 쓴다.
# 접속이 안 되면 멈춘다. 노트북에서 대신 돌리지 않는다.

set -euo pipefail

HOST="${REMOTE_HOST:-}"; DIR=""; BG=0; NAME=job; ACTION=run; JOB=""
while [ $# -gt 0 ]; do
  case "$1" in
    --host) HOST="${2:?}"; shift 2 ;;
    --dir) DIR="${2:?}"; shift 2 ;;
    --bg) BG=1; shift ;;
    --name) NAME="${2:?}"; shift 2 ;;
    --jobs) ACTION=jobs; shift ;;
    --log) ACTION=log; JOB="${2:?작업 ID를 적으세요}"; shift 2 ;;
    -h|--help) sed -n '2,12p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    --) shift; break ;;
    -*) echo "모르는 옵션입니다: $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
[ -n "$HOST" ] || { echo "대상 기기를 정하세요: --host 이름 또는 REMOTE_HOST=이름" >&2; exit 2; }
[[ "$NAME" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "작업 이름은 영문·숫자·하이픈·밑줄만 됩니다" >&2; exit 2; }
SSH=("${OFFLOAD_SSH:-ssh}" -o BatchMode=yes -o ConnectTimeout=10)

if ! "${SSH[@]}" -n "$HOST" true >/dev/null 2>&1; then
  echo "$HOST 에 접속할 수 없습니다. 이 기기에서 대신 돌리지 않고 멈춥니다." >&2
  exit 1
fi

case "$ACTION" in
  jobs)
    "${SSH[@]}" "$HOST" 'bash -s' <<'R'
for d in $(ls -t ~/.offload 2>/dev/null | head -20); do
  p="$HOME/.offload/$d"
  if [ -f "$p/exit" ]; then s="끝남(코드 $(cat "$p/exit"))"; elif kill -0 "$(cat "$p/pid" 2>/dev/null)" 2>/dev/null; then s="도는 중"; else s="끊김"; fi
  echo "$d | $s | $(tail -1 "$p/cmd.sh" | cut -c1-80)"
done
R
    exit ;;
  log)
    [[ "$JOB" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "작업 ID가 이상합니다: $JOB" >&2; exit 2; }
    "${SSH[@]}" -n "$HOST" "tail -40 ~/.offload/$JOB/log; [ -f ~/.offload/$JOB/exit ] && echo \"--- 끝남, 종료 코드 \$(cat ~/.offload/$JOB/exit)\" || echo '--- 아직 도는 중이거나 끊김'"
    exit ;;
esac

CMD="${1:?실행할 명령을 적으세요}"
# ~ 는 이 기기의 홈으로 먼저 펼쳐진다. 상대 기기의 홈으로 되돌린다.
case "$DIR" in "$HOME"|"$HOME"/*) DIR="~${DIR#"$HOME"}" ;; esac
CD=""
if [ -n "$DIR" ]; then
  case "$DIR" in "~"*) CD="cd ~$(printf '%q' "${DIR#\~}")" ;; *) CD="cd $(printf '%q' "$DIR")" ;; esac
  CD="$CD || exit 1"
fi

# 명령은 표준입력으로 넘긴다. ssh 인자로 끼워 넣으면 따옴표가 든 명령이 깨진다.
if [ "$BG" = 1 ]; then
  ID="$NAME-$(date +%m%d-%H%M%S)"
  printf '%s\n%s\n' "$CD" "$CMD" | "${SSH[@]}" "$HOST" "mkdir -p ~/.offload/$ID && cat > ~/.offload/$ID/cmd.sh && cd ~ && \
    (nohup bash -lc 'bash -l ~/.offload/$ID/cmd.sh; echo \$? > ~/.offload/$ID/exit' > ~/.offload/$ID/log 2>&1 < /dev/null & echo \$! > ~/.offload/$ID/pid)"
  echo "넘겼습니다: $ID ($HOST)"
  echo "로그 보기: $0 --host $HOST --log $ID"
else
  printf '%s\n%s\n' "$CD" "$CMD" | "${SSH[@]}" "$HOST" 'bash -l -s'
fi
