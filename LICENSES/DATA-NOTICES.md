# Third-party data in CantoDeck

## Stroke order data: `backend/data/strokes.sqlite`

Built by `backend/scripts/build_stroke_data.py` from:

- **AnimCJK** by FM&SH, https://github.com/parsimonhi/animCJK.
  `graphicsZhHant.txt` and `graphicsZhHans.txt`, derived from the Arphic PL KaitiM GB/Big5 fonts and Make Me a Hanzi.
- **Make Me a Hanzi** by Shaunak Kishore, https://github.com/skishore/makemeahanzi.
  `graphics.txt`, derived from the Arphic PL KaitiM GB and Arphic PL UKai fonts.

Both projects distribute these files under the **Arphic Public License** (included here as `ARPHICPL.TXT`).
`strokes.sqlite` is a modified form of them: coordinates converted to SVG orientation and stored per character.
It is distributed under the same license.

## Downloaded at build time (not stored in this repo)

- **CC-CEDICT** (via the `pycccedict` package), MDBG, CC BY-SA 4.0. https://cc-cedict.org
- **CC-Canto** and **Cantonese readings for CC-CEDICT**, Pleco Software, CC BY-SA 3.0. https://cantonese.org

## Fetched per deck at run time

Pictures come from the image sources the user enables (Pixabay, Openverse, Wikimedia Commons, etc.) under each source's own terms.
Audio comes from Microsoft's Edge Read Aloud voices (unofficial, via edge-tts), Google Translate's voice (unofficial, via gTTS) or Google Cloud Text-to-Speech with the user's key.
