"""One picture per word, shrunk to a JPEG that fits the card.

The app sends the user's chosen sources in order, each with its key (stored in
their browser). A source with no key in the request falls back to the server's
environment variable, if set. With no list in the request, every source with a
server key is used, then the free ones.
"""
from __future__ import annotations

import io
import os

import httpx
from PIL import Image

UA = "StrokeDeck/1.0 (Anki deck builder; https://github.com/joistad)"
MAX_SIDE = 640


def _to_jpeg(data: bytes) -> bytes | None:
    try:
        im = Image.open(io.BytesIO(data))
        im.load()
    except Exception:
        return None
    if im.width < 80 or im.height < 80:   # icons, tracking pixels
        return None
    if im.mode not in ("RGB", "L"):
        bg = Image.new("RGB", im.size, "white")
        if im.mode in ("RGBA", "LA", "P"):
            im = im.convert("RGBA")
            bg.paste(im, mask=im.split()[-1])
        else:
            bg.paste(im.convert("RGB"))
        im = bg
    im.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    im.convert("RGB").save(out, "JPEG", quality=82, optimize=True)
    return out.getvalue()


async def _brave(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://api.search.brave.com/res/v1/images/search",
                         params={"q": query, "count": 5, "safesearch": "strict"},
                         headers={"X-Subscription-Token": key, "Accept": "application/json"})
    r.raise_for_status()
    out = []
    for x in r.json().get("results", []):
        url = (x.get("properties") or {}).get("url") or (x.get("thumbnail") or {}).get("src")
        if url:
            out.append(url)
    return out


async def _pixabay(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://pixabay.com/api/", params={
        "key": key, "q": query[:100], "image_type": "all", "safesearch": "true", "per_page": 5,
    })
    r.raise_for_status()
    return [h.get("webformatURL") for h in r.json().get("hits", []) if h.get("webformatURL")]


async def _unsplash(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://api.unsplash.com/search/photos", params={"query": query, "per_page": 3},
                         headers={"Authorization": f"Client-ID {key}", "Accept-Version": "v1"})
    r.raise_for_status()
    return [p["urls"]["small"] for p in r.json().get("results", []) if p.get("urls")]


async def _pexels(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://api.pexels.com/v1/search", params={"query": query, "per_page": 3},
                         headers={"Authorization": key})
    r.raise_for_status()
    return [p["src"]["medium"] for p in r.json().get("photos", [])]


async def _serper(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.post("https://google.serper.dev/images", json={"q": query, "num": 10},
                          headers={"X-API-KEY": key, "Content-Type": "application/json"})
    r.raise_for_status()
    out = []
    for x in r.json().get("images", [])[:5]:
        out += [u for u in (x.get("imageUrl"), x.get("thumbnailUrl")) if u]
    return out


async def _serpapi(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://serpapi.com/search.json",
                         params={"engine": "google_images", "q": query, "api_key": key, "safe": "active"})
    r.raise_for_status()
    out = []
    for x in r.json().get("images_results", [])[:5]:
        out += [u for u in (x.get("original"), x.get("thumbnail")) if u]
    return out


async def _openverse(client: httpx.AsyncClient, query: str) -> list[str]:
    r = await client.get("https://api.openverse.org/v1/images/",
                         params={"q": query, "page_size": 5, "mature": "false"})
    r.raise_for_status()
    return [x.get("thumbnail") or x.get("url") for x in r.json().get("results", []) if x.get("thumbnail") or x.get("url")]


async def _wikimedia(client: httpx.AsyncClient, query: str) -> list[str]:
    r = await client.get("https://commons.wikimedia.org/w/api.php", params={
        "action": "query", "format": "json", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 5, "prop": "imageinfo", "iiprop": "url", "iiurlwidth": MAX_SIDE,
    })
    r.raise_for_status()
    pages = sorted(r.json().get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 99))
    return [p["imageinfo"][0].get("thumburl") or p["imageinfo"][0]["url"] for p in pages if p.get("imageinfo")]


# id: (label, search function, environment variable for a server-side key or None)
PROVIDERS: dict[str, tuple[str, object, str | None]] = {
    "serper": ("Serper (Google Images)", _serper, "SERPER_API_KEY"),
    "serpapi": ("SerpApi (Google Images)", _serpapi, "SERPAPI_API_KEY"),
    "brave": ("Brave image search", _brave, "BRAVE_API_KEY"),
    "pixabay": ("Pixabay", _pixabay, "PIXABAY_API_KEY"),
    "unsplash": ("Unsplash", _unsplash, "UNSPLASH_ACCESS_KEY"),
    "pexels": ("Pexels", _pexels, "PEXELS_API_KEY"),
    "openverse": ("Openverse", _openverse, None),
    "wikimedia": ("Wikimedia Commons", _wikimedia, None),
}


def provider_info() -> list[dict]:
    return [{"id": pid, "label": label, "needs_key": env is not None,
             "server_key": bool(env and os.environ.get(env))}
            for pid, (label, _, env) in PROVIDERS.items()]


def resolve(sources: list[dict] | None) -> list[tuple[str, object, str | None]]:
    """[(label, fn, key)] in the order to try. sources: [{"id", "key"}] from the app."""
    if sources is None:
        sources = [{"id": pid} for pid, (_, _, env) in PROVIDERS.items() if env is None or os.environ.get(env)]
    out = []
    for src in sources:
        pid = src.get("id")
        if pid not in PROVIDERS:
            continue
        label, fn, env = PROVIDERS[pid]
        key = (src.get("key") or "").strip() or (os.environ.get(env) if env else None)
        if env and not key:
            continue
        out.append((label, fn, key))
    return out


async def search_one(client: httpx.AsyncClient, pid: str, key: str | None, query: str) -> list[str]:
    label, fn, env = PROVIDERS[pid]
    key = (key or "").strip() or (os.environ.get(env) if env else None)
    if env and not key:
        raise ValueError("no key")
    return await (fn(client, query, key) if env else fn(client, query))


async def fetch_image(client: httpx.AsyncClient, query: str, sources: list[dict] | None = None
                      ) -> tuple[bytes | None, str | None, str | None]:
    """Return (jpeg bytes, provider label, error)."""
    if not query:
        return None, None, "no image search term"
    errors = []
    chain = resolve(sources)
    if not chain:
        return None, None, "no image source enabled"
    for name, search, key in chain:
        try:
            urls = await (search(client, query, key) if key else search(client, query))
        except httpx.HTTPStatusError as e:
            errors.append(f"{name}: HTTP {e.response.status_code}")
            continue
        except Exception as e:  # provider down, timeout
            errors.append(f"{name}: {type(e).__name__}")
            continue
        for url in urls[:6]:
            try:
                r = await client.get(url, follow_redirects=True)
                r.raise_for_status()
                jpg = _to_jpeg(r.content)
                if jpg:
                    return jpg, name, None
            except Exception:
                continue
        errors.append(f"{name}: no usable result")
    return None, None, "; ".join(errors)
