# solo-skills

32 jobs a one-person business can hand to an AI agent.

[![stars](https://img.shields.io/github/stars/bam-bam-2/solo-skills?style=social)](https://github.com/bam-bam-2/solo-skills/stargazers)
[![license](https://img.shields.io/badge/license-MIT-black)](LICENSE)

[한국어](README.md) · [Changelog (Korean)](CHANGELOG.md) · [What I leave running (Korean)](fleet.md)

Ask in plain words, like "turn this manuscript into a book" or "clear my unanswered comments", and the agent follows the steps written here. The skills are built around tools people in Korea use to work alone: Naver Blog, KakaoTalk, Threads, Discord, Notion. They work in Claude Code, Codex and other agents that read `SKILL.md`.

The skills themselves are written in Korean.

![A book made with book-pdf: cover, contents and an open spread](assets/book-pdf.jpg)

This book was made with `book-pdf`. Give it a Markdown manuscript and it adds the cover, a table of contents with real page numbers, running headers and a colophon, then exports PDF and EPUB. The sample is four short stories by Kim Yu-jeong, now in the public domain, at 49 pages.

## Install

```bash
# pick from the list
npx skills add bam-bam-2/solo-skills

# or install just one
npx skills add bam-bam-2/solo-skills --skill korean-proofread
```

In Claude Code you can install all of them as a plugin.

```
/plugin marketplace add bam-bam-2/solo-skills
/plugin install solo-skills@bam-bam-2
```

You can also copy any folder under `skills/` into your agent's skill folder (`~/.claude/skills/` for Claude Code). No skill depends on another.

## You see it before it goes out

Email, texts, Discord notices, threads and replies all start as a preview. You see who gets what, and nothing is sent until you add `--go`. Deleting Notion pages works the same way.

Every skill opens with a **before you install** note: the permissions it needs, what leaves your computer, and whether it can be undone.

## Writing

| Skill | What it does |
|---|---|
| [korean-proofread](skills/korean-proofread/) | Flags Korean spelling and spacing errors with the rule behind each one, flags lines that read like AI, and shows every change |
| [voice-card](skills/voice-card/) | Measures about 30 of your own posts and tells you how far a draft is from the way you normally write |
| [naver-blog-post](skills/naver-blog-post/) | Drafts reviews, how-to posts and activity logs for Naver Blog, and checks sponsorship labels and personal data |
| [threads-long-thread](skills/threads-long-thread/) | Writes a long connected thread and posts it in order once you approve |
| [threads-reply](skills/threads-reply/) | Collects comments you have not answered and drafts replies modelled on ones you wrote before |
| [threads-analytics](skills/threads-analytics/) | Pulls your posts and metrics from the official API and finds what worked and when reach dropped |

## Books, video and images

| Skill | What it does |
|---|---|
| [book-pdf](skills/book-pdf/) | Turns a manuscript into a real-looking book in PDF and EPUB, then checks for broken glyphs and wrong page numbers |
| [lecture-recording-captions](skills/lecture-recording-captions/) | Adds word-by-word captions and title cards to a lecture recording |
| [web-demo-video](skills/web-demo-video/) | Uses a real website on camera and turns it into a short demo video |
| [testimonial-clips](skills/testimonial-clips/) | Finds the testimonial in a customer call and cuts it into a short clip, including how to ask for consent |
| [threads-to-reels](skills/threads-to-reels/) | Turns a post that did well into a reel with your own photos and voice |
| [measured-ui-callouts](skills/measured-ui-callouts/) | Draws highlight boxes in the right place on screenshots and covers personal data |
| [multi-method-image-generation](skills/multi-method-image-generation/) | Makes the same image several ways and puts the results side by side |

![A to-do app demo made with web-demo-video](assets/web-demo-video.gif)

`web-demo-video` does not record your screen. It opens the site, types and clicks, and captures one frame at a time. The clip above films the [TodoMVC](https://todomvc.com) example.

## Meetings and clients

| Skill | What it does |
|---|---|
| [meeting-minutes](skills/meeting-minutes/) | Writes minutes your team can read from a transcript or recording, and checks them against what was left open last time |
| [meeting-summary](skills/meeting-summary/) | Pulls decisions, to-dos and open questions out of long minutes |
| [advisory-minutes](skills/advisory-minutes/) | Writes up a 1:1 advisory session so you can hand it straight to the client |
| [value-based-proposal](skills/value-based-proposal/) | Prices a proposal on what changes for the client instead of hours worked |

## Messages and email

| Skill | What it does |
|---|---|
| [kakaotalk-cli](skills/kakaotalk-cli/) | Reads and sends KakaoTalk on a Mac, and checks it has the right room first |
| [phone-sms-send](skills/phone-sms-send/) | Texts people one by one from your own number on a Mac and confirms each one went out |
| [iphone-sms-read](skills/iphone-sms-read/) | Reads iPhone messages synced to a Mac, including one-time codes. Read only |
| [naver-mail](skills/naver-mail/) | Reads Naver Mail without a browser, saves attachments and replies |
| [recruit-mail](skills/recruit-mail/) | Sends a recruiting email after removing people who already applied or opted out |

## Communities and events

| Skill | What it does |
|---|---|
| [community-launch](skills/community-launch/) | Prepares the copy and running order for opening a paid community or a new cohort |
| [community-broadcast](skills/community-broadcast/) | Rewrites one announcement for each channel, posts it, then reads it back to check |
| [event-sales-script](skills/event-sales-script/) | Writes a full set of event copy, from the first reveal to the day-before notice |
| [workshop-prep](skills/workshop-prep/) | Interviews participants, decides what each will make, and plans the schedule and materials |

## Bots and scheduled jobs

| Skill | What it does |
|---|---|
| [daily-brief-bot](skills/daily-brief-bot/) | Picks new posts from the blogs and news you follow and sends them to Discord every morning |
| [discord-agent-fleet](skills/discord-agent-fleet/) | Keeps Discord bots running on an always-on Mac and finds out why one stopped |
| [discord-reminder](skills/discord-reminder/) | Sends you one Discord message at a set time, then deletes itself |
| [remote-offload](skills/remote-offload/) | Moves work that is too heavy for your laptop to another computer |
| [claude-codex-fallback](skills/claude-codex-fallback/) | Continues on Codex only when Claude hits its usage limit |
| [notion-delete](skills/notion-delete/) | Moves Notion pages to the trash or restores them |

## Who made this

I'm bam bam (Ahn Taehyun). I run [GET100](https://get100.co.kr), a community for people who lead communities in Korea.

I have no employees. Whenever I had done the same chore about three times and caught myself asking why I was still doing it, I automated it. On December 26, 2026 I counted more than 90 scheduled jobs on one Mac mini. The steps other people can use became the skills in this repo. Each skill also says where I got stuck.

## Tools and data it builds on

| Name | Where |
|---|---|
| [kmsg](https://github.com/channprj/kmsg) (MIT) | Reading and sending KakaoTalk in `kakaotalk-cli` |
| [Vivliostyle](https://github.com/vivliostyle/vivliostyle-cli) (AGPL-3.0), [Pandoc](https://pandoc.org) | Typesetting in `book-pdf`. Installed separately, not included here |
| [bookforge](https://github.com/gongnyang/bookforge) (MIT) | Quality checks in `book-pdf` |
| [Playwright](https://playwright.dev), [FFmpeg](https://ffmpeg.org), [mlx-whisper](https://github.com/ml-explore/mlx-examples/tree/main/whisper) | Video and caption skills |
| [KatFishNet](https://github.com/Shinwoo-Park/katfishnet) (ACL 2025) | Testing the tone rules in `korean-proofread` |
| National Institute of Korean Language loanword list and Standard Korean Dictionary | Word list in `korean-proofread` |

## Found a problem?

Open an [issue](https://github.com/bam-bam-2/solo-skills/issues) or a pull request. English is fine. Contribution notes are in [CONTRIBUTING.md](CONTRIBUTING.md).

If one of these saved you time, a star helps other people find it.

[MIT](LICENSE)
