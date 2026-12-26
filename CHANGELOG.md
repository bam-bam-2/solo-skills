# 바뀐 점

## 2.0.0

스킬을 39개에서 32개로 줄이고, 남은 것은 모두 새로 썼습니다.

### 빠진 것

다른 분이 만든 스킬이 제 이름으로 섞여 있어 뺐습니다. 원래 저장소에서 받아 주세요.

| 뺀 스킬 | 만든 곳 |
|---|---|
| computer-use, orchestration | [stablyai/orca](https://github.com/stablyai/orca) |
| harness | [revfactory/harness](https://github.com/revfactory/harness) |
| humanize-korean | [epoko77-ai/im-not-ai](https://github.com/epoko77-ai/im-not-ai) |
| style-skill-creator | [haowjy/creative-writing-skills](https://github.com/haowjy/creative-writing-skills) |
| voice-dna-creator | [az9713/ai-co-writing-claude-skills](https://github.com/az9713/ai-co-writing-claude-skills) |

`daangn-search`도 뺐습니다. 사이트에서 많은 양을 자동으로 받는 방식이라 권하지 않습니다.

### 새로 생긴 것

- `korean-proofread`: 국립국어원 표기와 AI 말투 점검
- `voice-card`: 내 글로 만드는 말투 카드
- `phone-sms-send`: 내 번호로 문자를 한 사람씩 보내고 확인하기

### 이름이 바뀌거나 합쳐진 것

| 예전 | 지금 |
|---|---|
| naver-howto-post, naver-branding-post, naver-travel-post | naver-blog-post |
| getback-broadcast | community-broadcast |
| getback-recruit-mail | recruit-mail |

### 고친 것

- 보내거나 올리거나 지우는 스크립트는 미리보기가 기본입니다. `--go`를 붙여야 실행됩니다.
- 스킬 32개 모두 맨 앞에 '설치하기 전에'를 넣었습니다.
- 제 계정과 서버에만 맞던 경로와 이름을 걷어내고, 처음 받은 사람이 그대로 따라 할 수 있게 고쳤습니다.
- `book-pdf`는 Paged.js 대신 Vivliostyle로 조판하고, 다 만든 PDF를 점검합니다.
- `web-demo-video`는 설정 파일 하나로 영상을 만듭니다.
