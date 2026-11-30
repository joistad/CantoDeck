"""One picture per word, shrunk to a JPEG that fits the card.

Providers, tried in this order. Keyed ones are used only when their key is set,
either as an environment variable on the server or (Pixabay only) typed into
the app's image key field:

  BRAVE_API_KEY        Brave Search images: web image search, closest to
                       Google Images, best for abstract words (worry, bid...)
  PIXABAY_API_KEY      Pixabay: free key, photos + clean illustrations
  UNSPLASH_ACCESS_KEY  Unsplash: free key, polished photos, 50 searches/hour
  (no key)             Openverse, then Wikimedia Commons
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


def providers_for(pixabay_key: str | None = None) -> list[tuple[str, object, str | None]]:
    env = os.environ.get
    out = []
    if env("BRAVE_API_KEY"):
        out.append(("Brave", _brave, env("BRAVE_API_KEY")))
    pk = (pixabay_key or "").strip() or env("PIXABAY_API_KEY")
    if pk:
        out.append(("Pixabay", _pixabay, pk))
    if env("UNSPLASH_ACCESS_KEY"):
        out.append(("Unsplash", _unsplash, env("UNSPLASH_ACCESS_KEY")))
    out.append(("Openverse", _openverse, None))
    out.append(("Wikimedia", _wikimedia, None))
    return out


async def fetch_image(client: httpx.AsyncClient, query: str, pixabay_key: str | None = None
                      ) -> tuple[bytes | None, str | None, str | None]:
    """Return (jpeg bytes, provider name, error)."""
    if not query:
        return None, None, "no image search term"
    errors = []
    for name, search, key in providers_for(pixabay_key):
        try:
            urls = await (search(client, query, key) if key else search(client, query))
        except httpx.HTTPStatusError as e:
            errors.append(f"{name}: HTTP {e.response.status_code}")
            continue
        except Exception as e:  # provider down, timeout
            errors.append(f"{name}: {type(e).__name__}")
            continue
        for url in urls[:4]:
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
