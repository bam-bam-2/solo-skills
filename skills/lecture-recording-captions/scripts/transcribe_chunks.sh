#!/bin/bash
# 긴 녹음을 10분씩 잘라 받아쓴다. 한 번에 넣으면 뒤쪽에서 "하하하", "네" 같은 말을 끝없이 지어낸다.
#
#   ./transcribe_chunks.sh audio.m4a <작업 폴더> ["자주 나오는 고유명사, 쉼표로"]
#
# 애플 실리콘 맥과 mlx-whisper 가 필요하다. (uv tool install mlx-whisper)
# 중간에 끊겨도 다시 돌리면 남은 조각부터 한다.
set -euo pipefail
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"
AUDIO="${1:?녹음 파일}"; OUT="${2:?작업 폴더}"; NAMES="${3:-}"
STEP="${CHUNK_SEC:-600}"; MODEL="${WHISPER_MODEL:-mlx-community/whisper-large-v3-turbo}"; LANG_CODE="${WHISPER_LANG:-ko}"
mkdir -p "$OUT/audio" "$OUT/tr"
LEN=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$AUDIO" | cut -d. -f1)
i=0
for ((s = 0; s < LEN; s += STEP)); do
  n=$(printf '%03d' "$i"); wav="$OUT/audio/a$n.wav"
  [ -s "$wav" ] || ffmpeg -nostdin -y -v error -ss "$s" -t "$STEP" -i "$AUDIO" -ac 1 -ar 16000 "$wav"
  if [ ! -s "$OUT/tr/a$n.json" ]; then
    mlx_whisper "$wav" --model "$MODEL" --language "$LANG_CODE" --output-dir "$OUT/tr" --output-format json \
      --word-timestamps True --condition-on-previous-text False --temperature 0 --hallucination-silence-threshold 2 \
      ${NAMES:+--initial-prompt "$NAMES"} > "$OUT/tr/a$n.log" 2>&1 || { echo "조각 $i 실패: $OUT/tr/a$n.log" >&2; exit 1; }
  fi
  i=$((i + 1)); echo "조각 $i 끝"
done
