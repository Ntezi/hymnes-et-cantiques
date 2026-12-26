#!/usr/bin/env python3
"""TRIAL: build "notes-only" score images (French lyrics removed, music kept).

The Cantiquest per-hymn A5 PDFs are LilyPond output. Fact from hymns 1, 2, 100, 150, 203:
  - lyric syllables are the only spans in a Times font in regular weight
    (TimesNewRomanPSMT 8.6 or 9.4 pt); the large bold Times hymn number is kept;
  - verse numbers inside the music are CenturySchL-Bold 7.7 "1." "2." ... on a lyric line;
  - everything else (title, tempo, "Avec majesté", "Refrain", "Ralentir", dynamics in
    Emmentaler / feta-alphabet, credits/metre footer) is a different font and is kept.
Lyric hyphens and extender lines are vector paths sitting inside the lyric line; they are
removed only when a path lies ENTIRELY inside a lyric band (so staff lines, stems, beams,
slurs that merely cross the band are never touched).

Safety checks per page (the run fails loudly otherwise):
  - number of music-font glyph spans (Emmentaler*, feta*) is identical before/after;
  - no Times regular spans remain.

Usage (PDFs are untrusted: venv with pymupdf, isolated mode):
  venv/bin/python -I scripts/scores/build-notes-only.py --pdf-dir <dir with fr/NNN.pdf> --only 1,2,100,150,203
Output: web/scores/fr-notes/NNN-P.jpg and src/scoresNotesManifest.json (merged).
"""
import argparse, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "web", "scores", "fr-notes")
MANIFEST = os.path.join(ROOT, "src", "scoresNotesManifest.json")
BASE_URL = "https://hymnes-et-cantiques-app.web.app/scores"
VERSE_NO = re.compile(r"^\s*\d+\.\s*$")


def spans(page):
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                yield s


def is_lyric(s):
    f = s["font"]
    return f.startswith("TimesNewRoman") and "Bold" not in f and s["size"] < 12 and s["text"].strip()


def music_count(page):
    return sum(1 for s in spans(page) if s["font"].startswith(("Emmentaler", "feta")))


TOKEN = re.compile(rb"""
    (?P<ws>\s+) | (?P<com>%[^\r\n]*) |
    (?P<str>\() | (?P<hex><[0-9A-Fa-f\s]*>) | (?P<dict><<|>>) | (?P<arr>[\[\]]) |
    (?P<name>/[^\s/\[\]()<>{}%]*) | (?P<tok>[^\s/\[\]()<>{}%]+)""", re.X)


def _read_string(b, i):
    """b[i] == '(' ; return index after the matching ')'."""
    depth, i = 0, i
    while i < len(b):
        c = b[i]
        if c == 0x5C: i += 2; continue          # backslash escape
        if c == 0x28: depth += 1
        elif c == 0x29:
            depth -= 1
            if depth == 0: return i + 1
        i += 1
    raise ValueError("unterminated string")


def _text_of(operands):
    out = []
    for kind, raw in operands:
        if kind == "str":
            out.append(raw[1:-1].decode("latin1"))
    return "".join(out)


def filter_stream(b, drop):
    """Remove text-show operators (Tj TJ ' ") for which drop(font_name, size, text) is True.
    Everything else (paths, positions, other text) is copied byte for byte."""
    out, ops, i, font, size, removed = [], [], 0, None, 0.0, 0
    seg_start = 0   # start of the current operand run in b
    while i < len(b):
        m = TOKEN.match(b, i)
        if not m: raise ValueError(f"cannot tokenise at {i}")
        k = m.lastgroup
        if k == "str":
            j = _read_string(b, i); ops.append(("str", b[i:j])); i = j; continue
        i = m.end()
        if k in ("ws", "com"): continue
        if k in ("hex", "name", "dict", "arr"):
            ops.append((k, m.group())); continue
        t = m.group()
        if re.fullmatch(rb"[-+]?(\d+\.?\d*|\.\d+)", t) or t in (b"true", b"false", b"null"):
            ops.append(("num", t)); continue
        # operator
        if t == b"Tf" and len(ops) >= 2:
            font, size = ops[-2][1].decode("latin1")[1:], float(ops[-1][1])
        if t in (b"Tj", b"TJ", b"'", b'"') and drop(font, size, _text_of(ops)):
            out.append(b[seg_start:_op_start(b, ops, seg_start, m.start())])
            if t in (b"'", b'"'): out.append(b" T* ")
            removed += 1
            seg_start = i
        ops = []
    out.append(b[seg_start:])
    return b"".join(out), removed


def _op_start(b, ops, seg_start, op_pos):
    """Byte offset where the operands of the operator at op_pos begin (scan back over them)."""
    # operands of a show op: one string / array / hex (plus 2 numbers for "). Find first operand text.
    first = ops[0][1]
    return b.rindex(first, seg_start, op_pos) if first != b"]" else b.rindex(b"[", seg_start, op_pos)


def strip_lyrics(fitz, page, drop_verse_numbers=True):
    before = music_count(page)
    lyr = [s for s in spans(page) if is_lyric(s)]
    if not lyr:
        return 0, 0
    bands = {}
    for s in lyr:
        x0, y0, x1, y1 = s["bbox"]
        b = bands.setdefault(round(y0), [x0, y0, x1, y1])
        b[0], b[1], b[2], b[3] = min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)
    # resource name -> base font
    names = {f[4]: f[3].split("+")[-1] for f in page.get_fonts(full=True)}

    def drop(res, size, text):
        base = names.get(res, "")
        if base.startswith("TimesNewRoman") and "Bold" not in base:
            return True                                   # lyric syllable
        if drop_verse_numbers and base.startswith("CenturySchL-Bold") and "Ital" not in base \
                and size < 9 and VERSE_NO.match(text):
            return True                                   # verse number on a lyric line
        return False

    page.clean_contents()                                 # one decompressed content stream
    xref = page.get_contents()[0]
    doc = page.parent
    data, n_text = filter_stream(doc.xref_stream(xref), drop)
    doc.update_stream(xref, data)
    # vector hyphens / extenders entirely inside a lyric band (text untouched in this pass)
    nd0 = len(page.get_drawings())
    W = page.rect.width
    for b in bands.values():
        page.add_redact_annot(fitz.Rect(min(b[0], 40) - 5, b[1] - 0.5, W - 30, b[3] + 0.5), fill=False)
    page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                          graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                          text=fitz.PDF_REDACT_TEXT_NONE)
    removed_paths = nd0 - len(page.get_drawings())
    after = music_count(page)
    left = [s["text"] for s in spans(page) if is_lyric(s)]
    if after != before or left:
        raise SystemExit(f"SAFETY FAIL: music spans {before}->{after}, lyric left {left[:5]}")
    return n_text, removed_paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True, help="dir containing fr/NNN.pdf")
    ap.add_argument("--only", required=True)
    ap.add_argument("--width", type=int, default=1000)
    ap.add_argument("--quality", type=int, default=72)
    ap.add_argument("--keep-verse-numbers", action="store_true")
    a = ap.parse_args()
    import fitz
    os.makedirs(OUT, exist_ok=True)
    man = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {"baseUrl": BASE_URL, "sets": {}}
    pages = man["sets"].setdefault("fr-notes", {"pages": {}})["pages"]
    for n in sorted(int(x) for x in a.only.split(",")):
        doc = fitz.open(os.path.join(a.pdf_dir, "fr", f"{n:03d}.pdf"))
        for i, pg in enumerate(doc, 1):
            t, p = strip_lyrics(fitz, pg, not a.keep_verse_numbers)
            z = a.width / pg.rect.width
            pix = pg.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
            out = os.path.join(OUT, f"{n:03d}-{i}.jpg")
            pix.save(out, jpg_quality=a.quality)
            print(f"{n:03d}-{i}: removed {t} text spans, {p} vector paths -> {os.path.getsize(out)//1024} KB", flush=True)
        pages[str(n)] = len(doc); doc.close()
    man["sets"]["fr-notes"]["pages"] = dict(sorted(pages.items(), key=lambda kv: int(kv[0])))
    json.dump(man, open(MANIFEST, "w"), indent=1); open(MANIFEST, "a").write("\n")
    print("manifest", MANIFEST)


if __name__ == "__main__":
    main()
