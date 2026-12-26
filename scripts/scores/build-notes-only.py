#!/usr/bin/env python3
"""Build "notes-only" score images (French lyrics and French hymn title removed, music kept).

The Cantiquest per-hymn A5 PDFs are LilyPond output. Fact from hymns 1, 2, 100, 150, 203:
  - lyric syllables are the only spans in a Times font in regular weight
    (TimesNewRomanPSMT 8.6 or 9.4 pt); the large bold Times hymn number is kept;
  - verse numbers inside the music are CenturySchL-Bold 7.7 "1." "2." ... on a lyric line;
  - everything else (title, tempo, "Avec majesté", "Refrain", "Ralentir", dynamics in
    Emmentaler / feta-alphabet, credits/metre footer) is a different font and is kept.
Lyric hyphens and extender lines are vector paths sitting inside the lyric line; they are
removed only when a path lies ENTIRELY inside a lyric band (so staff lines, stems, beams,
slurs that merely cross the band are never touched).

The French hymn TITLE (first page only, top 70 pt: bold Century non-italic or bold Times < 12 pt, not a number;
the text position is tracked in the content stream, Tm/Td) is removed too: the app header shows the title in the reader's language.
The footer credit block (authors, metre, "Mélodie : <French tune title>", Cantiquest line) is removed too
(see footer_lines; --keep-credits keeps it). The big hymn number, tempo, dynamics, "Refrain" etc. are kept.

Safety checks per page (the run fails loudly for that hymn otherwise; checks are never relaxed):
  - number of music-font glyph spans (Emmentaler*, feta*) is identical before/after;
  - no Times regular spans remain;
  - every other text character (per font + size) is identical before/after, except exactly the
    lyric syllables, verse numbers, title and footer lines that were predicted to go;
  - no "cantiquest" / "Mélodie" text remains on a page that had a footer.
A hymn with a failing page is skipped (no images, not in the manifest) and listed at the end.

Usage (PDFs are untrusted: venv with pymupdf, isolated mode):
  venv/bin/python -I scripts/scores/build-notes-only.py --pdf-dir <dir with fr/NNN.pdf> --only all [--stats stats.jsonl]
  (--only accepts "all" = 1..271 or a comma list; a comma list is merged into the manifest.)
Output: web/scores/fr-notes/NNN-P.jpg and src/scoresNotesManifest.json.
"""
import argparse, collections, json, os, re, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.join(ROOT, "web", "scores", "fr-notes")
MANIFEST = os.path.join(ROOT, "src", "scoresNotesManifest.json")
BASE_URL = "https://hymnes-et-cantiques-app.web.app/scores"
# "1." or a stanza label such as "1-3.", "1&3.", "1 et 5."
VERSE_NO = re.compile(r"^\s*\d+(?:\s*(?:-|\u2013|&|et|,)\s*\d+)*\.\s*$")


def spans(page):
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                yield s


def is_lyric(s):
    f = s["font"]
    return f.startswith("TimesNewRoman") and "Bold" not in f and s["size"] < 12 and s["text"].strip()


def is_title(s, page_no):
    """French hymn title: first page, top 70 pt, bold Century (not italic) or bold Times below 12 pt;
    the big hymn number (digits only) and verse numbers ("1.") are not titles."""
    f = s["font"]
    bold_century = f.startswith("CenturySchL-Bold") and "Ital" not in f
    bold_times = f.startswith("TimesNewRoman") and "Bold" in f and s["size"] < 12
    t = s["text"].strip()
    return (page_no == 1 and (bold_century or bold_times) and s["bbox"][1] < 70
            and t != "" and not t.isdigit() and not VERSE_NO.match(t))


def footer_lines(page):
    """Footer credit block (author, composer, metre, "Melodie : <French tune title>", "Hymnes et Cantiques n°",
    "mis en pdf par www.cantiquest.org"). Rule, proven on all 271 PDFs: the block is anchored on the one
    CenturySchL-Roma span containing "cantiquest"; it is every CenturySchL-Roma span of the anchor's size on a
    text line reached by walking upward from the anchor line while the gap between line tops is at most 3.0 x size (the block has one blank line before "Hymnes et Cantiques n°").
    Returns a list of (y0, y1) line bands (top-down page coordinates); empty when the page has no anchor."""
    S = list(spans(page))
    anc = [s for s in S if "cantiquest" in s["text"] and s["font"].startswith("CenturySchL-Roma")]
    if not anc:
        return []
    if len(anc) != 1:
        raise SafetyFail("more than one cantiquest footer line")
    sz = round(anc[0]["size"], 1)
    same = [s for s in S if s["font"].startswith("CenturySchL-Roma") and round(s["size"], 1) == sz]
    tops = sorted({round(s["bbox"][1], 1) for s in same}, reverse=True)
    y = round(anc[0]["bbox"][1], 1)
    block = [y]
    for t in tops:
        if t < y and y - t <= 3.0 * sz:
            block.append(t); y = t
    out = []
    for t in block:
        ln = [s for s in same if round(s["bbox"][1], 1) == t]
        out.append((min(s["bbox"][1] for s in ln), max(s["bbox"][3] for s in ln)))
    return out


def is_footer(s, flines):
    return s["font"].startswith("CenturySchL-Roma") and any(abs(s["bbox"][1] - a) < 0.05 and abs(s["bbox"][3] - b) < 0.05 for a, b in flines)


def on_lyric_line(y_mid, bands):
    return any(b[1] - 2 <= y_mid <= b[3] + 2 for b in bands)


def is_verse_no(s, bands):
    """Verse number ("1.") sitting on a lyric line. A "1." / "2." elsewhere (volta bracket) is music: kept."""
    f = s["font"]
    return (f.startswith("CenturySchL-Bold") and "Ital" not in f and s["size"] < 9 and bool(VERSE_NO.match(s["text"]))
            and on_lyric_line((s["bbox"][1] + s["bbox"][3]) / 2, bands.values()))


def char_profile(page, skip=lambda s: False):
    """Counter of (font, size, character) over non-music text spans (whitespace ignored)."""
    c = collections.Counter()
    for s in spans(page):
        if s["font"].startswith(("Emmentaler", "feta")) or skip(s):
            continue
        if s["font"].startswith("Aybabtu") and s["bbox"][0] == s["bbox"][2]:
            continue   # zero-width placeholder glyph (hymn 270): no ink, the visible brace is a vector
        for ch in s["text"]:
            if not ch.isspace():
                c[(s["font"], round(s["size"], 1), ch)] += 1
    return c


class SafetyFail(Exception):
    pass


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


def filter_stream(b, drop):  # drop(font, size, text, y)
    """Remove text-show operators (Tj TJ ' ") for which drop(font_name, size, text) is True.
    Everything else (paths, positions, other text) is copied byte for byte."""
    out, ops, i, font, size, removed = [], [], 0, None, 0.0, 0
    ty, tl = 0.0, 0.0   # text line y (PDF user space, bottom-up) from Tm / Td / TD / T*; tl = leading (TL)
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
        if t == b"BT":
            ty = 0.0
        elif t == b"Tm" and len(ops) >= 6:
            ty = float(ops[-1][1])
        elif t in (b"Td", b"TD") and len(ops) >= 2:
            ty += float(ops[-1][1])
            if t == b"TD": tl = -float(ops[-1][1])
        elif t == b"TL" and ops:
            tl = float(ops[-1][1])
        elif t in (b"T*", b"'", b'"'):
            ty -= tl                      # next line by the leading (T*, and ' / " before showing)
        if t == b"Tf" and len(ops) >= 2:
            font, size = ops[-2][1].decode("latin1")[1:], float(ops[-1][1])
        if t in (b"Tj", b"TJ", b"'", b'"') and drop(font, size, _text_of(ops), ty):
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


def strip_lyrics(fitz, page, page_no, drop_verse_numbers=True, drop_footer=True):
    before = music_count(page)
    flines = footer_lines(page) if drop_footer else []
    lyr = [s for s in spans(page) if is_lyric(s)]
    titles = [s for s in spans(page) if is_title(s, page_no)]
    bands = {}
    for s in lyr:
        x0, y0, x1, y1 = s["bbox"]
        b = bands.setdefault(round(y0), [x0, y0, x1, y1])
        b[0], b[1], b[2], b[3] = min(b[0], x0), min(b[1], y0), max(b[2], x1), max(b[3], y1)
    expected = char_profile(page, lambda s: is_lyric(s) or is_title(s, page_no) or is_footer(s, flines)
                            or (drop_verse_numbers and is_verse_no(s, bands)))
    n_footer = sum(1 for s in spans(page) if is_footer(s, flines) and s["text"].strip())
    kept_vn = sum(1 for s in spans(page) if s['font'].startswith('CenturySchL-Bold') and 'Ital' not in s['font']
                  and s['size'] < 9 and VERSE_NO.match(s['text']) and not is_verse_no(s, bands))   # volta-like numbers kept
    if not lyr and not titles and not flines and not any(t["font"].startswith("Aybabtu") for t in page.get_texttrace()) and not (drop_verse_numbers and any(is_verse_no(s, bands) for s in spans(page))):
        return 0, 0, 0, kept_vn, 0
    # Lyric braces: LilyPond's brace font (Aybabtu) draws the "}" grouping lyric lines. Removed only when every
    # such glyph lies inside the vertical extent of the lyric block (else the page fails).
    ay = [t for t in page.get_texttrace() if t["font"].startswith("Aybabtu")]
    if ay:
        if not bands:
            raise SafetyFail("Aybabtu brace on a page without lyrics")
        ly0 = min(b[1] for b in bands.values()) - 6; ly1 = max(b[3] for b in bands.values()) + 6
        for t in ay:
            if not (t["bbox"][1] >= ly0 and t["bbox"][3] <= ly1 and t["bbox"][0] > 40):
                raise SafetyFail(f"Aybabtu glyph outside the lyric block: {t['bbox']}")
    # resource name -> base font
    names = {f[4]: f[3].split("+")[-1] for f in page.get_fonts(full=True)}

    H = page.rect.height

    def drop(res, size, text, y):
        base = names.get(res, "")
        t = text.strip()
        if base.startswith("Aybabtu"):
            return True                                   # lyric brace
        if base.startswith("TimesNewRoman") and "Bold" not in base:
            return True                                   # lyric syllable
        if base.startswith("CenturySchL-Bold") and "Ital" not in base:
            if drop_verse_numbers and size < 9 and VERSE_NO.match(text) and on_lyric_line(H - y, bands.values()):
                return True                               # verse number on a lyric line (not a volta number)
        title_font = (base.startswith("CenturySchL-Bold") and "Ital" not in base) or \
                     (base.startswith("TimesNewRoman") and "Bold" in base and size < 12)
        if base.startswith("CenturySchL-Roma") and any(a - 1 <= H - y <= b + 1 for a, b in flines):
            return True                                   # footer credit line (verified afterwards)
        if page_no == 1 and title_font and y > H - 70 and not t.isdigit() and not VERSE_NO.match(t):
            return True                                   # French hymn title (verified afterwards)
        return False

    page.clean_contents()                                 # one decompressed content stream
    xref = page.get_contents()[0]
    doc = page.parent
    data, n_text = filter_stream(doc.xref_stream(xref), drop)
    doc.update_stream(xref, data)
    # vector hyphens / extenders entirely inside a lyric band (text untouched in this pass)
    W = page.rect.width
    for b in bands.values():
        page.add_redact_annot(fitz.Rect(min(b[0], 40) - 5, b[1] - 0.5, W - 30, b[3] + 0.5), fill=False)
    nd0 = len(page.get_drawings())
    if bands:
        page.apply_redactions(images=fitz.PDF_REDACT_IMAGE_NONE,
                              graphics=fitz.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                              text=fitz.PDF_REDACT_TEXT_NONE)
    removed_paths = nd0 - len(page.get_drawings())
    after = music_count(page)
    left = [s["text"] for s in spans(page) if is_lyric(s)]
    if after != before or left:
        raise SafetyFail(f"music spans {before}->{after}, lyric left {left[:5]}")
    if any(t["font"].startswith("Aybabtu") for t in page.get_texttrace()):
        raise SafetyFail("lyric brace still present")
    now = char_profile(page)
    if now != expected:
        diff = (now - expected) + (expected - now)
        raise SafetyFail(f"other text changed: {dict(list(diff.items())[:6])}")
    if flines and any("cantiquest" in s["text"] or "Mélodie" in s["text"] for s in spans(page)):
        raise SafetyFail("footer credits still present")
    return n_text, removed_paths, len(titles), kept_vn, n_footer


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True, help="dir containing fr/NNN.pdf")
    ap.add_argument("--only", required=True, help='"all" (1..271) or comma list')
    ap.add_argument("--width", type=int, default=1000)
    ap.add_argument("--quality", type=int, default=72)
    ap.add_argument("--keep-verse-numbers", action="store_true")
    ap.add_argument("--keep-credits", action="store_true", help="keep the footer credit block (default: removed)")
    ap.add_argument("--stats", help="write one JSON line per page here (QA)")
    a = ap.parse_args()
    import fitz
    os.makedirs(OUT, exist_ok=True)
    full = a.only == "all"
    todo = list(range(1, 272)) if full else sorted(int(x) for x in a.only.split(","))
    man = {"baseUrl": BASE_URL, "sets": {}}
    if not full and os.path.exists(MANIFEST):
        man = json.load(open(MANIFEST))
    pages = man["sets"].setdefault("fr-notes", {"pages": {}})["pages"]
    if full:
        pages.clear()
    stats = open(a.stats, "w") if a.stats else None
    failed = {}
    dropped = []
    for n in todo:
        written = []
        try:
            doc = fitz.open(os.path.join(a.pdf_dir, "fr", f"{n:03d}.pdf"))
            j = 0   # output page number (music-less pages are dropped, the rest renumbered)
            for i, pg in enumerate(doc, 1):
                if music_count(pg) == 0 and any(music_count(q) > 0 for q in doc):
                    print(f"{n:03d}-{i}: no music on this page (verse text / credits only), dropped", flush=True)
                    dropped.append((n, i)); continue
                j += 1
                t, p, ti, kv, nf = strip_lyrics(fitz, pg, i, not a.keep_verse_numbers, not a.keep_credits)
                z = a.width / pg.rect.width
                pix = pg.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
                out = os.path.join(OUT, f"{n:03d}-{j}.jpg")
                pix.save(out, jpg_quality=a.quality); written.append(out)
                print(f"{n:03d}-{j}: removed {t} text ops, {p} vector paths, {ti} title spans, {nf} footer spans, {kv} kept N. numbers -> {os.path.getsize(out)//1024} KB", flush=True)
                if stats:
                    stats.write(json.dumps({"hymn": n, "page": j, "src_page": i, "text": t, "paths": p, "title": ti, "footer": nf, "kept_n": kv, "kb": os.path.getsize(out)//1024}) + "\n")
            pages[str(n)] = j; doc.close()
            for f in glob_hymn(n):   # stale pages of an earlier run
                if int(re.search(r"-(\d+)\.jpg$", f).group(1)) > j:
                    os.remove(f)
        except (SafetyFail, Exception) as e:
            failed[n] = f"{type(e).__name__}: {e}"
            print(f"{n:03d}: FAILED, hymn left out: {failed[n]}", flush=True)
            pages.pop(str(n), None)
            for f in glob_hymn(n):
                os.remove(f)
    man["sets"]["fr-notes"]["pages"] = dict(sorted(pages.items(), key=lambda kv: int(kv[0])))
    json.dump(man, open(MANIFEST, "w"), indent=1); open(MANIFEST, "a").write("\n")
    print("dropped music-less pages:", dropped)
    print("manifest", MANIFEST, f"{len(pages)} hymns; failed: {sorted(failed)}")
    if stats:
        stats.close()


def glob_hymn(n):
    return [os.path.join(OUT, f) for f in os.listdir(OUT) if re.fullmatch(rf"{n:03d}-\d+\.jpg", f)]


if __name__ == "__main__":
    main()
