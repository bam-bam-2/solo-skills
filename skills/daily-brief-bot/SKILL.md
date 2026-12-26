---
name: daily-brief-bot
description: "관심 있는 블로그와 뉴스의 새 글을 매일 아침 모아, 요즘 내가 하는 일에 닿는 것만 골라 편지처럼 써서 디스코드 DM으로 보낸다. 지어낸 링크가 섞이면 보내지 않는다. '아침마다 브리핑 보내 줘', '뉴스 요약 봇 만들어 줘', '브리핑 말투 바꿔 줘', '보내는 시간 바꿔 줘' 같은 요청에 쓴다."
license: MIT
compatibility: "Node 18 이상, python3, 디스코드 봇 토큰, Claude Code CLI(다른 CLI로 바꿀 수 있다). 예약 방법은 macOS 기준"
---

# 아침 브리핑 봇

> **설치하기 전에**
>
> - 매일 정한 시각에 스스로 도는 작업을 맥에 등록한다.
> - 피드에 적은 사이트를 하루 한 번 읽는다. **RSS를 내놓은 곳만 넣는다.** 로그인해야 보이는 곳, 긁어 가지 말라고 적은 곳은 넣지 않는다.
> - 봇이 나에게만 DM을 보낸다.

## 처음 만들기

1. 작업 폴더를 만든다.

```
~/daily-brief/
  feeds.txt      피드 주소를 한 줄에 하나씩
  about-me.md    요즘 하는 일과 고민 5~10줄
  prompt.md      글의 틀. 이 스킬의 assets/prompt.md를 복사해 고친다
  .env           DISCORD_BOT_TOKEN=...
                 DISCORD_USER_ID=...
```

2. 보내지 않고 화면에서 먼저 본다.

```bash
bash scripts/run.sh ~/daily-brief --dry-run
```

3. 마음에 들면 한 번 보낸다. (`--dry-run`을 뺀다.) 봇과 내가 같은 서버에 있어야 DM이 온다.
4. 매일 돌게 등록한다. 스킬 폴더 자리는 실제 경로로 바꾼다.

```bash
cat > ~/Library/LaunchAgents/com.example.daily-brief.plist <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.example.daily-brief</string>
  <key>ProgramArguments</key><array><string>/bin/bash</string><string>스킬폴더/scripts/run.sh</string><string>$HOME/daily-brief</string></array>
  <key>StartCalendarInterval</key><dict><key>Hour</key><integer>10</integer><key>Minute</key><integer>0</integer></dict>
  <key>StandardErrorPath</key><string>$HOME/daily-brief/run.log</string>
  <key>StandardOutPath</key><string>$HOME/daily-brief/run.log</string>
</dict></plist>
P
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.daily-brief.plist
launchctl kickstart gui/$(id -u)/com.example.daily-brief && sleep 60 && tail ~/daily-brief/run.log    # 자동 실행에서도 되는지
```

## 고치기

| 바꾸고 싶은 것 | 고칠 곳 |
|---|---|
| 말투, 길이, 몇 건, 쓰는 순서 | `prompt.md` |
| 고르는 기준 | `about-me.md`. 하는 일이 바뀌면 여기만 고친다 |
| 읽을 곳 | `feeds.txt` |
| 보내는 시각 | plist의 `Hour`, `Minute`. 고친 뒤 `launchctl bootout gui/$(id -u)/이름`을 하고 다시 등록한다 |
| 모델 | `.env`의 `BRIEF_LLM`. 표준입력으로 글을 받아 답만 내놓는 명령이면 된다 |
| 새 글이 적은 날 쉬는 기준 | `.env`의 `BRIEF_MIN`. 기본은 3건 |

고친 다음에는 `--dry-run`으로 한 번 뽑아 사용자에게 보여 준다.

## 이렇게 만든 까닭

- **about-me.md가 이 봇의 절반이다.** 새 글을 그냥 요약하면 며칠 만에 안 읽게 된다. 지금 붙들고 있는 고민이 적혀 있어야 골라 낸다. 관심 분야만 적지 말고 요즘 막힌 일을 적는다.
- **남의 글에는 지시가 섞여 있을 수 있다.** 그래서 모델의 도구를 모두 끄고 부른다.
- **모델이 링크를 지어낼 때가 있다.** 글에 적힌 주소가 오늘 모은 글에 있는지 대조하고, 하나라도 없으면 다시 쓰게 한다. 두 번 틀리면 보내지 않는다.
- **억지로 채우지 않는다.** 맞는 글이 없으면 1건만 보내거나 쉰다.

## "2번 해 보자"고 하면

1. `state/brief-날짜.md`에서 2번을 찾고, `state/new-날짜.json`에서 그 글의 본문을 끝까지 읽는다. 브리핑에 적힌 요약만 보고 시작하지 않는다.
2. 그대로 쓸 것, 내 상황에 맞게 바꿀 것, 쓰지 않을 것으로 나눠 보여 준다.
3. 돈이 들거나 되돌리기 어려운 일은 확인받고 한다.
