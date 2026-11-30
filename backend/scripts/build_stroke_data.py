"""Build backend/data/strokes.sqlite from AnimCJK + makemeahanzi.

Sources (download into a folder and pass it as argv[1]):
  https://raw.githubusercontent.com/parsimonhi/animCJK/master/graphicsZhHant.txt
  https://raw.githubusercontent.com/parsimonhi/animCJK/master/graphicsZhHans.txt
  https://raw.githubusercontent.com/skishore/makemeahanzi/master/graphics.txt  (saved as mmah_graphics.txt)

All three use y-up coordinates (y' = 900 - y). The output stores paths and
medians already flipped to SVG space, one zlib-compressed JSON row per
(source, character), so the server reads only the characters it needs:
  strokes(src TEXT, char TEXT, data BLOB)   src in hant | hans | mmah
"""
import json, re, sqlite3, sys, zlib
from pathlib import Path

NUM = re.compile(r"-?\d+(?:\.\d+)?")

def flip_path(d: str) -> str:
    # Paths are absolute M/L/Q/C/Z commands with x,y pairs; flip every y.
    out, xy = [], 0
    for tok in re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d):
        if tok.isalpha():
            out.append(tok)
            continue
        v = float(tok)
        if xy % 2 == 1:
            v = 900 - v
        xy += 1
        out.append(str(int(round(v))))
    # "M386 207C447 189 ..." style: letter glued to first number, spaces elsewhere
    s = ""
    for t in out:
        if t.isalpha():
            s += t
        else:
            s += (t if (s and s[-1].isalpha()) else " " + t)
    return s.strip()

def load(path: Path):
    data = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            e = json.loads(line)
            strokes = [flip_path(p) for p in e["strokes"]]
            medians = [[[int(x), int(900 - y)] for x, y in m] for m in e["medians"]]
            data[e["character"]] = [strokes, medians]
    return data

def main():
    src = Path(sys.argv[1])
    out = Path(__file__).resolve().parent.parent / "data" / "strokes.sqlite"
    hant = load(src / "graphicsZhHant.txt")
    hans = load(src / "graphicsZhHans.txt")
    mmah = load(src / "mmah_graphics.txt")
    # Drop makemeahanzi entries that AnimCJK already covers, to keep the file small.
    mmah = {k: v for k, v in mmah.items() if k not in hant and k not in hans}
    out.unlink(missing_ok=True)
    db = sqlite3.connect(out)
    db.execute("CREATE TABLE strokes (src TEXT, char TEXT, data BLOB, PRIMARY KEY (src, char)) WITHOUT ROWID")
    for src, table in (("hant", hant), ("hans", hans), ("mmah", mmah)):
        db.executemany("INSERT INTO strokes VALUES (?,?,?)", [
            (src, ch, zlib.compress(json.dumps(v, separators=(",", ":")).encode(), 9)) for ch, v in table.items()
        ])
    db.commit()
    db.execute("VACUUM")
    db.close()
    print(f"hant={len(hant)} hans={len(hans)} mmah-only={len(mmah)} -> {out} ({out.stat().st_size/1e6:.1f} MB)")

if __name__ == "__main__":
    main()
