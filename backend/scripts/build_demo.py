"""Build assets/strokedeck-preview-data.js for the front page card preview,
using the same lexicon and stroke generator as real decks."""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import lexicon, strokes  # noqa: E402

WORDS = [("雨傘", "umbrella"), ("咖啡", "coffee"), ("香蕉", "banana"), ("蘋果", "apple")]
cards = []
for word, name in WORDS:
    row = lexicon.lookup_rows(word)[0]
    svg, missing = strokes.word_svgs(word, row["per_char_jyut"], True)
    assert not missing, (word, missing)
    cards.append({"word": word, "jyutping": row["jyutping"], "meaning": name,
                  "image": f"assets/demo/{name}.svg", "audio": f"assets/demo/demo_{name}.mp3", "svg": svg})
out = ROOT.parent / "assets" / "strokedeck-preview-data.js"
out.write_text("window.SD_DEMO=" + json.dumps(cards, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
print(out, out.stat().st_size, [(c["word"], c["jyutping"]) for c in cards])
