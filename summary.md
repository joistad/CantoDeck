# CantoDeck: live service check
Run on Linux-7.0.0-1020-azure-x86_64-with-glibc2.43, Python 3.12.16, 2026-12-01 16:04 UTC


## Microsoft voices (edge-tts)

- Voices yue-HK: 3 (HiuGaai, HiuMaan, WanLung)
- Voices cmn-CN: 6 (Xiaoxiao, Xiaoyi, Yunjian, Yunxi, Yunxia, Yunyang)
- Voices cmn-TW: 3 (HsiaoChen, YunJhe, HsiaoYu)
- zh-HK-HiuGaaiNeural: OK, 11232 bytes, 0.5s
- zh-HK-HiuMaanNeural: OK, 11232 bytes, 0.7s
- zh-HK-WanLungNeural: OK, 11232 bytes, 0.6s
- Sequential, no retry: 30/30 OK in 19s
- Burst of 8 at once, no retry: 30/30 OK in 3s

## Demo clips for the front page

- 雨傘: OK
- 咖啡: OK
- 香蕉: OK
- 蘋果: OK
- 圖書館: OK

## Google Translate voice (gTTS, fallback)

- Cantonese: 6/6 OK

## Images

- Openverse: results for 8/8 queries
- Wikimedia Commons: results for 8/8 queries
- fetch_image('umbrella'): Openverse 
- fetch_image('house price'): Openverse 
- fetch_image('key'): Openverse 
- fetch_image('banana'): Openverse 

## Dictionary

- CC-Canto files: cccanto.txt, cccedict-canto-readings.txt
- 鍾意 [zung1 ji3] to like
- 冇 [mou5] no; nothing
- 睇 [tai2] to catch
- 二手楼 [ji6 sau2 lau4] (blank)
- 房价 [fong4 gaa3] house price; cost of housing

## Full deck through the API

- 30 words in 16s: notes 30, cards 59, media 59, audio {'microsoft': 30}, 2.2 MB
  - 冇: no stroke data for 冇
