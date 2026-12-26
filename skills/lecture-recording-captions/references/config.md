# 설정 파일 항목

시각은 모두 소리 파일 기준 초 단위다. 경로는 작업 폴더 기준이다.

## 공통

| 항목 | 뜻 |
|---|---|
| `work_dir` | 작업 폴더. 설정 파일이 있는 곳 기준. 기본값 `.` |
| `ffmpeg` | libass가 든 ffmpeg 경로. 맥에서 `brew install ffmpeg-full`이면 `/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg` |
| `audio`, `segments`, `output` | 소리 파일, `segs_final.json`, 완성본 이름 |
| `colors` | `highlight`(지나간 어절), `text`, `bar`(제목 띠), `on_bar`(띠 위 글자), `background`. `#RRGGBB`로 적는다 |
| `subtitle` | `font`, `size`, `max_chars`(한 줄 글자 수), `max_span`(한 줄 최대 초), `gap`(이만큼 쉬면 줄을 바꾼다) |
| `card_font` | 제목 카드와 끝 화면 글꼴 |

## phase1: 발표

| 항목 | 뜻 |
|---|---|
| `start`, `end`, `base` | 구간과 화면 파일 |
| `runs` | `[[시작, 끝, 슬라이드 번호], ...]`. 화면이 계속 바뀌면 `[[0, 끝, 1]]` 하나만 둔다 |
| `titles` | `{"번호": ["위에 작은 글", "제목"]}` |
| `zoom` | `{"번호": [몇 초 뒤, 몇 초 동안, 배율, 가로, 세로]}`. 가로와 세로는 0이면 왼쪽·위 끝, 1이면 오른쪽·아래 끝, 0.5면 가운데 |
| `illustrations` | `{"번호": [몇 초 뒤, 몇 초 동안, "그림 파일"]}` |
| `face` | 얼굴 창. `path`, `valid_from`(얼굴이 나오기 시작하는 시각) |
| `freeze` | `from`부터 `image`로 덮는다. 화면 공유가 끝나 다른 창이 보이는 구간에 쓴다 |

## phase2: 질의응답 (없으면 뺀다)

| 항목 | 뜻 |
|---|---|
| `start`, `end`, `cam` | 구간과 웹캠 화면(1440x810) |
| `cam_until`, `tail` | 웹캠 파일이 먼저 끝나면 그 뒤를 이을 파일 (`path`, `trim_from`) |
| `cover` | `until`까지 `image`로 덮는다. 참가자 정보가 보이는 구간에 쓴다 |
| `card_at`, `title`, `tag` | 제목 카드가 뜨는 때, 제목, 왼쪽 위에 계속 떠 있는 글 |

## endcard: 끝 화면

`duration`과 `lines`. 첫 줄이 크게, 나머지가 작게 나온다. 출처를 밝혀야 하는 글꼴은 여기에 적는다.

확대는 슬라이드마다 한 번, 12초 안팎이 보기 편했다. 확대와 정보 카드는 시간이 겹치지 않게 둔다.
