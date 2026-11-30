"""Live checks against the real services, run by .github/workflows/smoke-test.yml.

Writes results/summary.md, results/report.json, results/deck.apkg and a few
audio/image samples. Exit code is always 0: the report is the result.
"""
from __future__ import annotations

import asyncio
import json
import os
import platform
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT = Path(os.environ.get("RESULTS_DIR", ROOT.parent / "results"))
(OUT / "samples").mkdir(parents=True, exist_ok=True)

from app import lexicon, media, tts  # noqa: E402

WORDS = ("房价 银行贷款 雨傘 鎖匙 担心 二手楼 伤心 投标 中介 咖啡 香蕉 蘋果 圖書館 學校 辦公室 "
         "身份證 浴室 廁所 廚房 窗台 鍾意 冇 睇 食飯 飲茶 返工 放假 落雨 唔該 多謝").split()
report: dict = {"python": sys.version.split()[0], "platform": platform.platform()}
lines: list[str] = ["# CantoDeck: live service check", ""]


def section(title):
    lines.extend(["", f"## {title}", ""])


def err(e):
    return f"{type(e).__name__}: {str(e)[:120]}"


async def edge_tests():
    section("Microsoft voices (edge-tts)")
    r = report["edge"] = {}
    try:
        for lang in ("yue-HK", "cmn-CN", "cmn-TW"):
            v = await tts.edge_voices(lang)
            r[f"voices_{lang}"] = [x["id"] for x in v]
            lines.append(f"- Voices {lang}: {len(v)} ({', '.join(x['name'] for x in v)})")
    except Exception as e:
        r["voices_error"] = err(e)
        lines.append(f"- Voice list FAILED: {err(e)}")

    # every Cantonese voice once, no retries
    for vid in r.get("voices_yue-HK", []) or ["zh-HK-HiuGaaiNeural"]:
        t = time.time()
        try:
            a = await tts._edge_once("你好", vid)
            (OUT / "samples" / f"edge_{vid}.mp3").write_bytes(a)
            lines.append(f"- {vid}: OK, {len(a)} bytes, {time.time()-t:.1f}s")
        except Exception as e:
            lines.append(f"- {vid}: FAILED {err(e)}")

    # 30 words one after another, single attempt each
    ok, fails, t = 0, [], time.time()
    for w in WORDS:
        try:
            await tts._edge_once(w, "zh-HK-HiuGaaiNeural")
            ok += 1
        except Exception as e:
            fails.append(f"{w}: {err(e)}")
    r["sequential"] = {"ok": ok, "total": len(WORDS), "seconds": round(time.time() - t, 1), "fails": fails}
    lines.append(f"- Sequential, no retry: {ok}/{len(WORDS)} OK in {time.time()-t:.0f}s")
    lines.extend(f"  - {f}" for f in fails[:10])

    # burst: 30 words, 8 at once, single attempt (stress)
    sem = asyncio.Semaphore(8)

    async def one(w):
        async with sem:
            try:
                await tts._edge_once(w, "zh-HK-WanLungNeural")
                return None
            except Exception as e:
                return f"{w}: {err(e)}"

    t = time.time()
    res = await asyncio.gather(*(one(w) for w in WORDS))
    fails = [x for x in res if x]
    r["burst8"] = {"ok": len(WORDS) - len(fails), "total": len(WORDS), "seconds": round(time.time() - t, 1), "fails": fails}
    lines.append(f"- Burst of 8 at once, no retry: {len(WORDS)-len(fails)}/{len(WORDS)} OK in {time.time()-t:.0f}s")
    lines.extend(f"  - {f}" for f in fails[:10])


DEMO = {"umbrella": "雨傘", "coffee": "咖啡", "banana": "香蕉", "apple": "蘋果", "library": "圖書館"}


async def demo_clips():
    """Clips for the front page card preview (assets/demo/)."""
    section("Demo clips for the front page")
    for name, word in DEMO.items():
        try:
            a = await tts.edge_speak(word, "zh-HK-HiuGaaiNeural")
            (OUT / "samples" / f"demo_{name}.mp3").write_bytes(a)
            lines.append(f"- {word}: OK")
        except Exception as e:
            lines.append(f"- {word}: FAILED {err(e)}")


async def gtts_tests():
    section("Google Translate voice (gTTS, fallback)")
    ok = 0
    for w in WORDS[:6]:
        try:
            a = await tts.gtranslate_speak(w, "yue-HK")
            ok += 1
            if ok == 1:
                (OUT / "samples" / "gtts_yue.mp3").write_bytes(a)
        except Exception as e:
            lines.append(f"- {w}: FAILED {err(e)}")
    report["gtts_ok"] = ok
    lines.append(f"- Cantonese: {ok}/6 OK")


async def image_tests():
    section("Images")
    import httpx
    queries = ["umbrella", "house price", "key", "banana", "library", "worried", "bank loan", "kitchen"]
    report["images"] = {}
    async with httpx.AsyncClient(timeout=20, headers={"User-Agent": media.UA}) as c:
        for name, fn, key in media.resolve(None):
            hits = 0
            for q in queries:
                try:
                    urls = await (fn(c, q, key) if key else fn(c, q))
                    hits += bool(urls)
                except Exception as e:
                    lines.append(f"- {name} '{q}': FAILED {err(e)}")
            report["images"][name] = hits
            lines.append(f"- {name}: results for {hits}/{len(queries)} queries")
        for q in queries[:4]:
            jpg, src, e = await media.fetch_image(c, q)
            if jpg:
                (OUT / "samples" / f"img_{q.replace(' ', '_')}_{src}.jpg").write_bytes(jpg)
            lines.append(f"- fetch_image('{q}'): {src or 'none'} {e or ''}")


def dictionary_tests():
    section("Dictionary")
    files = sorted(p.name for p in (ROOT / "data").glob("cc*.txt"))
    lines.append(f"- CC-Canto files: {', '.join(files) or 'MISSING'}")
    for r in lexicon.lookup_rows("鍾意\n冇\n睇\n二手楼\n房价"):
        lines.append(f"- {r['word']} [{r['jyutping']}] {r['meaning'] or '(blank)'}")
    report["cccanto"] = files


def end_to_end():
    section("Full deck through the API")
    from fastapi.testclient import TestClient
    from app.main import app
    c = TestClient(app)
    rows = c.post("/port/8000/api/preview", json={"words": "\n".join(WORDS)}).json()["rows"]
    body = {"deck_name": "Smoke test", "tts_lang": "yue-HK", "tts_provider": "edge",
            "edge_voice": "zh-HK-HiuGaaiNeural", "fetch_images": True, "fetch_audio": True,
            "words": [{k: r[k] for k in ("word", "jyutping", "meaning", "image_query", "per_char_jyut")}
                      for r in rows if r["ok"]]}
    t = time.time()
    res = c.post("/api/generate", json=body).json()
    report["generate"] = {k: v for k, v in res.items() if k != "token"}
    lines.append(f"- {len(body['words'])} words in {time.time()-t:.0f}s: notes {res.get('notes')}, cards {res.get('cards')}, "
                 f"media {res.get('media')}, audio {res.get('audio_sources')}, {res.get('size_bytes', 0)/1e6:.1f} MB")
    for w in res.get("warnings", []):
        lines.append(f"  - {w}")
    if res.get("ok"):
        apkg = c.get(f"/api/download/{res['token']}")
        (OUT / "deck.apkg").write_bytes(apkg.content)


async def main():
    for step in (edge_tests, demo_clips, gtts_tests, image_tests):
        try:
            await step()
        except Exception:
            lines.append(f"- {step.__name__} crashed:\n```\n{traceback.format_exc()[-800:]}\n```")
    for step in (dictionary_tests, end_to_end):
        try:
            step()
        except Exception:
            lines.append(f"- {step.__name__} crashed:\n```\n{traceback.format_exc()[-800:]}\n```")
    lines.insert(1, f"Run on {report['platform']}, Python {report['python']}, {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}")
    (OUT / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(main())
