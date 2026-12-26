# solo-skills

혼자 일하는 사람이 AI 에이전트에게 맡길 수 있는 일 32가지입니다.

[![stars](https://img.shields.io/github/stars/bam-bam-2/solo-skills?style=social)](https://github.com/bam-bam-2/solo-skills/stargazers)
[![license](https://img.shields.io/badge/license-MIT-black)](LICENSE)

[English](README.en.md) · [바뀐 점](CHANGELOG.md) · [맡겨 둔 자동 작업](fleet.md)

"이 원고 책으로 만들어 줘", "밀린 댓글 정리하자"처럼 평소 말로 부르면 에이전트가 여기 적힌 순서대로 일합니다. 네이버 블로그, 카카오톡, 스레드, 디스코드, 노션처럼 한국에서 혼자 일할 때 쓰는 도구에 맞췄습니다. Claude Code와 Codex처럼 `SKILL.md`를 읽는 에이전트에서 씁니다.

![book-pdf로 만든 책. 표지, 차례, 본문을 펼친 모습](assets/book-pdf.jpg)

`book-pdf`로 만든 책입니다. 마크다운 원고를 넣으면 표지, 쪽번호가 맞는 차례, 장 제목 머리글, 판권까지 붙여 PDF와 EPUB으로 만듭니다. 예시 원고는 저작권이 끝난 김유정 단편 4편이고 49쪽입니다.

## 설치

```bash
# 목록을 보고 고르기
npx skills add bam-bam-2/solo-skills

# 하나만 넣기
npx skills add bam-bam-2/solo-skills --skill korean-proofread
```

Claude Code에서는 플러그인으로 한꺼번에 넣을 수 있습니다.

```
/plugin marketplace add bam-bam-2/solo-skills
/plugin install solo-skills@bam-bam-2
```

직접 복사해도 됩니다. `skills/` 아래에서 필요한 폴더를 에이전트의 스킬 폴더(Claude Code는 `~/.claude/skills/`)에 넣으세요. 스킬끼리 서로 의존하지 않습니다.

## 밖으로 나가는 일은 먼저 보여 줍니다

메일, 문자, 디스코드 공지, 스레드 글과 답글은 미리보기가 기본입니다. 누구에게 어떤 글이 가는지 보여 주고, 명령에 `--go`를 붙여야 나갑니다. 노션 페이지를 지울 때도 같습니다.

스킬 32개 모두 맨 앞에 **설치하기 전에** 칸이 있습니다. 무슨 권한이 필요한지, 무엇이 밖으로 나가는지, 되돌릴 수 있는지를 읽고 고르세요.

## 글 쓰고 다듬기

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [korean-proofread](skills/korean-proofread/) | 국립국어원 표기에 어긋난 곳과 AI가 쓴 티가 나는 곳을 짚고, 고친 곳을 모두 보여 준다 | 내보내기 전에 점검해 줘 |
| [voice-card](skills/voice-card/) | 내가 쓴 글 30편쯤을 재서 말투 카드를 만들고, 초안이 평소 글과 얼마나 다른지 알려 준다 | 내 말투로 써 줘 |
| [naver-blog-post](skills/naver-blog-post/) | 후기, '~하는 법', 활동 기록의 초안을 쓰고 협찬 표시와 개인정보를 확인한다 | 블로그 글 써 줘 |
| [threads-long-thread](skills/threads-long-thread/) | 스레드에 이어지는 긴 글을 쓰고, 확인받은 뒤 순서대로 올린다 | 타래로 써 줘 |
| [threads-reply](skills/threads-reply/) | 답하지 않은 댓글을 모아, 예전에 내가 단 답글을 본보기로 초안을 쓴다 | 밀린 댓글 정리하자 |
| [threads-analytics](skills/threads-analytics/) | 내 글과 성과를 공식 API로 받아 무엇이 통했고 언제부터 덜 보였는지 찾는다 | 요즘 왜 조회수가 안 나오지 |

`korean-proofread`의 점검 결과는 이렇게 나옵니다.

```
[표기]
  1줄 15칸  것 뿐 → 것뿐  (한글 맞춤법 제41항)
  1줄 25칸  컨텐츠 → 콘텐츠  (외래어 용례)
  1줄 119칸  까지에요 → 까지예요  (표준어 규정 제26항)
[말투]
  AI가 자주 쓰는 말이 몰려 있다: 결국 1번, 작은/작게 1번, 꾸준히 1번
```

## 책, 영상, 그림 만들기

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [book-pdf](skills/book-pdf/) | 원고를 책 모양 PDF와 EPUB으로 만들고, 깨진 글자와 틀린 차례를 찾는다 | 원고 책으로 만들어 줘 |
| [lecture-recording-captions](skills/lecture-recording-captions/) | 강의 녹화본에 말하는 어절을 따라 색이 바뀌는 자막과 제목 카드를 입힌다 | 녹화본 자막 달아 줘 |
| [web-demo-video](skills/web-demo-video/) | 웹사이트를 실제로 조작하는 모습을 찍어 소개 영상을 만든다 | 서비스 소개 영상 만들어 줘 |
| [testimonial-clips](skills/testimonial-clips/) | 고객과 한 화상 회의에서 후기가 될 부분을 찾아 짧은 영상으로 만든다. 공개 허락을 받는 절차도 있다 | 이 미팅에서 후기 될 만한 거 잘라 줘 |
| [threads-to-reels](skills/threads-to-reels/) | 반응이 좋았던 글을 내 사진과 내 목소리로 릴스를 만든다 | 이 글 릴스로 만들어 줘 |
| [measured-ui-callouts](skills/measured-ui-callouts/) | 화면 캡처에 강조 상자를 정확한 위치에 그리고 개인정보를 가린다 | 캡처에 빨간 박스 쳐 줘 |
| [multi-method-image-generation](skills/multi-method-image-generation/) | 같은 그림을 여러 방법으로 만들어 나란히 놓고 고른다 | 이미지 후보 여러 개 뽑아 줘 |

![web-demo-video로 만든 할 일 앱 소개 영상](assets/web-demo-video.gif)

`web-demo-video`는 화면 녹화를 쓰지 않습니다. 사이트를 열어 글자를 치고 누르는 장면을 한 장씩 찍어 붙입니다. 위 영상은 [TodoMVC](https://todomvc.com) 예제를 찍은 것입니다.

## 회의와 고객

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [meeting-minutes](skills/meeting-minutes/) | 받아쓴 글이나 녹음으로 팀이 볼 회의록을 쓰고, 지난번에 못 끝낸 일과 맞춰 본다 | 오늘 회의 정리해서 올려 줘 |
| [meeting-summary](skills/meeting-summary/) | 긴 회의록에서 정한 것, 할 일, 못 정한 것만 뽑는다 | 결정된 것만 뽑아 줘 |
| [advisory-minutes](skills/advisory-minutes/) | 1:1 자문이 끝난 뒤 고객에게 그대로 보여 줄 기록을 만든다 | 자문 기록 정리해 줘 |
| [value-based-proposal](skills/value-based-proposal/) | 일하는 시간 대신 고객에게 달라지는 것으로 값을 정해 제안서를 쓴다 | 견적서 뽑아 줘 |

## 메시지와 메일

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [kakaotalk-cli](skills/kakaotalk-cli/) | 맥에서 카톡을 읽고, 엉뚱한 방으로 가지 않게 확인한 뒤 보낸다 | 카톡 보내 줘 |
| [phone-sms-send](skills/phone-sms-send/) | 맥에서 내 번호로 문자를 1명씩 보내고 실제로 갔는지 확인한다 | 참가자들한테 문자 돌려 줘 |
| [iphone-sms-read](skills/iphone-sms-read/) | 맥에 들어온 아이폰 문자를 읽고 인증번호를 찾는다. 읽기만 한다 | 인증번호 뭐야 |
| [naver-mail](skills/naver-mail/) | 네이버 메일을 브라우저 없이 읽고, 첨부를 받고, 답장한다 | 답장 왔어? |
| [recruit-mail](skills/recruit-mail/) | 이미 신청한 사람과 수신을 거부한 사람을 걸러 내고 모집 메일을 보낸다 | 모집 메일 보내자 |

## 모임과 행사

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [community-launch](skills/community-launch/) | 유료 모임을 처음 열거나 새 기수를 열 때 필요한 글과 순서를 만든다 | 다음 기수 모집 준비해 줘 |
| [community-broadcast](skills/community-broadcast/) | 공지 1건을 채널에 맞게 나눠 쓰고, 올린 뒤 다시 읽어 확인한다 | 멤버들한테 알려 줘 |
| [event-sales-script](skills/event-sales-script/) | 첫 공개부터 마감, 전날 안내까지 행사 글을 한 벌로 쓴다 | 행사 판매 글 써 줘 |
| [workshop-prep](skills/workshop-prep/) | 참가자를 인터뷰해 당일 만들 것을 정하고 진행표와 준비물을 짠다 | 워크숍 준비하자 |

## 봇과 자동 실행

| 스킬 | 하는 일 | 이렇게 부릅니다 |
|---|---|---|
| [daily-brief-bot](skills/daily-brief-bot/) | 관심 있는 블로그와 뉴스의 새 글을 매일 아침 골라 디스코드로 보낸다 | 아침마다 브리핑 보내 줘 |
| [discord-agent-fleet](skills/discord-agent-fleet/) | 늘 켜 둔 맥에서 디스코드 봇을 돌리고, 멈춘 까닭을 찾는다 | 봇이 답을 안 해 |
| [discord-reminder](skills/discord-reminder/) | 정한 시각에 디스코드로 1번 알려 주고 스스로 지워진다 | 내일 10시에 디코로 알려 줘 |
| [remote-offload](skills/remote-offload/) | 노트북에서 돌리기 무거운 일을 다른 컴퓨터로 넘긴다 | 맥미니에서 돌려 줘 |
| [claude-codex-fallback](skills/claude-codex-fallback/) | Claude 사용량 한도에 걸렸을 때만 Codex로 이어서 돌린다 | 한도 걸려도 안 멈추게 해 줘 |
| [notion-delete](skills/notion-delete/) | 노션 페이지를 휴지통으로 보내거나 되살린다 | 노션에서 지워 줘 |

## 만든 사람

밤밤(안태현)입니다. 커뮤니티 리더들의 커뮤니티 [겟백(GET100)](https://get100.co.kr)을 운영합니다.

직원 없이 일하면서 같은 일을 3번쯤 하고 "이거 왜 내가 하지" 싶을 때마다 하나씩 자동화했습니다. 2026년 12월 26일에 세어 보니 맥미니 1대에 걸린 [자동 작업](fleet.md)이 90개가 넘었습니다. 그 일을 하면서 남도 쓸 수 있는 절차만 골라 스킬로 옮겼습니다. 하다가 막힌 곳은 스킬마다 **여기서 걸렸다**에 적었습니다.

## 함께 쓰는 도구와 자료

| 이름 | 어디에 |
|---|---|
| [kmsg](https://github.com/channprj/kmsg) (MIT) | `kakaotalk-cli`가 카카오톡을 읽고 보낼 때 |
| [Vivliostyle](https://github.com/vivliostyle/vivliostyle-cli) (AGPL-3.0), [Pandoc](https://pandoc.org) | `book-pdf`의 조판과 변환. 이 저장소에는 들어 있지 않고 설치해서 쓴다 |
| [bookforge](https://github.com/gongnyang/bookforge) (MIT) | `book-pdf`의 점검 기준 |
| [Playwright](https://playwright.dev), [FFmpeg](https://ffmpeg.org), [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) | 영상과 자막 스킬 |
| [KatFishNet](https://github.com/Shinwoo-Park/katfishnet) (ACL 2025) | `korean-proofread`의 말투 기준을 시험할 때 |
| 국립국어원 외래어 표기 용례, 표준국어대사전 | `korean-proofread`의 낱말표 |

## 고칠 곳을 찾으셨다면

[Issue](https://github.com/bam-bam-2/solo-skills/issues)나 Pull Request로 알려 주세요. 쓰는 방법은 [CONTRIBUTING.md](CONTRIBUTING.md)에 있습니다.

하나라도 쓸모 있었다면 스타를 눌러 주세요.

[MIT](LICENSE)
