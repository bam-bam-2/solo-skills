---
name: lecture-recording-captions
description: "강의·라이브·웨비나 녹화본에, 말하는 어절을 따라 색이 바뀌는 한글 자막을 입혀 완성 영상으로 만든다. 줌 자막 파일이나 받아쓰기 결과를 고유명사까지 고치고, 필요하면 슬라이드 제목 카드, 확대, 정보 카드, 질의응답 화면, 끝 화면까지 한 번에 조립한다. '녹화본 자막 달아줘', '강의 영상 편집해 줘', '다시보기 영상 만들어 줘' 같은 요청에 쓴다. 후기 부분만 짧게 자를 때는 testimonial-clips를 쓴다."
license: MIT
compatibility: "ffmpeg(libass 포함)과 python3. 받아쓰기를 직접 돌리려면 애플 실리콘 맥과 mlx-whisper"
---

# 강의 녹화본 자막 입히기

1920x1080 영상 하나가 나온다. 자막과 끝 화면이 기본이고, 슬라이드가 화면에 고정된 녹화라면 제목 카드, 확대, 정보 카드, 질의응답 화면을 더할 수 있다.

> **설치하기 전에**
>
> - 내 컴퓨터에서 `ffmpeg`과 음성 인식 모델을 돌린다. CPU와 디스크를 많이 쓴다.
> - 원본 녹화는 고치지 않는다. 작업 폴더에 새 파일만 만든다.
> - 자막을 고치는 단계에서 받아쓴 글이 `claude`로 나간다. 밖으로 보내면 안 되는 녹화면 이 단계를 건너뛴다.
> - 영상을 어디에 올리지 않는다. 업로드는 사람이 한다.

## 먼저 정하기

녹화 화면이 **발표 내내 슬라이드로 고정돼 있는지**부터 본다. 10분 간격으로 화면을 뽑아 한 장에 붙여 보면 바로 보인다.

| | 전부 넣기 | 자막만 |
|---|---|---|
| 녹화 화면 | 슬라이드가 고정 | 슬라이드, 브라우저, 얼굴이 번갈아 나옴 |
| 넣는 것 | 자막, 제목 카드, 확대, 정보 카드, 얼굴 창, 질의응답, 끝 화면 | 자막, 끝 화면 |
| 예시 설정 | `references/example-config.json` | `references/example-config-lite.json` |

회의 창 전체를 녹화한 파일은 대개 '자막만'이 맞다. 억지로 슬라이드 구간을 나누면 제목 카드가 엉뚱한 화면에 뜬다.

## 순서

### 1. 소리와 화면 나누기

```bash
mkdir -p work && cd work
ffmpeg -i 원본.mp4 -vn -c:a copy audio.m4a
ffmpeg -i 원본.mp4 -an -vf "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:-1:-1,fps=30" -c:v h264_videotoolbox -b:v 3500k base.mp4
```

- `h264_videotoolbox`는 맥용이다. 다른 컴퓨터에서는 `libx264 -preset veryfast -crf 20`을 쓴다.
- 화면과 소리가 서로 다른 파일이면 시작 시각을 맞춘다. 슬라이드 제목을 읽는 순간과 그 슬라이드가 뜬 순간을 두 군데 이상 비교해 차이를 구한다. 그 뒤의 시각은 모두 소리 파일 기준이다.
- 줌 클라우드 녹화는 `scripts/zoom_fetch.py`로 받을 수 있다. (`references/zoom-cloud-source.md`)

### 2. 받아쓰기

회의 도구가 준 자막 파일(VTT)이 있으면 그것을 쓴다. 한국어도 꽤 정확해서 다시 받아쓸 필요가 없는 때가 많다.

```bash
python3 scripts/vtt_to_segs.py meeting.vtt work/
```

없으면 직접 받아쓴다. 10분씩 잘라서 한다. 두 시간짜리를 한 번에 넣으면 뒤쪽에서 없는 말을 지어낸다.

```bash
scripts/transcribe_chunks.sh audio.m4a work/ "강사 이름, 브랜드, 자주 나오는 용어"
python3 scripts/collect_tr.py work/
```

조각마다 글자 수가 찍힌다. 유난히 적은 조각은 `work/tr/`에서 그 파일을 지우고 다시 돌린다.

### 3. 오탈자와 고유명사 고치기

```bash
cp assets/fix_prompt.txt work/      # 맨 아래 고유명사 칸을 이번 강의에 맞게 채운다
scripts/fix_run.sh work/
python3 scripts/apply_fix.py work/
```

줄 수가 달라진 묶음은 세 번까지 다시 시킨다. 그래도 맞지 않으면 원문을 그대로 두고 알려 준다. 브랜드 이름은 회의 도구 자막에서도 자주 틀리니 고유명사 칸을 비워 두지 않는다. 다른 모델을 쓰려면 `FIX_LLM`에 명령을 적는다.

### 4. 슬라이드 구간과 정보 카드 ('전부 넣기'일 때만)

```bash
python3 scripts/slide_runs.py work/base.mp4 slides/ work/runs.json     # slides/s-01.png, s-02.png ...
python3 scripts/illust_card.py --out work/card.png --font 글꼴.ttf --title "제목" --line "1. ..." --line "2. ..."
```

구간표는 초안이다. 어두운 슬라이드끼리, 스크롤하는 순간은 자주 틀린다. **화면을 뽑아 눈으로 맞춰 보고 손으로 고친다.** 정보 카드는 핵심 개념 대여섯 개에만 쓴다.

### 5. 조립

예시 설정을 `work/config.json`으로 복사해 채운다. 항목 설명은 `references/config.md`에 있다.

```bash
python3 scripts/make_video.py work/config.json      # 자막 파일과 render.sh만 만든다
bash work/render.sh
```

전체를 뽑기 전에 `phase1.end`를 60으로 줄여 1분만 뽑아 본다.

### 6. 눈으로 확인하기

완성본에서 화면을 뽑아 한 장에 붙여 본다. 제목 카드가 뜬 직후, 확대 구간의 가운데, 정보 카드가 뜬 때, 화면이 바뀌는 앞뒤 3초, 끝 화면이다.

- 참가자의 이름, 얼굴, 채팅이 보이지 않는가
- 확대했을 때 글이 잘리지 않는가
- 자막이 슬라이드 아래쪽 글과 겹쳐도 읽히는가
- 얼굴 창이 검은 화면으로 나오는 구간이 없는가
- 전체 길이가 생각한 값과 같은가

### 7. 넘기기

구성, 길이, 확인한 화면을 함께 보여 준다. 자동으로 받아쓴 자막이라 틀린 글자가 남을 수 있다고 알리고, 시각을 알려 주면 그 줄만 고쳐 다시 뽑는다. `config.json`과 `segs_final.json`은 지우지 않는다. 참가자에게 공지할 글은 `references/post-template.md`를 쓴다.

## 사람이 나오는 녹화

질의응답과 자기소개에는 이름, 직업, 매출, 건강 이야기가 그대로 들어 있다. 받아쓴 글에서 그런 구간을 시각과 함께 뽑아 **공개 범위를 정하는 사람에게 먼저 보여 준다.** 자를지 남길지는 그 사람이 정한다. 회의 도구의 '발표자 화면' 녹화는 발표자가 아니라 **그때 말하는 사람**의 얼굴을 보여 준다.

막히면 `references/pitfalls.md`를 먼저 본다.
