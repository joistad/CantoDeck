# StrokeDeck

**▶ Open the web app: [joistad.github.io/strokedeck-app](https://joistad.github.io/strokedeck-app/)** (front end only until the backend is deployed and linked, see below)

Chinese Anki deck workshop: paste a word list, review readings and meanings, and download an `.apkg` with jyutping, a picture, pronunciation audio and animated stroke order for every character.

## Layout

| Path | What |
|---|---|
| `index.html`, `assets/` | Built front end (React, compiled; no source) |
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
- Images: Pexels (if a key is given) → Openverse → Wikimedia Commons, shrunk to 640 px JPEG.
- Audio: edge-tts (Microsoft voices, free, unofficial) with Google Cloud TTS as fallback when a key is given, or Google first if chosen.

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

## Not verified yet

This workspace can't reach Microsoft, Openverse, Wikimedia, Pexels, Google or cantonese.org. Deck building, readings, meanings, stroke SVGs and Anki import were tested. The network calls (images, audio, voice lists, CC-Canto download) get their first real run once deployed.
