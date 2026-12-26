# 줌 클라우드 녹화 받기

줌은 화면과 소리에 더해 자막 파일(VTT)까지 준다. 이 파일이 있으면 받아쓰기를 건너뛴다. 클라우드 녹화 설정에서 '오디오 받아쓰기 만들기'를 켜 둬야 생긴다.

## 한 번만 하는 준비

1. [줌 앱 마켓플레이스](https://marketplace.zoom.us/develop/create)에서 'Server-to-Server OAuth' 앱을 만든다.
2. 권한에 `cloud_recording:read:list_recording_files:admin`과 `cloud_recording:read:list_user_recordings:admin`을 넣고 앱을 켠다.
3. 앱 화면의 Account ID, Client ID, Client Secret을 나만 읽을 수 있는 파일에 적는다. (`chmod 600`)

```
ZOOM_ACCOUNT_ID=...
ZOOM_CLIENT_ID=...
ZOOM_CLIENT_SECRET=...
```

## 받기

```bash
python3 scripts/zoom_fetch.py --env-file ~/.config/zoom/env                  # 최근 30일 녹화 목록
python3 scripts/zoom_fetch.py --env-file ~/.config/zoom/env 12345678901 work/   # 회의 번호로 받기
```

화면이 여러 벌이면 '발표자가 함께 나오는 화면 공유'(`shared_screen_with_speaker_view`)를 먼저 고른다.

## 걸리기 쉬운 곳

- `invalid_client`는 앱이 꺼졌거나, 적어 둔 값이 예전 앱의 것일 때 나온다. 마켓플레이스에서 지금 쓰는 앱의 값과 맞춰 본다.
- 내려받기 주소 뒤에 `?access_token=`을 붙이는 방법은 2023년 2월에 막혔다. 토큰은 `Authorization` 헤더로 보내야 한다.
- API가 알려 주는 `duration`은 회의 시간이고 녹화 파일 길이와 다르다. 설정 파일의 `end`에는 `ffprobe`로 잰 길이를 넣는다.
- 녹화가 끝난 직후에는 목록에 없을 수 있다. 처리에 회의 시간만큼 걸리기도 한다.
