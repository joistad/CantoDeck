"""Build the .apkg with the "Stroke-Order Cards (animated, two-way)" note type.

The model ID, field order, templates and CSS are copied from the newest copy
of that note type in Jon's collection, so imports land in the existing note
type instead of creating yet another "Stroke-Order Cards ...+" duplicate.
"""
from __future__ import annotations

import hashlib
import html
import random
import re
from pathlib import Path

import genanki

TEMPLATES = Path(__file__).resolve().parent / "templates"
MODEL_ID = 1739553727
MODEL_NAME = "Stroke-Order Cards (animated, two-way)"
FIELDS = ["Expression", "Jyutping", "Reading", "Audio", "Image", "StrokeOrder"]


def _t(name: str) -> str:
    return (TEMPLATES / name).read_text(encoding="utf-8")


MODEL = genanki.Model(
    MODEL_ID,
    MODEL_NAME,
    fields=[{"name": f} for f in FIELDS],
    templates=[
        {"name": "Picture → Word", "qfmt": _t("card1_front.html"), "afmt": _t("card1_back.html")},
        {"name": "Characters → Everything", "qfmt": _t("card2_front.html"), "afmt": _t("card2_back.html")},
    ],
    css=_t("style.css"),
)


class _Card(genanki.Card):
    """A card with its own new-queue position (genanki gives both cards of a
    note the same one)."""

    def __init__(self, ord_, due):
        super().__init__(ord_)
        self.own_due = due

    def write_to_db(self, cursor, timestamp, deck_id, note_id, id_gen, due=0):
        return super().write_to_db(cursor, timestamp, deck_id, note_id, id_gen, self.own_due)


class _Note(genanki.Note):
    _my_cards: list = []

    @property
    def cards(self):
        return self._my_cards

    @cards.setter
    def cards(self, val):
        self._my_cards = val

    @property
    def guid(self):
        return genanki.guid_for("strokedeck", self.fields[0])  # legacy salt: keep, or re-imports duplicate notes

    @guid.setter
    def guid(self, val):
        pass


def deck_id_for(name: str) -> int:
    return int(hashlib.sha1(name.encode()).hexdigest()[:8], 16) | (1 << 30)


def safe_filename(name: str) -> str:
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", name).strip() or "CantoDeck"
    return name[:80]


def media_name(kind: str, word: str, ext: str) -> str:
    stem = re.sub(r'[\\/:*?"<>|\s]', "", word)[:20] or "x"
    digest = hashlib.sha1(word.encode()).hexdigest()[:6]
    return f"cantodeck_{kind}_{stem}_{digest}.{ext}"


def _merge(a: list, b: list) -> list:
    """Interleave two lists as evenly as possible (a b a b ..., spreading any surplus)."""
    out, i, j = [], 0, 0
    first_a = random.random() < 0.5
    while i < len(a) or j < len(b):
        # take from whichever list is further behind its share
        need_a = (i + 1) / (len(a) + 1) if a else 2
        need_b = (j + 1) / (len(b) + 1) if b else 2
        if i < len(a) and (need_a < need_b or (need_a == need_b and first_a)):
            out.append(a[i]); i += 1
        elif j < len(b):
            out.append(b[j]); j += 1
        else:
            out.append(a[i]); i += 1
    return out


def plan_new_queue(has_picture_card: list[bool]) -> dict[tuple[int, int], int]:
    """New-card positions for every (note index, card ord).

    Anki collects each day's new cards in position order, so the positions
    decide what a day's batch contains:
    - the two card types alternate throughout, so every batch is balanced;
    - words are split into groups A and B. The first half of the queue holds
      A's picture cards and B's character cards, the second half the reverse,
      in the same word order, so each word's two cards sit about half the deck
      apart instead of side by side;
    - within blocks of four the order is random, so there is no fixed rhythm.
    """
    words = list(range(len(has_picture_card)))
    random.shuffle(words)
    a, b = words[: (len(words) + 1) // 2], words[(len(words) + 1) // 2:]
    pic = lambda ws: [(w, 0) for w in ws if has_picture_card[w]]
    chars = lambda ws: [(w, 1) for w in ws]
    order = []
    for half in (_merge(pic(a), chars(b)), _merge(chars(a), pic(b))):
        # shuffle inside blocks of four: still balanced, but no fixed P-C-P-C rhythm
        for k in range(0, len(half), 4):
            block = half[k:k + 4]
            random.shuffle(block)
            order += block
    return {card: pos for pos, card in enumerate(order)}


def build(deck_name: str, notes: list[dict], out_path: Path, media_files: list[str]) -> dict:
    """notes: dicts with word, jyutping, meaning, audio (filename|None),
    image (filename|None), svg. Returns stats."""
    deck = genanki.Deck(deck_id_for(deck_name), deck_name)

    positions = plan_new_queue([bool(n.get("image") or n["meaning"]) for n in notes])

    for i, n in enumerate(notes):
        reading = n["jyutping"].strip()
        if reading and not reading.startswith("["):
            reading = f"[{reading}]"
        meaning = html.escape(n["meaning"] or "")
        image = f'<img src="{n["image"]}"><br>{meaning}' if n.get("image") else meaning
        fields = [
            html.escape(n["word"]),
            html.escape(reading),
            meaning,
            f'[sound:{n["audio"]}]' if n.get("audio") else "",
            image,
            n["svg"],
        ]
        note = _Note(model=MODEL, fields=fields)
        cards = [_Card(1, positions[(i, 1)])]
        if image:  # "Picture → Word" front would be blank without a picture or meaning
            cards.insert(0, _Card(0, positions[(i, 0)]))
        note.cards = cards
        deck.add_note(note)

    pkg = genanki.Package(deck)
    pkg.media_files = media_files
    pkg.write_to_file(str(out_path))
    return {"notes": len(notes), "cards": sum(2 if (n.get("image") or n["meaning"]) else 1 for n in notes)}
