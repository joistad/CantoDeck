"""Readings, meanings and image search terms for a word list.

- Meanings: CC-CEDICT (bundled with pycccedict), plus CC-Canto if its file is
  present in data/ (Cantonese-only words such as 冇, 睇, 鍾意).
- Cantonese readings: CC-Canto when it has the word, otherwise ToJyutping on
  the traditional form (so 房价 reads fong4 gaa3, not gaai3).
- Mandarin readings: pypinyin with tone marks.
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

CJK = re.compile(r"[㐀-鿿豈-﫿]")
SKIP_DEF = re.compile(
    r"^(CL:|variant of|old variant|archaic variant|see |see also|abbr\. for|also written|"
    r"Taiwan pr\.|also pr\.|used in |(?:Japanese|Korean) variant|erhua variant)",
    re.I,
)


@lru_cache(maxsize=1)
def _s2t():
    import opencc
    return opencc.OpenCC("s2hk")


def to_traditional(text: str) -> str:
    return _s2t().convert(text)


POS = r"(?:noun|verb|adverb|adjective|adj\.?|pronoun|particle|measure word|classifier|interjection|conjunction|preposition|phrase|idiom|expression)"


def _clean_def(d: str) -> str:
    d = re.sub(rf"\(\s*{POS}\s*\)\s*", "", d, flags=re.I)  # CC-Canto "(verb) to rain"
    d = re.sub(r"(?:^|(?<=; ))\d+\.\s*", "", d)          # "1. no; 2. nothing"
    d = re.sub(r"\[[a-zA-Z0-9: ,]+\]", "", d)          # pinyin refs like 把[ba3]
    d = re.sub(r"\b[㐀-鿿]+\|([㐀-鿿]+)", r"\1", d)  # 筆|笔 -> 笔
    return re.sub(r"\s+", " ", d).strip(" ;,")


LEXICON_DB = DATA_DIR / "lexicon.sqlite"
_local = threading.local()


def build_lexicon_db(path: Path = LEXICON_DB) -> None:
    """CC-CEDICT (+ CC-Canto and Cantonese readings when present) -> SQLite."""
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE entries (head TEXT, trad TEXT, simp TEXT, pinyin TEXT, jyutping TEXT, defs TEXT, canto INT, ord INT)")
    db.execute("CREATE TABLE readings (head TEXT PRIMARY KEY, jyutping TEXT) WITHOUT ROWID")
    rows, n = [], 0

    def add(trad, simp, pinyin, jyut, defs, canto):
        nonlocal n
        n += 1
        for head in {trad, simp}:
            rows.append((head, trad, simp, pinyin, jyut, json.dumps(defs, ensure_ascii=False), canto, n))

    line_re = re.compile(r"^(\S+) (\S+) \[([^\]]*)\] \{([^}]*)\} /(.*)/\s*$")
    for f in sorted(DATA_DIR.glob("cccanto*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = line_re.match(line)
            if m:
                add(m[1], m[2], m[3], m[4], [x for x in m[5].split("/") if x], 1)
    from pycccedict.cccedict import CcCedict
    for e in CcCedict().get_entries():
        add(e["traditional"], e["simplified"], e["pinyin"], None, e["definitions"], 0)
    db.executemany("INSERT INTO entries VALUES (?,?,?,?,?,?,?,?)", rows)
    db.execute("CREATE INDEX entries_head ON entries(head)")

    read_re = re.compile(r"^(\S+) (\S+) \[[^\]]*\] \{([^}]*)\}")
    for f in sorted(DATA_DIR.glob("cccedict-canto-readings*.txt")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = read_re.match(line)
            if m:
                db.executemany("INSERT OR IGNORE INTO readings VALUES (?,?)", [(m[1], m[3]), (m[2], m[3])])
    db.commit()
    db.close()
    tmp.replace(path)


def _db() -> sqlite3.Connection:
    if not hasattr(_local, "db"):
        with _build_lock:
            if not LEXICON_DB.exists():
                build_lexicon_db()
        _local.db = sqlite3.connect(f"file:{LEXICON_DB}?mode=ro", uri=True)
    return _local.db


_build_lock = threading.Lock()


def _entries(head: str) -> list[dict]:
    cur = _db().execute("SELECT trad, simp, pinyin, jyutping, defs, canto FROM entries WHERE head = ? ORDER BY ord", (head,))
    return [{"traditional": t, "simplified": s_, "pinyin": p, "jyutping": j, "definitions": json.loads(d), "canto": bool(c)}
            for t, s_, p, j, d, c in cur.fetchall()]


def _reading(head: str) -> str | None:
    row = _db().execute("SELECT jyutping FROM readings WHERE head = ?", (head,)).fetchone()
    return row[0] if row else None


def _useful(entry: dict) -> list[str]:
    defs = [_clean_def(d) for d in entry["definitions"]]
    return [d for d in defs if d and not SKIP_DEF.match(d)]


def _best_entry(word: str, cantonese: bool) -> dict | None:
    entries = _entries(word)
    if not cantonese:
        entries = [e for e in entries if not e["canto"]] or entries
    if not entries:
        return None

    def score(e):
        useful = _useful(e)
        proper = e["pinyin"][:1].isupper()          # surnames / place names
        surname_only = all(d.lower().startswith("surname") for d in useful) if useful else True
        return (
            not useful,
            surname_only,
            proper,
            not (cantonese and e["canto"]),
        )

    return sorted(entries, key=score)[0]


def meaning_for(word: str, cantonese: bool) -> str:
    e = _best_entry(word, cantonese)
    if e:
        defs = _useful(e) or [_clean_def(d) for d in e["definitions"]]
        return "; ".join(defs[:3])
    # Not a dictionary headword: greedy longest-match segmentation. Only trust it
    # when every piece is a multi-character word (银行+贷款 -> "bank loan");
    # single-character pieces give nonsense, so leave the meaning blank instead.
    parts, i = [], 0
    while i < len(word):
        for j in range(min(len(word), i + 6), i, -1):
            seg = word[i:j]
            # plain CC-CEDICT senses read better when glued together
            e = _best_entry(seg, False) if CJK.search(seg) else None
            if e and (_useful(e) or j == i + 1):
                if j == i + 1:
                    return ""
                d = (_useful(e) or [""])[0]
                parts.append(re.sub(r"^(to|a|an|the) ", "", d))
                i = j
                break
        else:
            i += 1
    return " ".join(p for p in parts if p)


def image_query_for(meaning: str) -> str:
    first = re.split(r"[;/]", meaning)[0]
    first = re.sub(r"\([^)]*\)", "", first)
    first = re.sub(r"^(to|a|an|the) ", "", first.strip(), flags=re.I)
    return re.sub(r"\s+", " ", first).strip()


def jyutping(word: str) -> tuple[str, list[str]]:
    trad = to_traditional(word)
    e = _best_entry(word, True) or _best_entry(trad, True)
    chars = [c for c in word if not c.isspace()]
    for cand in ((e or {}).get("jyutping"), _reading(word), _reading(trad)):
        if cand:
            syl = cand.split()
            if len(syl) == len(chars):
                return " ".join(syl), syl
    import ToJyutping
    pairs = ToJyutping.get_jyutping_list(trad)
    per = []
    for ch in chars:
        # walk pairs in step with the original characters
        if pairs:
            _, j = pairs.pop(0)
            per.append((j or "").split()[0] if j else "")
        else:
            per.append("")
    return " ".join(p for p in per if p), per


def pinyin(word: str) -> tuple[str, list[str]]:
    from pypinyin import Style, pinyin as py
    per = [x[0] if CJK.match(c) else "" for c, x in zip(word, py(word, style=Style.TONE, errors=lambda s: [""] * len(s)))]
    return " ".join(p for p in per if p), per


def parse_words(text: str) -> list[tuple[str, str | None]]:
    out, seen = [], set()
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if "|" in line:
            word, meaning = line.split("|", 1)
            items = [(word.strip(), meaning.strip() or None)]
        else:
            items = [(w.strip(), None) for w in re.split(r"[,，、]", line)]
        for w, m in items:
            if w and w not in seen:
                seen.add(w)
                out.append((w, m))
    return out


def lookup_rows(text: str, lang: str = "yue-HK") -> list[dict]:
    cantonese = lang.startswith("yue")
    rows = []
    for word, override in parse_words(text):
        if not CJK.search(word):
            rows.append({"word": word, "jyutping": "", "meaning": override or "", "image_query": "",
                         "per_char_jyut": [], "ok": False})
            continue
        reading, per = jyutping(word) if cantonese else pinyin(word)
        meaning = override or meaning_for(word, cantonese) or meaning_for(to_traditional(word), cantonese)
        rows.append({
            "word": word,
            "jyutping": reading,
            "meaning": meaning,
            "image_query": image_query_for(meaning),
            "per_char_jyut": per,
            "ok": True,
        })
    return rows
