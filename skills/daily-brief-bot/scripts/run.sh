#!/bin/bash
# 아침 브리핑 한 번 돌리기: 모으기 -> 고르고 쓰기 -> 링크 대조 -> 보내기
#
#   ./run.sh <작업 폴더>              모으고 쓰고 보낸다
#   ./run.sh <작업 폴더> --dry-run    보내지 않고 화면에만 보여준다
#
# 작업 폴더에 둘 것: feeds.txt(피드 주소), about-me.md(요즘 하는 일), prompt.md(글의 틀), .env(봇 토큰)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WORK="$(cd "${1:?작업 폴더를 적으세요}" && pwd)"; DRY="${2:-}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
cd "$WORK"; mkdir -p state
# shellcheck disable=SC1091
if [ -f .env ]; then chmod 600 .env; set -a; . ./.env; set +a; fi
TODAY=$(TZ="${BRIEF_TZ:-Asia/Seoul}" date +%F)
NEW="state/new-$TODAY.json"; BRIEF="state/brief-$TODAY.md"
if [ -f "state/sent-$TODAY" ] && [ "$DRY" != --dry-run ]; then echo "오늘은 이미 보냈습니다."; exit 0; fi

# 같은 날 다시 돌리면 이미 모아 둔 글을 쓴다. 새로 모으면 전부 '본 글'이라 비어 버린다.
[ -s "$NEW" ] || node "$HERE/collect.mjs" "$WORK" >/dev/null
COUNT=$(node -e 'console.log(JSON.parse(require("fs").readFileSync(process.argv[1])).length)' "$NEW")
if [ "$COUNT" -lt "${BRIEF_MIN:-3}" ]; then echo "새 글이 ${COUNT}건이라 오늘은 쉽니다."; exit 0; fi

node -e '
const fs = require("fs"); const [p, me, n] = process.argv.slice(1);
const posts = JSON.parse(fs.readFileSync(n)).slice(0, 25).map((x, i) => `### ${i + 1}. ${x.title}\n출처: ${x.source}\n링크: ${x.url}\n${x.body.slice(0, 4000)}`).join("\n\n");
process.stdout.write(fs.readFileSync(p, "utf8").replace("{{ABOUT_ME}}", () => fs.readFileSync(me, "utf8")).replace("{{POSTS}}", () => posts));
' prompt.md about-me.md "$NEW" > state/prompt.txt

# 모으는 글은 남이 쓴 것이다. 글 안에 지시가 섞여 있어도 아무것도 못 하게 도구를 모두 끈다.
LLM="${BRIEF_LLM:-claude -p --setting-sources '' --tools ''}"
ok=0
for try in 1 2; do
  bash -c "$LLM" < state/prompt.txt > "$BRIEF" || true
  if [ -s "$BRIEF" ] && node "$HERE/verify_links.mjs" "$BRIEF" "$NEW" >&2; then ok=1; break; fi
  echo "링크가 맞지 않습니다 ($try번째)" >&2
done
[ "$ok" = 1 ] || { echo "보내지 않았습니다. 쓴 글은 여기 있습니다: $WORK/$BRIEF" >&2; exit 1; }
if [ "$DRY" = --dry-run ]; then cat "$BRIEF"; exit 0; fi
python3 "$HERE/send_dm.py" < "$BRIEF"
touch "state/sent-$TODAY"
find state -type f \( -name 'new-*' -o -name 'brief-*' -o -name 'sent-*' \) -mtime +30 -delete
