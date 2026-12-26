---
name: discord-reminder
description: "정한 시각에 디스코드 DM으로 한 번 알려 주는 알림을 맥에 건다. 보내고 나면 스스로 지워지고, 걸어 둔 목록을 보거나 취소할 수 있다. '내일 10시에 디코로 알려 줘', '금요일에 전화하라고 리마인드해 줘', '걸어 둔 알림 뭐 있어' 같은 요청에 쓴다. 매일 되풀이되는 브리핑은 daily-brief-bot을 쓴다."
license: MIT
compatibility: "macOS(launchd), bash, curl. 디스코드 봇 토큰이 필요하고, 봇과 받는 사람이 같은 서버에 있어야 한다"
---

# 디스코드로 알림 받기

> **설치하기 전에**
>
> - 알림 하나마다 `~/Library/LaunchAgents/`에 예약 항목이 하나 생기고, 보낸 뒤 스스로 지운다. 보안 검사 도구가 '상주 설치'로 표시하는 것이 이 부분이다.
> - 보낼 말은 `~/.local/share/discord-reminder/`에 저장된다.
> - 봇 토큰은 `~/.config/discord-reminder/env`에서 읽기만 한다.

## 쓰기

```bash
scripts/make-reminder.sh call-kim "2027-01-05 10:00" "김 대표님께 견적 답 드리기. 자료는 노션 '견적' 페이지"
scripts/make-reminder.sh --list
scripts/make-reminder.sh --cancel call-kim
```

1. '내일', '금요일'은 오늘 날짜를 확인해 날짜로 바꾼다. 시각을 말하지 않았으면 오전 10시로 잡고 그렇게 했다고 말한다.
2. 보낼 말에는 **무엇을, 왜, 어디서** 하는지 적는다. 며칠 뒤의 나는 앞뒤 사정을 잊었다.
3. 건 다음에는 날짜, 요일, 시각을 다시 읽어 준다.
4. 시험한다고 진짜 알림을 먼저 보내지 않는다. 등록할 때 토큰이 맞는지는 스크립트가 확인한다.

## 처음 한 번 준비

[디스코드 개발자 화면](https://discord.com/developers/applications)에서 봇을 만들어 내 서버에 초대하고, 파일에 두 줄을 적는다.

```bash
mkdir -p ~/.config/discord-reminder && touch ~/.config/discord-reminder/env && chmod 600 ~/.config/discord-reminder/env
# DISCORD_BOT_TOKEN=...
# DISCORD_USER_ID=...      디스코드 설정 > 고급 > 개발자 모드를 켜고, 내 이름을 오른쪽 클릭하면 복사할 수 있다
```

노트북은 덮으면 울리지 않는다. 늘 켜 두는 맥이 있으면 그쪽에 건다.

## 여기서 걸렸다

- **`launchctl`에 올라가 있다고 울리는 것은 아니다.** 일정 간격으로 도는 방식(`StartInterval`)이 등록만 되고 한 번도 돌지 않은 맥이 있었다. 이 스크립트는 날짜와 시각을 적는 방식(`StartCalendarInterval`)만 쓴다.
- **맥이 잠들어 있던 시각의 알림은 깨어날 때 온다.** 꺼져 있었으면 다시 로그인할 때 늦게라도 보낸다.
- **보낼 때 403이 뜨면** 토큰보다 `User-Agent`를 먼저 본다. 없으면 디스코드 앞단에서 막힌다.
- **DM이 안 열리면** 봇과 내가 같은 서버에 있는지, 그 서버의 'DM 허용'이 켜져 있는지 본다.
