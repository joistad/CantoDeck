"""Download CC-Canto and the CC-CEDICT Cantonese readings (cantonese.org,
CC BY-SA 3.0, Pleco Software) into backend/data. Optional: the app works
without them, but Cantonese-only words (冇, 睇, 鍾意...) get no meaning."""
import io, sys, urllib.request, zipfile
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
FILES = {
    "https://cantonese.org/cccanto-170202.zip": "cccanto.txt",
    "https://cantonese.org/cccedict-canto-readings-150923.zip": "cccedict-canto-readings.txt",
}

for url, target in FILES.items():
    try:
        raw = urllib.request.urlopen(url, timeout=60).read()
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = next(n for n in z.namelist() if n.endswith(".txt"))
            (DATA / target).write_bytes(z.read(name))
        print("fetched", target)
    except Exception as e:  # build should not fail over an optional file
        print("skipped", url, e, file=sys.stderr)
