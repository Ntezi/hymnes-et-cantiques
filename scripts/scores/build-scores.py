#!/usr/bin/env python3
"""Build the sheet-music ("Notes") page images for every edition.

Downloads the per-hymn A5 PDFs published by Cantiquest / Biblafrique, renders every
page to a grayscale JPEG and writes src/scoresManifest.json.

Usage (PDFs are untrusted: use a venv with pymupdf, isolated mode, fresh download dir):
  python3 -m venv /tmp/venv && /tmp/venv/bin/pip install pymupdf
  /tmp/venv/bin/python -I scripts/scores/build-scores.py --pdf-dir /tmp/scores-pdf [--sets rw,fr,sw,ee] [--width 1000] [--quality 72]

Output: web/scores/<set>/NNN-P.jpg (NNN = zero-padded hymn number, P = page from 1)
        src/scoresManifest.json
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

SETS = {
    "fr": "https://www.cantiquest.org/HeC.htm",
    "rw": "https://www.biblafrique.org/Kinyarwanda/Kinyarwanda.htm",
    "sw": "https://www.biblafrique.org/Swahili_est/Swahili_est.htm",
    "ee": "https://www.biblafrique.org/Ewe/Ewe.htm",
}
BASE_URL = "https://hymnes-et-cantiques-app.web.app/scores"
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "web", "scores")
MANIFEST = os.path.join(ROOT, "src", "scoresManifest.json")
# Per-hymn files only: the global "Recueil_*" PDFs and "-TdM" tables of contents never match.
A5 = re.compile(r"(?:^|/)HeC_(\d{3})-(?!\d{3}_)(?!.*TdM).*_A5(-avecMusique)?\.pdf$")


class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.hrefs = []
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            for k, v in attrs:
                if k == "href" and v and v.lower().endswith(".pdf"):
                    self.hrefs.append(v)


def get(url, retries=3):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "hec-scores-builder/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except Exception as e:
            if i == retries - 1:
                raise
            time.sleep(2 * (i + 1))


def pick(set_id):
    """hymn number -> absolute pdf url (prefer the A5 with music)."""
    page = SETS[set_id]
    p = Links(); p.feed(get(page).decode("utf-8", "replace"))
    best = {}
    for h in p.hrefs:
        m = A5.search(urllib.parse.unquote(h))
        if not m:
            continue
        n = int(m.group(1)); music = bool(m.group(2))
        if n not in best or (music and not best[n][1]):
            best[n] = (h, music)
    return {n: urllib.parse.urljoin(page, urllib.parse.quote(urllib.parse.unquote(h), safe="/:%")) for n, (h, _) in best.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--sets", default="rw,fr,sw,ee")
    ap.add_argument("--width", type=int, default=1000)
    ap.add_argument("--quality", type=int, default=72)
    ap.add_argument("--only", help="comma list of hymn numbers (testing)")
    a = ap.parse_args()
    import fitz  # pymupdf

    manifest = {"baseUrl": BASE_URL, "sets": {}}
    if os.path.exists(MANIFEST):
        manifest["sets"] = json.load(open(MANIFEST)).get("sets", {})
    only = {int(x) for x in a.only.split(",")} if a.only else None
    for s in a.sets.split(","):
        urls = pick(s)
        todo = sorted(n for n in urls if not only or n in only)
        print(f"[{s}] {len(urls)} hymns found on index; processing {len(todo)}", flush=True)
        pdir = os.path.join(a.pdf_dir, s); os.makedirs(pdir, exist_ok=True)
        odir = os.path.join(OUT, s); os.makedirs(odir, exist_ok=True)

        def dl(n):
            f = os.path.join(pdir, f"{n:03d}.pdf")
            if not os.path.exists(f) or os.path.getsize(f) == 0:
                data = get(urls[n]); open(f, "wb").write(data); time.sleep(0.3)
            return f
        pages = {}
        with ThreadPoolExecutor(3) as ex:
            files = list(ex.map(dl, todo))
        for n, f in zip(todo, files):
            doc = fitz.open(f)
            for i, pg in enumerate(doc, 1):
                z = a.width / pg.rect.width
                pix = pg.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
                pix.save(os.path.join(odir, f"{n:03d}-{i}.jpg"), jpg_quality=a.quality)
            pages[str(n)] = len(doc); doc.close()
        old = manifest["sets"].get(s, {}).get("pages", {}) if only else {}
        old.update(pages)
        manifest["sets"][s] = {"pages": dict(sorted(old.items(), key=lambda kv: int(kv[0])))}
        miss = [n for n in range(1, 272) if str(n) not in manifest["sets"][s]["pages"]]
        print(f"[{s}] rendered {len(pages)} hymns, {sum(pages.values())} pages; missing: {miss}", flush=True)
    json.dump(manifest, open(MANIFEST, "w"), indent=1)
    print("manifest written", MANIFEST)


if __name__ == "__main__":
    main()
