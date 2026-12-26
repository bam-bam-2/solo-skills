#!/bin/bash
# 받아쓴 글의 오탈자와 고유명사를 모델로 고친다. 줄 수가 달라지면 그 묶음만 다시 돌린다.
#
#   ./fix_run.sh <작업 폴더>      fix_prompt.txt, chunks/*.tsv -> fixed/*.tsv
#
# 모델은 FIX_LLM 환경변수로 바꿀 수 있다. 표준입력으로 글을 받아 표준출력으로 돌려주는 명령이면 된다.
set -euo pipefail
cd "${1:?작업 폴더를 적으세요}"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
LLM="${FIX_LLM:-claude -p --model sonnet --setting-sources '' --tools ''}"
[ -f fix_prompt.txt ] || { echo "fix_prompt.txt 가 없습니다. assets/fix_prompt.txt 를 복사해 고유명사를 채우세요." >&2; exit 1; }
mkdir -p fixed; bad=0
for f in chunks/c*.tsv; do
  b=$(basename "$f" .tsv); [ -s "fixed/$b.tsv" ] && continue
  want=$(wc -l < "$f" | tr -d ' '); ok=0
  for try in 1 2 3; do
    cat fix_prompt.txt "$f" | bash -c "$LLM" > "fixed/$b.raw" 2> "fixed/$b.err" || true
    grep -E $'^[0-9]+\t' "fixed/$b.raw" > "fixed/$b.tmp" || true
    if [ "$(cut -f1 "$f" | tr '\n' ' ')" = "$(cut -f1 "fixed/$b.tmp" | tr '\n' ' ')" ]; then
      mv "fixed/$b.tmp" "fixed/$b.tsv"; rm -f "fixed/$b.raw" "fixed/$b.err"; ok=1; echo "$b 고침 ($want줄)"; break
    fi
    echo "$b 줄이 맞지 않아 다시 ($try번째)"; sleep "${FIX_WAIT:-5}"
  done
  [ "$ok" = 1 ] || { bad=$((bad + 1)); echo "$b 는 고치지 못해 원문 그대로 둡니다" >&2; }
done
[ "$bad" = 0 ] || { echo "못 고친 묶음 $bad개. 다시 돌리면 그것만 합니다." >&2; exit 1; }
