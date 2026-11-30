"""Pronunciation audio.

- Microsoft neural voices through edge-tts (free, unofficial). Microsoft
  answers bursts or some datacenter IPs with HTTP 403, so requests are retried
  with backoff and the caller limits how many run at once.
- Google Translate's voice through gTTS (free, unofficial, has Cantonese).
- Google Cloud Text-to-Speech with the user's own API key.
"""
from __future__ import annotations

import asyncio
import base64
import io
import re
import time

import httpx

EDGE_LOCALE = {"yue-HK": "zh-HK", "cmn-CN": "zh-CN", "cmn-TW": "zh-TW"}
SAMPLE_TEXT = {"yue-HK": "你好，今日天氣幾好。", "cmn-CN": "你好，今天天气很好。", "cmn-TW": "你好，今天天氣很好。"}

_voice_cache: dict = {"at": 0.0, "voices": []}


async def edge_voices(lang: str) -> list[dict]:
    import edge_tts
    if time.time() - _voice_cache["at"] > 3600 or not _voice_cache["voices"]:
        _voice_cache["voices"] = await edge_tts.list_voices()
        _voice_cache["at"] = time.time()
    locale = EDGE_LOCALE.get(lang, "zh-HK")
    out = []
    for v in _voice_cache["voices"]:
        if v.get("Locale") != locale:
            continue
        short = v["ShortName"]                      # zh-HK-HiuGaaiNeural
        name = re.sub(r"Neural$", "", short.split("-")[-1])
        out.append({"id": short, "name": name, "gender": v.get("Gender", "")})
    return out


async def _edge_once(text: str, voice: str) -> bytes:
    import edge_tts
    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice).stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
    if not audio:
        raise RuntimeError("edge-tts returned no audio")
    return bytes(audio)


async def edge_speak(text: str, voice: str, attempts: int = 3) -> bytes:
    delay = 1.5
    for i in range(attempts):
        try:
            return await asyncio.wait_for(_edge_once(text, voice), timeout=30)
        except Exception:
            if i == attempts - 1:
                raise
            await asyncio.sleep(delay)
            delay *= 2.5


GTTS_LANG = {"yue-HK": "yue", "cmn-CN": "zh-CN", "cmn-TW": "zh-TW"}


def _gtts_once(text: str, lang: str) -> bytes:
    from gtts import gTTS
    buf = io.BytesIO()
    gTTS(text=text, lang=GTTS_LANG.get(lang, "yue")).write_to_fp(buf)
    data = buf.getvalue()
    if not data:
        raise RuntimeError("gTTS returned no audio")
    return data


async def gtranslate_speak(text: str, lang: str) -> bytes:
    for i in range(2):
        try:
            return await asyncio.to_thread(_gtts_once, text, lang)
        except Exception:
            if i == 1:
                raise
            await asyncio.sleep(2)


async def google_voices(client: httpx.AsyncClient, key: str, lang: str) -> list[str]:
    r = await client.get("https://texttospeech.googleapis.com/v1/voices",
                         params={"languageCode": lang, "key": key})
    r.raise_for_status()
    return sorted(v["name"] for v in r.json().get("voices", []) if lang in v.get("languageCodes", []))


async def google_speak(client: httpx.AsyncClient, text: str, key: str, lang: str, voice: str) -> bytes:
    r = await client.post("https://texttospeech.googleapis.com/v1/text:synthesize", params={"key": key}, json={
        "input": {"text": text},
        "voice": {"languageCode": lang, "name": voice},
        "audioConfig": {"audioEncoding": "MP3"},
    })
    r.raise_for_status()
    return base64.b64decode(r.json()["audioContent"])


def default_edge_voice(lang: str) -> str:
    return {"yue-HK": "zh-HK-HiuGaaiNeural", "cmn-CN": "zh-CN-XiaoxiaoNeural",
            "cmn-TW": "zh-TW-HsiaoChenNeural"}.get(lang, "zh-HK-HiuGaaiNeural")
