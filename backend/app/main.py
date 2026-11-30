"""StrokeDeck backend: the API the StrokeDeck front end expects.

Routes are served under /api and also under /port/8000/api, because the built
front end uses the relative base "port/8000" whenever it is not on localhost.
The front end itself (index.html + assets/) is served from STATIC_DIR, so one
deployment gives a working app at a single URL.
"""
from __future__ import annotations

import asyncio
import os
import secrets
import shutil
import tempfile
import time
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import deck, lexicon, media, strokes, tts

ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = Path(os.environ.get("STATIC_DIR", ROOT.parent))
WORK = Path(os.environ.get("WORK_DIR", tempfile.gettempdir())) / "strokedeck"
WORK.mkdir(parents=True, exist_ok=True)
KEEP_SECONDS = 2 * 3600
DOWNLOADS: dict[str, tuple[Path, str, float]] = {}

app = FastAPI(title="StrokeDeck")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",")],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
api = APIRouter()


def _client() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(20.0, connect=10.0), headers={"User-Agent": media.UA})


def _cleanup():
    now = time.time()
    for token, (path, _, created) in list(DOWNLOADS.items()):
        if now - created > KEEP_SECONDS:
            shutil.rmtree(path.parent, ignore_errors=True)
            DOWNLOADS.pop(token, None)


# ---------------------------------------------------------------- lookups

class PreviewIn(BaseModel):
    words: str = ""
    lang: str = "yue-HK"


@api.post("/preview")
async def preview(body: PreviewIn):
    rows = await asyncio.to_thread(lexicon.lookup_rows, body.words, body.lang)
    return {"ok": True, "rows": rows}


# ---------------------------------------------------------------- voices

@api.get("/edge-voices")
async def edge_voices(lang: str = "yue-HK"):
    try:
        return {"ok": True, "voices": await tts.edge_voices(lang)}
    except Exception as e:
        return {"ok": False, "voices": [], "error": str(e)}


@api.get("/voice-sample")
async def voice_sample(voice: str = Query(...)):
    lang = {"zh-HK": "yue-HK", "zh-CN": "cmn-CN", "zh-TW": "cmn-TW"}.get(voice[:5], "yue-HK")
    try:
        audio = await tts.edge_speak(tts.SAMPLE_TEXT[lang], voice)
    except Exception as e:
        raise HTTPException(503, f"voice unavailable: {e}")
    return Response(audio, media_type="audio/mpeg")


class VoicesIn(BaseModel):
    google_key: str
    lang: str = "yue-HK"


@api.post("/voices")
async def google_voices(body: VoicesIn):
    try:
        async with _client() as c:
            return {"ok": True, "voices": await tts.google_voices(c, body.google_key, body.lang)}
    except Exception as e:
        return {"ok": False, "voices": [], "error": type(e).__name__}


# ---------------------------------------------------------------- generate

class WordIn(BaseModel):
    word: str
    jyutping: str | None = ""
    meaning: str | None = ""
    image_query: str | None = ""
    per_char_jyut: list[str] | None = None


class ImageSource(BaseModel):
    id: str
    key: str | None = None


class GenerateIn(BaseModel):
    deck_name: str = "My Chinese Deck"
    words: list[WordIn]
    google_key: str | None = None
    tts_lang: str = "yue-HK"
    tts_voice: str | None = None
    pexels_key: str | None = None          # old "Pixabay key" field; used if image_sources is absent
    image_sources: list[ImageSource] | None = None
    fetch_images: bool = True
    fetch_audio: bool = True
    tts_provider: str = "edge"
    edge_voice: str | None = None


EDGE_LIMIT = asyncio.Semaphore(int(os.environ.get("EDGE_CONCURRENCY", "2")))


async def _audio_for(c, w: WordIn, body: GenerateIn) -> tuple[bytes | None, str | None, str | None]:
    """Chosen provider first, then the other free one, then Google Cloud if a key is set."""
    edge_voice = body.edge_voice or tts.default_edge_voice(body.tts_lang)
    google_key = body.google_key or os.environ.get("GOOGLE_TTS_API_KEY")
    if body.tts_provider == "google" and google_key:
        order = ["cloud", "edge", "translate"]
    else:
        order = ["edge", "translate", "cloud"]
    errors = []
    for provider in order:
        try:
            if provider == "edge":
                async with EDGE_LIMIT:
                    return await tts.edge_speak(w.word, edge_voice), "microsoft", None
            if provider == "translate":
                return await tts.gtranslate_speak(w.word, body.tts_lang), "google_translate", None
            if provider == "cloud" and google_key:
                voice = body.tts_voice or f"{body.tts_lang}-Standard-A"
                return await tts.google_speak(c, w.word, google_key, body.tts_lang, voice), "google", None
        except Exception as e:
            msg = str(e)[:60]
            errors.append(f"{provider}: {type(e).__name__}{' ' + msg if msg else ''}")
    return None, None, "; ".join(errors) or "no audio provider"


@api.post("/generate")
async def generate(body: GenerateIn):
    _cleanup()
    words = [w for w in body.words if w.word.strip()]
    if not words:
        return JSONResponse({"ok": False, "error": "No words to export."})
    deck_name = (body.deck_name or "My Chinese Deck").strip()
    prefer_trad = body.tts_lang != "cmn-CN"
    job = Path(tempfile.mkdtemp(dir=WORK))
    warnings: list[str] = []
    audio_sources: dict[str, int] = {}
    sem = asyncio.Semaphore(4)
    if body.image_sources is not None:
        sources = [x.model_dump() for x in body.image_sources]
    elif body.pexels_key:
        sources = [{"id": "pixabay", "key": body.pexels_key}] + [{"id": p} for p in ("openverse", "wikimedia")]
    else:
        sources = None

    async with _client() as c:
        async def one(w: WordIn) -> dict:
            async with sem:
                word = w.word.strip()
                svg, missing = strokes.word_svgs(word, w.per_char_jyut, prefer_trad)
                note = {"word": word, "jyutping": w.jyutping or "", "meaning": w.meaning or "",
                        "svg": svg, "audio": None, "image": None, "warnings": []}
                if missing:
                    note["warnings"].append(f"{word}: no stroke data for {''.join(missing)}")
                if body.fetch_images and (w.image_query or "").strip():
                    jpg, _, err = await media.fetch_image(c, w.image_query.strip(), sources)
                    if jpg:
                        name = deck.media_name("img", word, "jpg")
                        (job / name).write_bytes(jpg)
                        note["image"] = name
                    else:
                        note["warnings"].append(f"{word}: no image ({err})")
                if body.fetch_audio:
                    audio, source, err = await _audio_for(c, w, body)
                    if audio:
                        name = deck.media_name("audio", word, "mp3")
                        (job / name).write_bytes(audio)
                        note["audio"] = name
                        audio_sources[source] = audio_sources.get(source, 0) + 1
                    else:
                        note["warnings"].append(f"{word}: no audio ({err})")
                return note

        notes = await asyncio.gather(*(one(w) for w in words))
    for n in notes:
        warnings.extend(n.pop("warnings"))

    media_files = sorted(str(p) for p in job.iterdir())
    filename = f"{deck.safe_filename(deck_name)}.apkg"
    out = job / "deck.apkg"
    try:
        stats = await asyncio.to_thread(deck.build, deck_name, notes, out, media_files)
    except Exception as e:
        shutil.rmtree(job, ignore_errors=True)
        return JSONResponse({"ok": False, "error": f"could not build deck ({type(e).__name__})"})

    token = secrets.token_urlsafe(16)
    DOWNLOADS[token] = (out, filename, time.time())
    return {
        "ok": True,
        "token": token,
        "filename": filename,
        "notes": stats["notes"],
        "cards": stats["cards"],
        "media": len(media_files),
        "audio_sources": audio_sources,
        "size_bytes": out.stat().st_size,
        "warnings": warnings,
    }


@api.get("/download/{token}")
async def download(token: str):
    item = DOWNLOADS.get(token)
    if not item or not item[0].exists():
        raise HTTPException(404, "This deck has expired. Generate it again.")
    path, filename, _ = item
    return FileResponse(path, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename=\"deck.apkg\"; filename*=UTF-8''{quote(filename)}"
    })


@api.get("/image-providers")
async def image_providers():
    return {"ok": True, "providers": media.provider_info()}


class ImageTestIn(BaseModel):
    provider: str
    key: str | None = None
    query: str = "umbrella"


@api.post("/image-test")
async def image_test(body: ImageTestIn):
    """Check a key: one search, report how many results came back."""
    if body.provider not in media.PROVIDERS:
        return {"ok": False, "error": "unknown source"}
    try:
        async with _client() as c:
            urls = await media.search_one(c, body.provider, body.key, body.query)
        return {"ok": bool(urls), "results": len(urls), "error": None if urls else "no results"}
    except httpx.HTTPStatusError as e:
        code = e.response.status_code
        hint = {401: "key rejected", 403: "key rejected or quota used up", 429: "rate limit reached"}.get(code, "")
        return {"ok": False, "error": f"HTTP {code} {hint}".strip()}
    except Exception as e:
        if str(e) == "no key":
            return {"ok": False, "error": "no key"}
        label = media.PROVIDERS[body.provider][0]
        return {"ok": False, "error": f"could not reach {label} ({type(e).__name__})"}


@api.get("/health")
async def health():
    return {"ok": True}


app.include_router(api, prefix="/api")
app.include_router(api, prefix="/port/8000/api")

if (STATIC_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
