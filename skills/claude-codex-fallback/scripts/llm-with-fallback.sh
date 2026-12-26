#!/bin/bash
# 프롬프트를 표준입력으로 받아 Claude로 돌리고, 사용량 한도에 걸렸을 때만 Codex로 한 번 더 돌린다.
#
#   echo "세 줄로 요약해줘: ..." | ./llm-with-fallback.sh
#   ./llm-with-fallback.sh --mode edit --model sonnet < prompt.txt
#
#   --mode text    (기본) 글만 만든다. 파일과 명령 도구를 모두 끈다.
#   --mode edit    지금 폴더 안의 파일을 고칠 수 있다.
#   --model 이름    Claude 모델. 안 주면 CLI 기본값을 쓴다.
#   --no-rerun     한도에 걸려도 다시 돌리지 않는다. 글을 올리거나 보내는 작업에 쓴다. (종료 코드 75)
#
# 환경변수
#   CLAUDE_BIN, CODEX_BIN          실행 파일 경로를 직접 지정할 때
#   CLAUDE_OAUTH_TOKEN_FILE        launchd·cron처럼 로그인 정보가 없는 곳에서 쓸 구독 토큰 파일
#                                  (만드는 법: claude setup-token)

set -u
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:${PATH:-/usr/bin:/bin}"

MODE=text; MODEL=""; RERUN=1
while [ $# -gt 0 ]; do
  case "$1" in
    --mode) MODE="${2:?--mode 뒤에 text 나 edit 를 적으세요}"; shift 2 ;;
    --model) MODEL="${2:?--model 뒤에 모델 이름을 적으세요}"; shift 2 ;;
    --no-rerun) RERUN=0; shift ;;
    -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "모르는 옵션입니다: $1" >&2; exit 2 ;;
  esac
done
case "$MODE" in text|edit) ;; *) echo "--mode 는 text 나 edit 만 됩니다" >&2; exit 2 ;; esac
[ ! -t 0 ] || { echo "프롬프트를 표준입력으로 넣으세요." >&2; exit 2; }

TMP=$(mktemp -d); chmod 700 "$TMP"; trap 'rm -rf "$TMP"' EXIT
cat > "$TMP/prompt"

find_bin() { # 자동 업데이트 중에는 실행 파일이 잠깐 사라진다. 조금 기다려 본다.
  local want="$1" name="$2" i
  for i in 1 2 3 4 5 6; do
    if [ -n "$want" ]; then [ -x "$want" ] && { echo "$want"; return 0; }
    else command -v "$name" && return 0; fi
    sleep "${FALLBACK_WAIT:-5}"
  done
  return 1
}

CLAUDE=$(find_bin "${CLAUDE_BIN:-}" claude) || { echo "claude 실행 파일을 찾을 수 없습니다." >&2; exit 127; }

TOKEN_FILE="${CLAUDE_OAUTH_TOKEN_FILE:-}"
if [ -n "$TOKEN_FILE" ] && [ -s "$TOKEN_FILE" ] && [ -z "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then
  CLAUDE_CODE_OAUTH_TOKEN="$(tr -d '\r\n' < "$TOKEN_FILE")"; export CLAUDE_CODE_OAUTH_TOKEN
fi

ARGS=(-p --no-session-persistence)
[ -n "$MODEL" ] && ARGS+=(--model "$MODEL")
if [ "$MODE" = text ]; then ARGS+=(--setting-sources "" --tools ""); else ARGS+=(--permission-mode acceptEdits); fi

# 프롬프트는 인자가 아니라 표준입력으로 넘긴다. 인자로 넘기면 길이 제한에 걸리고 ps 목록에 내용이 보인다.
"$CLAUDE" "${ARGS[@]}" < "$TMP/prompt" > "$TMP/out" 2> "$TMP/err"
RC=$?

# 네트워크나 로그인 오류로는 모델을 바꾸지 않는다. 사용량 한도 문구가 있을 때만 바꾼다.
LIMIT='weekly limit|usage limit|session limit|hit your [a-z0-9 -]{0,20}limit|limit.{0,40}resets'
if [ "$RC" -ne 0 ] && grep -qiE "$LIMIT" "$TMP/out" "$TMP/err"; then
  if [ "$RERUN" = 0 ]; then
    echo "[fallback] Claude 사용량 한도입니다. --no-rerun 이라 다시 돌리지 않았습니다." >&2
    exit 75
  fi
  echo "[fallback] Claude 사용량 한도라 Codex로 다시 돌립니다." >&2
  CODEX=$(find_bin "${CODEX_BIN:-}" codex) || { echo "codex 실행 파일을 찾을 수 없습니다." >&2; exit 127; }
  if [ "$MODE" = text ]; then BOX=read-only; else BOX=workspace-write; fi
  "$CODEX" exec --skip-git-repo-check --ephemeral --sandbox "$BOX" - < "$TMP/prompt"
  exit $?
fi

cat "$TMP/out"
cat "$TMP/err" >&2
exit "$RC"
