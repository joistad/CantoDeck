# CantoDeck

**Turn a list of Chinese words into a ready-made Anki deck, with pronunciation, pictures and animated stroke order.**

**▶ [Open CantoDeck](https://cantodeck.onrender.com/)**. It's free, with no account and nothing to install.

![CantoDeck: type a word list on the left, preview the finished Anki cards on the right](docs/screenshot.png)

CantoDeck is made for learners of Cantonese, and it works for Mandarin too. You type the words you want to learn, and CantoDeck looks up how to pronounce them, what they mean, finds a picture and records the pronunciation. It then gives you a file you can import straight into [Anki](https://apps.ankiweb.net/), the free flashcard app.

## How to use it

1. **Type or paste your words**, one per line: 雨傘, 咖啡, 銀行貸款… Simplified and traditional characters both work.
2. **Click "Review entries."** CantoDeck fills in the reading (jyutping for Cantonese) and an English meaning for each word. Check them and fix anything that looks off. To set a meaning yourself, write it after a bar: `鎖匙 | key`.
3. **Click "Generate."** After a few seconds you get a download button.
4. **Open the downloaded file in Anki** (double-click it, or File → Import). Your new cards appear as a deck.

The first time you use CantoDeck after a while it can take up to a minute to respond, because the free server goes to sleep when nobody is using it. After that it's quick.

## What's on each card

Every word becomes **two cards**:

- **Picture → Word:** you see a picture and its meaning, and try to recall the Chinese word. The answer shows the characters, the reading and the pronunciation.
- **Characters → Everything:** you see only the characters and try to recall how they're said and what they mean.

The new cards are **shuffled in a balanced way**. Each day's new cards are a roughly even mix of the two kinds, and the two cards of the same word never come on the same day, so seeing one card doesn't give away the other.

**Tip:** by default, Anki shows each day's picture cards before its character cards. To have them mixed within the day as well, open the deck's options and set **Display order → New card sort order** to **"Order gathered"**.

Each character has an **animated stroke-order diagram**. Hover over it, or tap it on a phone, and it draws itself stroke by stroke in a practice grid, with the reading underneath. On the card you can also slow the animation down, make the characters bigger, and copy the word.

## Pronunciation and pictures

Open **"Voice & images"** to choose where audio and pictures come from.

**Pronunciation:** the recommended option is **Microsoft neural**. It's free, needs no setup, and sounds natural. It works in any browser. You can pick between three Cantonese voices and hear a sample first. If Microsoft is ever unavailable, CantoDeck falls back to Google Translate's voice automatically.

**Pictures:** CantoDeck tries the sources in the list from top to bottom and uses the first good picture it finds.

- **Recommended: Pixabay.** A free account gives you a key in a minute (no credit card), and the pictures are clean and clear.
- **No setup: Openverse and Wikimedia Commons** are switched on by default. They're fine for everyday objects (umbrella, banana) but hit-and-miss for abstract words ("worry", "to like").
- **Also available:** Serper and SerpApi (Google Images results, best for abstract words, limited free searches), Brave, Unsplash and Pexels.

Each source has a "Get key" link and a "Test" button. **Your keys are saved only in your own browser.** CantoDeck's server uses them for your deck request and never stores them.

## Good to know

- **Cantonese and Mandarin:** choose the language in the deck details. The voice follows your choice. The readings shown are Cantonese jyutping.
- **Importing the same words again** updates the existing cards instead of creating duplicates.
- **Meanings come from open dictionaries** (CC-CEDICT and CC-Canto). They're usually right, but sometimes the first meaning isn't the one you want. The review step is there for that.
- **A few rare characters have no stroke data.** Those cards simply show no animation for that character.
- **This is a hobby project** on a free server. If something breaks, please [open an issue](https://github.com/joistad/CantoDeck/issues).

## Running your own copy

If you'd like to run CantoDeck yourself, for example on your own computer so it never has to wake up:

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --port 8000
```

Then open http://localhost:8000. You can also put it on a free [Render](https://render.com) account: this repository includes everything Render needs, so you just pick it under New → Blueprint.

How it works under the hood, how to deploy elsewhere and how it's tested: [docs/TECHNICAL.md](docs/TECHNICAL.md).

## Credits

CantoDeck builds on the work of others:

- Stroke order: [AnimCJK](https://github.com/parsimonhi/animCJK) and [Make Me a Hanzi](https://github.com/skishore/makemeahanzi)
- Dictionaries: [CC-CEDICT](https://cc-cedict.org) and [CC-Canto](https://cantonese.org)
- Readings: [ToJyutping](https://github.com/CanCLID/ToJyutping) and [pypinyin](https://github.com/mozillazg/python-pinyin)
- Voices: Microsoft's neural voices via [edge-tts](https://github.com/rany2/edge-tts), and Google Translate's voice via [gTTS](https://github.com/pndurette/gTTS)
- Anki packaging: [genanki](https://github.com/kerrickstaley/genanki)

Licence details for the included data are in [LICENSES/](LICENSES/).
