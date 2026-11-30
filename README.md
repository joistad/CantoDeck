# StrokeDeck

**▶ Open the web app: [joistad.github.io/strokedeck-app](https://joistad.github.io/strokedeck-app/)** (front end only until the backend is deployed and linked, see below)

Chinese Anki deck workshop: paste a word list, review readings and meanings, and download an `.apkg` with jyutping, a picture, pronunciation audio and animated stroke order for every character.

## Layout

| Path | What |
|---|---|
| `index.html`, `assets/` | Built front end (React, compiled; no source) |
| `assets/strokedeck-extras.js` | Picture sources panel (added outside the compiled bundle) |
| `assets/strokedeck-preview.js`, `-preview-data.js`, `assets/demo/` | Front-page card preview: real card layout, stroke SVGs from `backend/scripts/build_demo.py`, Microsoft clips recorded by the smoke test |
| `backend/` | FastAPI server the front end talks to |
| `Dockerfile` | Front end + backend in one container (Render, Cloud Run, anywhere) |
| `render.yaml` | Render blueprint (free Docker web service) |

GitHub Pages isn't available for private repos on the Free plan, so the static copy of the site is served from the public repo [joistad/strokedeck-app](https://github.com/joistad/strokedeck-app).

## Backend

Rebuilt from the front end's API calls and the card format of the existing "Stroke-Order Cards (animated, two-way)" note type.

| Endpoint | Does |
|---|---|
| `POST /api/preview` | Word list (one per line, `word \| meaning` to override) → jyutping, meaning, image search term per word |
| `GET /api/edge-voices?lang=` | Microsoft neural voices for yue-HK / cmn-CN / cmn-TW |
| `GET /api/voice-sample?voice=` | Short sample clip |
| `POST /api/voices` | Google TTS voices for a user-supplied API key |
| `POST /api/generate` | Builds the deck; returns a download token and stats |
| `GET /api/download/{token}` | The `.apkg` (kept 2 hours) |

All routes also answer under `/port/8000/api/...`, which is where the compiled front end sends requests when it isn't on localhost. That way the unmodified front end works when served by this backend.

**Data**
- Meanings: CC-CEDICT (bundled with `pycccedict`). CC-Canto and the CC-CEDICT Cantonese readings from cantonese.org are downloaded during the Docker build. Without them, Cantonese-only words (冇, 鍾意…) get a blank meaning to fill in during review.
- Cantonese readings: CC-Canto/readings when available, otherwise ToJyutping on the traditional form (so 房价 → fong4 gaa3).
- Stroke order: AnimCJK (traditional, then simplified), with makemeahanzi as fallback, prebuilt into `backend/data/strokes.sqlite`. Rebuild with `backend/scripts/build_stroke_data.py`.
- Images: the "Picture sources" list in the app's Voice & images drawer (`assets/strokedeck-extras.js`). Turn each source on or off, set the order, paste a key, test it. Sources are tried top to bottom and the first usable picture wins (shrunk to 640 px JPEG).
  - Google Images: Serper (2,500 free searches once), SerpApi (250 a month)
  - Web image search: Brave (about $5 free credit a month, card required)
  - Stock: Pixabay, Unsplash, Pexels (free keys)
  - No key: Openverse, Wikimedia Commons
  Keys and choices are stored in the browser's localStorage, per browser and per site address, and sent with each deck request. The server never stores them.
- Audio, in this order unless Google Cloud is chosen in the app:
  1. Microsoft neural voices via edge-tts (free, unofficial). At most 2 requests at a time (`EDGE_CONCURRENCY`), each retried up to 3 times with backoff.
  2. Google Translate voice via gTTS (free, unofficial, has Cantonese)
  3. Google Cloud TTS, if a key is typed in the app (remembered in the browser) or `GOOGLE_TTS_API_KEY` is set

**Server-side keys** are optional: `SERPER_API_KEY`, `SERPAPI_API_KEY`, `BRAVE_API_KEY`, `PIXABAY_API_KEY`, `UNSPLASH_ACCESS_KEY`, `PEXELS_API_KEY` as environment variables (Render: service → Environment). A source with a server key shows "Key set on the server" in the app and works without a key in the browser. For the GitHub smoke test, add the same names under repo Settings → Secrets → Actions.

**Deck format**
- Note type ID `1739553727`, the same as the newest "Stroke-Order Cards (animated, two-way)" in the iTalki collection. Imports therefore go into that note type instead of creating another "+" copy.
- Fields: Expression, Jyutping (`[fong4 gaa3]`), Reading (meaning), Audio, Image (`<img><br>meaning`), StrokeOrder (one animated SVG per character, same format and timing as the existing cards).
- Two cards per word, "Picture → Word" and "Characters → Everything", shuffled independently in the new-card queue. Words with no picture and no meaning get only the character card.
- Note GUIDs come from the word, so re-importing the same word updates the note instead of duplicating it.

## Run locally

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Open http://localhost:8000. The first start builds `data/lexicon.sqlite`, which takes a few seconds.

## Deploy

**Render (free, sleeps after 15 min idle, ~1 min to wake):** New → Blueprint → pick this repo (uses `render.yaml`). Or create a Docker web service on the Free plan pointing at the repo.

**Google Cloud Run (free tier, needs a billing account):**
```bash
gcloud run deploy strokedeck --source . --region europe-north1 \
  --allow-unauthenticated --max-instances 1 --memory 1Gi --timeout 900
```
`--max-instances 1` keeps the generated deck and its download on the same instance.

Either way the app is then complete at the service URL. To make the GitHub Pages copy work as well, replace `` `port/8000` `` in `assets/index-*.js` in **joistad/strokedeck-app** with the service URL (e.g. `` `https://strokedeck.onrender.com` ``). CORS is open by default; set `ALLOWED_ORIGINS=https://joistad.github.io` to restrict it.

## Live smoke test

`.github/workflows/smoke-test.yml` runs `backend/scripts/smoke_test.py` on GitHub's servers whenever `backend/` changes (or by hand under Actions → Live smoke test → Run workflow). It calls the real Microsoft, Google Translate, Openverse and Wikimedia services, downloads CC-Canto, builds a 30-word deck through the API, and force-pushes `summary.md`, the deck and audio/image samples to the `smoke-results` branch.

First run (30 Nov 2026, GitHub/Azure runner): all three Cantonese Microsoft voices worked; 30/30 words one after another; 26/30 when 8 were sent at once with no retry (Microsoft closed the connection on the rest), which is why the app limits itself to 2 at a time with retries; full deck 30/30 Microsoft audio, 29/30 images. GitHub runners are not Render, so check audio once more after deploying.
