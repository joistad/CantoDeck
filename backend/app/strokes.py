"""Animated stroke-order SVGs, in the same format as the existing
"Stroke-Order Cards (animated, two-way)" notes.

Each character becomes one <svg> with the stroke outlines, the stroke
medians ("midribs") and one <animate> per stroke. All strokes share one
animation cycle; each stroke's dash pattern is offset so it draws in turn.
"""
from __future__ import annotations

import json
import math
import random
import sqlite3
import string
import threading
import zlib
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "strokes.sqlite"

PAUSE = 350          # dash units between strokes (and twice at the end)
HEIGHT = 105         # default rendered height; the card's +/- buttons rescale it


_local = threading.local()


def _db() -> sqlite3.Connection:
    if not hasattr(_local, "db"):
        _local.db = sqlite3.connect(f"file:{DATA_FILE}?mode=ro", uri=True)
    return _local.db


def lookup(char: str, prefer_traditional: bool) -> tuple[list[str], list[list[list[int]]]] | None:
    order = ("hant", "hans", "mmah") if prefer_traditional else ("hans", "hant", "mmah")
    rows = dict(_db().execute("SELECT src, data FROM strokes WHERE char = ?", (char,)).fetchall())
    for src in order:
        if src in rows:
            strokes, medians = json.loads(zlib.decompress(rows[src]))
            return strokes, medians
    return None


def _uid() -> str:
    return "".join(random.choices(string.ascii_letters + string.digits, k=6))


def _length(points: list[list[int]]) -> float:
    return sum(math.dist(a, b) for a, b in zip(points, points[1:]))


def char_svg(char: str, label: str = "", prefer_traditional: bool = True) -> str | None:
    found = lookup(char, prefer_traditional)
    if not found:
        return None
    strokes, medians = found
    u = _uid()
    n = len(strokes)
    lengths = [_length(m) for m in medians]
    total_f = sum(lengths) + (n + 1) * PAUSE        # dash offset the cycle runs from
    total = round(total_f)
    dur = math.floor((total + 100) / 2040 * 10) / 10  # matches the existing deck
    dur = max(dur, 0.3)

    defs = []
    for i, d in enumerate(strokes, 1):
        defs.append(f'<path id="stroke{i}_{u}" d="{d}"></path>')
    for i in range(1, n + 1):
        defs.append(f'<clipPath id="clip_stroke{i}_{u}"><use href="#stroke{i}_{u}"></use></clipPath>')
    for i, m in enumerate(medians, 1):
        pts = " ".join(f"{x} {y}" for x, y in m)
        defs.append(f'<polyline id="midrib{i}_{u}" fill="none" stroke-linecap="round" points="{pts}"></polyline>')

    body = []
    for i in range(1, n + 1):
        body.append(f'<use class="hz_{u}" href="#stroke{i}_{u}" fill="black"></use>')
    before = 0
    for i, L in enumerate(lengths, 1):
        dash = total - round(before)
        gap = round(L) + round(before)
        before += L + PAUSE
        body.append(
            f'<use href="#midrib{i}_{u}" stroke="black" clip-path="url(#clip_stroke{i}_{u})" '
            f'stroke-width="100" stroke-dasharray="{dash} {gap}">'
            f'<animate attributeName="stroke-dashoffset" from="{total}" to="0" dur="{dur}s" '
            f'repeatCount="indefinite" begin="chk_mouseover_{u}.mouseover" end="chk_mouseover_{u}.mouseout">'
            f"</animate></use>"
        )

    label = (label or "").replace("<", "").replace(">", "")
    s = "    "
    return (
        f'<svg version="1.1" viewBox="0 0 1024 1244" xmlns="http://www.w3.org/2000/svg" height="{HEIGHT}">'
        f"{s}<!-- {char} - {u} -->{s}<defs>{s}    "
        + f"{s}    ".join(defs)
        + f"{s}</defs>{s}<g id=\"drawing_{u}\">"
        f"{s}    <style>"
        f"{s}        #drawing_{u}:hover #grid_{u} {{ stroke: lightgray; }}"
        f"{s}        #drawing_{u}:hover #pron_{u} {{ fill: black; }}"
        f"{s}        #drawing_{u}:hover .hz_{u} {{ fill: lightgray; }}"
        f"{s}    </style>"
        f'{s}    <g id="grid_{u}" stroke="none" stroke-width="12" stroke-dasharray="20,8" fill="none">'
        f'{s}        <line x1="0" y1="0" x2="1024" y2="1024"></line>'
        f'{s}        <line x1="1024" y1="0" x2="0" y2="1024"></line>'
        f'{s}        <line x1="512" y1="0" x2="512" y2="1024"></line>'
        f'{s}        <line x1="0" y1="512" x2="1024" y2="512"></line>'
        f'{s}        <rect x="0" y="0" width="1024" height="1024"></rect>'
        f"{s}    </g>"
        f'{s}    <text id="pron_{u}" dominant-baseline="ideographic" x="512" y="1239" text-anchor="middle" '
        f'font-family="Arial" font-size="12em" fill="none"><!--PRONUNC_{u}-->{label}<!--PRONUNC_{u}--></text>'
        f"{s}    "
        + f"{s}    ".join(body)
        + f'{s}    <rect id="chk_mouseover_{u}" x="0" y="0" fill-opacity="0" width="1024" height="1244"></rect>'
        f"{s}</g></svg>"
    )


def word_svgs(word: str, per_char: list[str] | None, prefer_traditional: bool) -> tuple[str, list[str]]:
    """Return (concatenated SVGs, characters that had no stroke data)."""
    out, missing = [], []
    chars = [c for c in word if not c.isspace()]
    labels = list(per_char or [])
    for i, c in enumerate(chars):
        label = labels[i] if i < len(labels) else ""
        svg = char_svg(c, label, prefer_traditional)
        if svg:
            out.append(svg)
        elif "㐀" <= c <= "鿿" or "豈" <= c <= "﫿":
            missing.append(c)
    return "".join(out), missing
