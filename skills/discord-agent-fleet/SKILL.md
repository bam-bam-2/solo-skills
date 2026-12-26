---
name: discord-agent-fleet
description: "늘 켜 둔 맥에서 디스코드 대화 봇을 돌리고, 멈췄을 때 까닭을 찾는다. 봇이 죽고 되살아나지 않을 때, 터미널에서는 되는데 자동 실행에서만 안 될 때, 사용량을 지나치게 많이 쓸 때 보는 순서와 새 봇의 뼈대가 들어 있다. '봇이 답을 안 해', '봇 하나 더 만들자', '봇 재시작해 줘', '사용량 한도 걸렸어' 같은 요청에 쓴다. 한 번 울리는 알림은 discord-reminder를 쓴다."
license: MIT
compatibility: "macOS(launchd). 봇은 python3와 discord.py 2, 모델은 Claude Code나 Codex CLI"
---

# 늘 켜 둔 맥에서 디스코드 봇 돌리기

> **설치하기 전에**
>
> - 맥에 상주 작업을 등록하고, 돌고 있는 봇을 껐다 켠다.
> - 전원 설정을 바꿔야 할 때가 있다. 그 명령은 사용자가 직접 친다.
> - 봇 토큰은 파일에서 읽기만 하고 화면에 찍지 않는다.

## 봇이 답을 안 할 때

```bash
L=com.example.mybot
launchctl print gui/$(id -u)/$L | grep -E '^\s+(state|pid|runs|last exit code|pended nondemand spawn) ='   # 1. 살아 있나
tail -30 ~/bots/mybot/bot.error.log                                                                     # 2. 왜 죽었나
pmset -g | grep lowpowermode                                                                            # 3. 저전력 모드인가
launchctl kickstart -k gui/$(id -u)/$L                                                                  # 4. 다시 띄우기
```

| 보이는 것 | 까닭 | 할 일 |
|---|---|---|
| `pended nondemand spawn = inefficient` | 저전력 모드에서 launchd가 죽은 봇을 되살리지 않고 미룬다. `KeepAlive`가 있어도 그랬다 | `sudo pmset -a lowpowermode 0`. 급하면 4번으로 직접 띄운다 |
| `env: node: No such file or directory`, 종료 코드 127 | launchd가 주는 PATH는 `/usr/bin:/bin:/usr/sbin:/sbin`뿐이다. Codex CLI는 node로 도는 스크립트라 뜨지 못한다 | 아래 plist처럼 PATH를 적는다 |
| DM에는 답하는데 채널에서는 조용하다 | 메시지 내용을 읽는 권한(Message Content Intent)이 꺼져 있다. DM과 멘션은 권한이 없어도 읽힌다 | 디스코드 개발자 포털의 Bot 화면에서 켠다 |
| 느리고 사용량이 빨리 준다 | `claude`는 실행한 폴더와 그 위 폴더들의 CLAUDE.md를 모두 읽어 붙인다. 위 폴더의 큰 파일이 딸려 와 한 번에 14만 토큰을 쓴 적이 있다 | `--setting-sources ''`를 붙인다 |
| 한도에 걸렸다는 글이 답으로 나온다 | 구독 사용량을 다 썼다 | claude-codex-fallback 스킬 |

## 봇 하나의 뼈대

| 파일 | 하는 일 |
|---|---|
| `bot.py` | 디스코드에 붙어 있다가 말을 받으면 `answer.py`를 부른다 |
| `answer.py` | 말투, 기억, 자료를 이어 붙여 모델을 부른다. 디스코드 없이 혼자 시험할 수 있게 따로 둔다 |
| `store.py` | 최근 대화를 SQLite에 남긴다. 다시 켜도 이어진다 |
| `persona.md` | 말투와 하지 않을 일. 답할 때마다 읽게 하면 고치고 나서 다시 켜지 않아도 된다 |
| `memory.md` | 오래 남길 사실. '초기화'라고 하면 최근 대화만 지우고 이것은 남긴다 |

`~/Library/LaunchAgents/com.example.mybot.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>com.example.mybot</string>
  <key>ProgramArguments</key><array><string>/Users/me/bots/mybot/.venv/bin/python</string><string>bot.py</string></array>
  <key>WorkingDirectory</key><string>/Users/me/bots/mybot</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>/Users/me/bots/mybot/bot.log</string>
  <key>StandardErrorPath</key><string>/Users/me/bots/mybot/bot.error.log</string>
</dict></plist>
```

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.example.mybot.plist
```

토큰은 plist에 적지 않는다. 봇 폴더의 `.env`에 두고 `chmod 600`으로 나만 읽게 한다.

## 모델 부르기

```python
r = subprocess.run(
    ["claude", "-p", "--model", "sonnet", "--setting-sources", "", "--tools", ""],
    input=prompt, capture_output=True, text=True, timeout=180, cwd=BOT_DIR)
if r.returncode != 0 or not r.stdout.strip():
    raise RuntimeError(r.stderr[-300:])
```

- **도구를 모두 끈다.** 남이 건 말이 그대로 프롬프트에 들어간다. 도구가 켜져 있으면 "파일 보여 줘"에 넘어갈 수 있다.
- **종료 코드를 본다.** 127은 파이썬 오류로 잡히지 않는다. 점검 코드가 이걸 빠뜨려서, 예비로 둔 CLI가 고장 난 것을 한참 모른 적이 있다.
- **구독으로 로그인한 Claude는 본인이 쓰는 용도다.** 여러 사람이 쓰는 봇이면 API 키로 연결한다. ([Anthropic 안내](https://code.claude.com/docs/en/legal-and-compliance))

## 새 봇을 만들기 전에 정할 것

1. **누구에게 답할지.** 허용할 사람과 채널의 번호를 적고 나머지는 무시한다. DM은 봇과 같은 서버에 있는 사람하고만 열린다.
2. **무엇을 알려 줄지.** 공개 채널에 둘 봇에는 공개해도 되는 자료만 준다. "이건 말하지 마"라고 적어 두는 것으로는 막을 수 없다.
3. **봇끼리 말하지 않게.** 다른 봇이 쓴 글은 무시한다. (`if message.author.bot: return`)
4. **사람을 잘못 부르지 않게.** `allowed_mentions=discord.AllowedMentions.none()`으로 보낸다.

## 켜기 전에 시험

```bash
# 자동 실행과 똑같은 환경에서 답변 부분만 돌려 본다. PATH는 plist에 적은 값과 같게 한다
cd ~/bots/mybot && env -i HOME="$HOME" PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin .venv/bin/python answer.py "지금 뭐 하고 있어?"
```

- 다른 맥으로 옮길 때는 파일로 써서 `scp`로 보낸다. ssh 명령 안에 파이썬을 통째로 적으면 따옴표와 한글이 깨진다.
- 고친 뒤에는 4번 명령으로 다시 띄우고, 봇에게 실제로 한마디 걸어 답을 본다.
