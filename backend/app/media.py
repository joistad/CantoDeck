"""One picture per word: Pexels (if a key is given), then Openverse, then
Wikimedia Commons. Images are shrunk to a JPEG that fits the card."""
from __future__ import annotations

import io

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


async def _pexels(client: httpx.AsyncClient, query: str, key: str) -> list[str]:
    r = await client.get("https://api.pexels.com/v1/search", params={"query": query, "per_page": 3},
                         headers={"Authorization": key})
    r.raise_for_status()
    return [p["src"]["medium"] for p in r.json().get("photos", [])]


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


async def fetch_image(client: httpx.AsyncClient, query: str, pexels_key: str | None) -> tuple[bytes | None, str | None, str | None]:
    """Return (jpeg bytes, source name, error)."""
    if not query:
        return None, None, "no image search term"
    providers = []
    if pexels_key:
        providers.append(("Pexels", lambda: _pexels(client, query, pexels_key)))
    providers += [("Openverse", lambda: _openverse(client, query)), ("Wikimedia", lambda: _wikimedia(client, query))]
    errors = []
    for name, search in providers:
        try:
            urls = await search()
        except Exception as e:  # provider down, rate limited, bad key
            errors.append(f"{name}: {type(e).__name__}")
            continue
        for url in urls[:3]:
            try:
                r = await client.get(url, follow_redirects=True)
                r.raise_for_status()
                jpg = _to_jpeg(r.content)
                if jpg:
                    return jpg, name, None
            except Exception:
                continue
    return None, None, "; ".join(errors) or "no results"
