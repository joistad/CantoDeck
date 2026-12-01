# How CantoDeck works

This page is for people who want to run, change or deploy CantoDeck. To use the app, see the [README](../README.md).

## The big picture

CantoDeck has two parts:

- **The web page** (`index.html` and `assets/`) is what you see in the browser. It's a compiled React app; its original source isn't in this repo. A few smaller scripts sit alongside it and add the parts built later: the picture-source settings (`assets/cantodeck-extras.js`) and the card preview on the front page (`assets/cantodeck-preview.js`).
- **The server** (`backend/`) is a small Python app (FastAPI). It looks up words, fetches pictures and audio, and builds the Anki file.

The server also serves the web page, so a single deployment gives you the whole app at one address.

A copy of the web page also runs on GitHub Pages from [joistad/cantodeck-app](https://github.com/joistad/cantodeck-app). It talks to the same server.

## What happens when you make a deck

1. **Review entries.** The page sends your word list to the server (`POST /api/preview`). For each word, the server looks up:
   - the **meaning** in CC-CEDICT, plus CC-Canto for Cantonese-only words such as 冇 and 鍾意. If a word isn't in either dictionary but splits cleanly into known words (銀行 + 貸款), it combines their meanings. Otherwise it leaves the meaning blank for you to fill in.
   - the **jyutping reading**, from CC-Canto's readings when available, otherwise from ToJyutping. Simplified characters are converted to traditional first, which gives better readings (房价 → fong4 gaa3).
   - a short English **search term** for the picture, taken from the meaning.
2. **Generate.** The page sends the reviewed list back (`POST /api/generate`). For each word, the server:
   - draws the **stroke-order animation** for each character from the stroke data in `backend/data/strokes.sqlite`;
   - finds a **picture** using the sources you switched on, in your order, and shrinks it to fit the card;
   - records the **pronunciation** with Microsoft's neural voices. If that fails, it uses Google Translate's voice, then Google Cloud if you gave a key.
3. It packs everything into an `.apkg` file and gives the page a download link (`GET /api/download/…`). Files are deleted after two hours.

Other endpoints: `GET /api/edge-voices` lists the Microsoft voices, `GET /api/voice-sample` plays a short sample, `POST /api/voices` lists Google Cloud voices for a key, `GET /api/image-providers` and `POST /api/image-test` back the picture-source settings, and `GET /api/health` says the server is up.

## The cards

Every note uses a note type called **"Stroke-Order Cards (animated, two-way)"**, with six fields: Expression, Jyutping, Reading (the meaning), Audio, Image and StrokeOrder. Its two card templates and styling are in `backend/app/templates/`.

A few details:

- The note type has a fixed ID, so importing a second deck adds to the same note type instead of creating "Stroke-Order Cards+" copies.
- Each note's ID comes from the word itself, so importing a word again updates the existing note instead of duplicating it.
- The order of new cards is planned, not purely random. Anki takes each day's new cards in the order they're stored, so CantoDeck stores them so that the two card types alternate (shuffled within blocks of four), and so that each word's two cards are about half the deck apart: the first half holds the picture cards of one group of words and the character cards of the other, and the second half the reverse. Every day's batch is then balanced and never contains both cards of one word. Within a day, Anki's default "New card sort order" (card type first) still groups the day's cards by type; "Order gathered" keeps CantoDeck's mix. See `plan_new_queue` in `backend/app/deck.py`.
- A word with neither a picture nor a meaning gets only the characters card, because a blank picture card would be useless.

The stroke animations are plain SVG with built-in animation, so they work in every Anki app without any add-on.

## Pictures and API keys

The picture sources and their order are set in the app and saved in the visitor's browser (localStorage). Keys travel with each deck request, and the server doesn't store them.

You can also give keys to the server instead, so every visitor can use that source. Set any of these as environment variables: `PIXABAY_API_KEY`, `SERPER_API_KEY`, `SERPAPI_API_KEY`, `BRAVE_API_KEY`, `UNSPLASH_ACCESS_KEY`, `PEXELS_API_KEY`, `GOOGLE_TTS_API_KEY`. The app then shows "Key set on the server" for those sources.

Other settings:
- `EDGE_CONCURRENCY`: how many Microsoft voice requests run at once. The default of 2 is deliberately low, because Microsoft drops connections when too many arrive together.
- `ALLOWED_ORIGINS`: which websites may call the server. The default is any.

## Data files

- `backend/data/strokes.sqlite`: stroke shapes and centre lines for about 10,000 characters, from AnimCJK (traditional first, then simplified) with Make Me a Hanzi filling the gaps. It's rebuilt with `backend/scripts/build_stroke_data.py` from those projects' `graphics*.txt` files.
- The dictionaries aren't stored in the repo. CC-CEDICT comes with the `pycccedict` package. CC-Canto is downloaded from cantonese.org when the Docker image is built (`backend/scripts/fetch_cccanto.py`). On first start, the server combines them into `backend/data/lexicon.sqlite`.
- `assets/cantodeck-preview-data.js` and `assets/demo/` hold the front-page preview: four example words with real stroke animations (made by `backend/scripts/build_demo.py`) and Microsoft voice clips. The pictures in the preview are simple illustrations drawn for this project.

## Running and deploying

**On your own computer:**

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Open http://localhost:8000.

**On Render (free):** the `render.yaml` file describes the service. In Render, choose New → Blueprint and pick this repository. The free plan sleeps after 15 minutes without visitors and takes about a minute to wake up. The live app at cantodeck.onrender.com runs this way and redeploys automatically whenever `main` changes.

**Anywhere that runs Docker** (Google Cloud Run, Fly.io, a home server): use the `Dockerfile`. On Cloud Run, limit the service to one instance (`--max-instances 1`), so a deck and its download link are handled by the same machine.

If the server moves to a new address, update the GitHub Pages copy too: in joistad/cantodeck-app, change `window.CANTODECK_API` in `index.html` and the server address inside `assets/index-*.js`.

## Automatic checks

The workflow in `.github/workflows/smoke-test.yml` runs whenever the server code changes. It calls the real Microsoft, Google Translate, Openverse and Wikimedia services, builds a 30-word test deck, and saves a short report with sample audio and the deck to the `smoke-results` branch. It exists because the free voice and picture services are unofficial or rate-limited, and can change without notice.
