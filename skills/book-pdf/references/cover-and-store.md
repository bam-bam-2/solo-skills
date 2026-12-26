# 표지와 판매처 이미지

## 표지에 들어가는 것

- 크게 읽히는 제목
- 제목을 그림으로 보여 주는 장치 하나. 예를 들어 '정가를 지우는 법'이라면 줄 그은 가격표
- 지은이와 펴낸 곳

크기는 신국판 비율인 1600x2368 이상으로 만든다. 다 만들면 가로 100픽셀로 줄여 제목이 읽히는지 본다.

## HTML로 그려서 뽑기

색과 글자를 정확히 맞추고 싶으면 HTML로 그려서 크롬으로 찍는다.

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless --hide-scrollbars \
  --window-size=1600,2368 --screenshot=cover.png "file://$PWD/cover.html"
magick cover.png -quality 93 cover.jpg
magick cover.jpg -resize 100x 줄여보기.png
```

글꼴을 인터넷에서 불러오면 받기 전에 찍히는 때가 있다. `--virtual-time-budget=5000`을 붙이거나 글꼴 파일을 옆에 두고 쓴다.

## 판매처마다 실제로 보이는 크기가 다르다

올리라는 크기와 화면에 보이는 크기가 다르다. **올리기 전에 실제로 보이는 크기로 잘라 본다.** 아래는 2026년 9월에 만년필(10000yearspen.com)에서 잰 값이다. 바뀌었을 수 있으니 다시 재고 쓴다.

| 자리 | 올리는 크기 | 실제로 보이는 부분 |
|---|---|---|
| 상품 커버 | 2100x900 | 세로 가운데 약 380픽셀 |
| 목록 썸네일 | 1200x1600 | 102x138로 줄어든다 |

```bash
magick cover_wide.jpg -gravity center -crop 2100x380+0+0 +repage 확인_커버.jpg
magick thumb.jpg -resize 102x138 확인_썸네일.png
```

썸네일은 표지를 그대로 쓰고 아래에 색 띠 하나만 두르는 편이 나았다. 구성표를 넣으면 작은 목록에서 지저분해 보인다.

## 올린 다음

- 저장한 직후에는 고치기 전 화면이 다시 보이는 때가 있다. 새로 고친 뒤에 판단한다. 옛 화면에서 다시 저장하면 방금 고친 내용이 사라진다.
- 구매자가 보는 화면으로 열어 첨부 파일 수와 영상이 그대로 있는지 센다.
