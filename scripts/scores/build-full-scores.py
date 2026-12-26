#!/usr/bin/env python3
"""Build "full" English / German scores: the notes-only French score with the edition's OWN verse 1 set
under the notes (one syllable per French lyric slot) and the remaining verses as text below the music.

How (all deterministic, nothing is guessed per hymn):
 1. French slots. In the original LilyPond PDF every lyric syllable is Times regular text centred on its note.
    Rows of syllables are stacked per system (row 1 = verse 1, row 2 = verse 2 ...); the TOP row of every
    stack, read in page order, must spell exactly the French verse 1 of src/songs_fr.json (letters only;
    "(bis)" lines doubled), else the hymn is "French slots not usable". The slots are then cut into the
    French text lines.
 2. Target syllables. Verse 1 of songs_<lang>.json, split into lines ("Refrain:" labels dropped, "(bis)" and
    ":/:" doubled) and syllabified (vowel nuclei; pyphen only chooses where to cut inside a word).
 3. Confidence gate, per line, same number of lines required:
      exact  -- target syllables == French verse-1 slots;
      union  -- target has MORE syllables and the extra ones land exactly on notes that carry a syllable in
                another French verse of the same system (i.e. a verse-1 melisma), strictly inside the line;
                the count must then match exactly.  Anything else (fewer syllables, ambiguous extras,
                different line count) fails the hymn, which keeps the notes-only fallback.
    After typesetting: no two syllables of a row overlap (font may shrink to 85 % for a row), all text is
    inside the page, and the text read back from the PDF equals verse 1 (underlay) and verses 2..n (text
    blocks) letter for letter, each exactly once.
Output: web/scores/<lang>-full/NNN-P.jpg and src/scoresFullManifest.json (hymns that passed only).

Usage (PDFs are untrusted: venv with pymupdf + pyphen, isolated mode):
  venv/bin/python -I scripts/scores/build-full-scores.py --pdf-dir <dir with fr/NNN.pdf> [--langs en,de]
      [--only all|1,2,3] [--report report.json] [--measure-only] [--pdf-out dir]
"""
import argparse, collections, importlib.util, json, os, re, sys, unicodedata

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
MANIFEST = os.path.join(ROOT, "src", "scoresFullManifest.json")
BASE_URL = "https://hymnes-et-cantiques-app.web.app/scores"
HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------------------------------------------------------- text helpers / syllables
QUOTES = {"\u2019": "'", "\u2018": "'", "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2013": "-", "\u2014": "-",
          "\u00a0": " ", "\u2026": "...", "\u00ab": '"', "\u00bb": '"'}


def clean_text(t):
    t = unicodedata.normalize("NFC", t)
    for a, b in QUOTES.items():
        t = t.replace(a, b)
    return t


def latin1(t):
    """Base-14 Times covers Latin-1 only; anything else shows as '?' and then fails the read-back QA."""
    return "".join(ch if ord(ch) < 256 else "?" for ch in t)


def norm_letters(t):
    return "".join(ch for ch in unicodedata.normalize("NFC", t).lower() if ch.isalpha())


DE_NUC = re.compile(r"(?:äu|eu|ei|ai|au|ie|aa|ee|oo|[aeiouyäöü])", re.I)
EN_NUC = re.compile(r"[aeiouy]+", re.I)


def nuclei_de(w):
    lw = w.lower()
    sp = [m.span() for m in DE_NUC.finditer(lw) if not (m.group() == "u" and m.start() > 0 and lw[m.start() - 1] == "q")]
    if re.match(r"[bg]ee[^aeiouäöü]", lw) and len(lw) > 4 and sp and sp[0] == (1, 3):
        sp[0:1] = [(1, 2), (2, 3)]          # ge-ehrt, be-endet
    return sp


def nuclei_en(w):
    lw = w.lower()
    sp = [m.span() for m in EN_NUC.finditer(lw)]
    if sp and lw.startswith("qu"):
        a, b = sp[0]
        if b - a > 1 and a == 1:
            sp[0] = (2, b)
    if len(sp) > 1:
        a, b = sp[-1]
        tail = lw[a:]
        if tail == "e" and not re.search(r"[^aeiouy]le$", lw):
            sp.pop()
        elif tail in ("es", "ed") and b == len(lw):
            prev = lw[a - 1] if a else ""
            if tail == "ed" and prev not in "td":
                sp.pop()
            elif tail == "es" and not re.search(r"(s|x|z|ch|sh|ge|ce)es$", lw):
                sp.pop()
    out = []
    for a, b in sp:
        g = lw[a:b]
        if re.fullmatch(r"ia|io|iu|eo|ua|uo", g) and not (a > 0 and lw[a - 1] == "q"):
            out += [(a, a + 1), (a + 1, b)]
        else:
            out.append((a, b))
    return out


_PY = {}


def split_word(w, lang):
    nuc = nuclei_de(w) if lang == "de" else nuclei_en(w)
    if len(nuc) <= 1:
        return [w]
    key = {"de": "de_DE", "en": "en_GB"}[lang]
    if key not in _PY:
        import pyphen
        _PY[key] = pyphen.Pyphen(lang=key, left=1, right=1)
    pos = list(_PY[key].positions(w))
    if len(pos) == len(nuc) - 1 and all(nuc[k][1] <= p <= nuc[k + 1][0] for k, p in enumerate(pos)):
        cuts = pos
    else:
        cuts = []
        for k in range(len(nuc) - 1):
            a, b = nuc[k][1], nuc[k + 1][0]
            cons = w[a:b].lower()
            if len(cons) <= 1:
                cuts.append(a)
            else:
                m = re.search(r"(sch|ch|ck|ph|th|qu|sh|wh|.)$", cons)
                cuts.append(b - len(m.group(1)))
    out, last = [], 0
    for c in cuts:
        out.append(w[last:c]); last = c
    out.append(w[last:])
    return [s for s in out if s]


def _split_apos(core, lang):
    ss = split_word(core.replace("'", ""), lang)
    out, k = [], 0
    for s in ss:                                  # an apostrophe stays with the syllable before it (mächt'-ger)
        piece = ""
        for ch in s:
            while k < len(core) and core[k] == "'":
                if out and not piece:
                    out[-1] += "'"
                else:
                    piece += "'"
                k += 1
            piece += core[k]; k += 1
        out.append(piece)
    while k < len(core):
        out[-1] += core[k]; k += 1
    return out


def syllabify_line(line, lang):
    """-> list of words; a word = list of syllable display strings (punctuation attached).
    The concatenation of all syllables equals the line without spaces."""
    words = []
    for tok in clean_text(line).split():
        parts = re.split(r"(?<=\w)-(?=\w)", tok)
        syls = []
        for pi, p in enumerate(parts):
            m = re.match(r"^([^\w]*)(.*?)([^\w]*)$", p, re.S)
            pre, core, post = m.groups()
            if not re.search(r"[^\W\d_]", core):
                if syls:
                    syls[-1] += p
                else:
                    syls.append(p)
                continue
            ss = split_word(core, lang) if "'" not in core else _split_apos(core, lang)
            ss[0] = pre + ss[0]; ss[-1] = ss[-1] + post
            if pi < len(parts) - 1:
                ss[-1] += "-"
            syls += ss
        if not re.search(r"[^\W\d_]", "".join(syls)):
            if words:
                words[-1][-1] += "".join(syls)      # stray punctuation joins the previous syllable
            continue
        words.append(syls)
    return words


LABEL = re.compile(r"\W*(refrain|chorus|kehrvers|kehrreim)\s*:?\W*", re.I)


def verse_lines(v, strip_number=True):
    """Sung lines of a verse: number and "Refrain:" labels dropped, "(bis)" lines and ":/:" lines doubled."""
    v = clean_text(v)
    if strip_number:
        v = re.sub(r"^\s*\d+\.\s*", "", v)
    out = []
    for l in v.split("\n"):
        t = l.strip()
        if not t or LABEL.fullmatch(t):
            continue
        m = re.search(r"\s*\(bis\)\s*$", t, re.I)
        t = re.sub(r"^:/:\s*(.*?)\s*:/:$", r"\1 :/:", t)        # ":/: words :/:" = repeat those words
        r = re.search(r"\s*:/:\s*$", t)
        if m:
            t = t[:m.start()]; out += [t, t]
        elif r:
            t = t[:r.start()]; out.append(t + " " + t)
        else:
            out.append(t)
    return out


# ---------------------------------------------------------------- French slots
def lyric_pieces(page):
    """Lyric syllables (Times regular, not bold/italic, < 12 pt). PyMuPDF can merge several syllables into
    one span ("toi lou\\xa0\\xad"), so spans are split at whitespace using the character boxes."""
    for b in page.get_text("rawdict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                f = s["font"]
                if not (f.startswith("TimesNewRoman") and "Bold" not in f and "Ital" not in f and s["size"] < 12):
                    continue
                chars = [c for c in s["chars"] if c["c"] != "\xad"]
                st = "".join(c["c"] for c in chars)
                piece = []
                for c in chars + [None]:
                    if c is None or c["c"].isspace():
                        if piece:
                            yield {"t": "".join(x["c"] for x in piece), "x0": piece[0]["bbox"][0], "x1": piece[-1]["bbox"][2],
                                   "y0": s["bbox"][1], "y1": s["bbox"][3], "size": s["size"], "by": piece[0]["origin"][1],
                                   "span": st}
                        piece = []
                    else:
                        piece.append(c)


def has_letter(t):
    return bool(re.search(r"[^\W\d_]", t))


def hlines(page):
    out = []
    for d in page.get_drawings():
        for it in d["items"]:
            if it[0] == "l":
                p, q = it[1], it[2]
                if abs(p.y - q.y) < 0.6 and abs(q.x - p.x) > 1:
                    out.append((min(p.x, q.x), max(p.x, q.x), p.y))
            elif it[0] == "re":
                r = it[1]
                if r.height < 1.2 and r.width > 1:
                    out.append((r.x0, r.x1, (r.y0 + r.y1) / 2))
    return out


def french_blocks(doc):
    """-> list of blocks {page, rows:[[piece...]...], vno:[(x,y,text)], lines:[(x0,x1,y)] of the top row}."""
    blocks = []
    for pi, pg in enumerate(doc):
        P = sorted(lyric_pieces(pg), key=lambda s: s["y0"])
        rows = []
        for s in P:
            if rows and abs(rows[-1][0]["y0"] - s["y0"]) < 1.0:
                rows[-1].append(s)
            else:
                rows.append([s])
        clean = []
        for r in rows:
            if any(len(re.findall(r"[^\W\d_]+", s["span"])) >= 4 for s in r):
                continue                       # verse text set as prose below the music, not a lyric row
            m = []
            for s in sorted(r, key=lambda s: s["x0"]):
                if not has_letter(s["t"]):
                    if m:
                        m[-1] = dict(m[-1], t=m[-1]["t"] + s["t"])   # French " !" " ;" -> punctuation, not a slot
                    continue
                m.append(dict(s, cx=(s["x0"] + s["x1"]) / 2))
            if m:
                clean.append(m)
        hl = hlines(pg)
        vnos = []
        for b in pg.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if s["font"].startswith("CenturySchL-Bold") and "Ital" not in s["font"] and re.fullmatch(r"\s*\d+\.\s*", s["text"]) and s["size"] < 9:
                        vnos.append((s["bbox"][0], s["origin"][1], s["text"].strip(), s["size"]))
        cur = []
        for r in clean + [None]:
            if cur and (r is None or r[0]["y0"] - cur[-1][0]["y0"] > 14):
                top = cur[0]
                y0, y1 = top[0]["y0"], top[0]["y1"]
                blocks.append({"page": pi, "rows": cur,
                               "lines": [(a, b, y) for a, b, y in hl if y0 + 2 <= y <= y1 + 3],
                               "vno": [v for v in vnos if y0 - 2 <= v[1] <= y1 + 1]})
                cur = []
            if r is not None:
                cur.append(r)
    return blocks


def union_x(block):
    xs = sorted(s["cx"] for r in block["rows"] for s in r)
    cl = []
    for x in xs:
        if cl and x - cl[-1][-1] < 2.0:
            cl[-1].append(x)
        else:
            cl.append([x])
    return [sum(c) / len(c) for c in cl]


def french_lines(n, doc, fr_verse1):
    blocks = french_blocks(doc)
    seq = []
    for bi, b in enumerate(blocks):
        for s in b["rows"][0]:
            seq.append(dict(s, block=bi))
    lines = verse_lines(fr_verse1, strip_number=False)
    got, want = norm_letters("".join(s["t"] for s in seq)), norm_letters("".join(lines))
    if got != want:
        k = 0
        while k < min(len(got), len(want)) and got[k] == want[k]:
            k += 1
        return None, blocks, f"French slots not usable: verse-1 row spells something else than French verse 1 (first {k}/{len(want)} letters agree)"
    segs, i = [], 0
    for fl in lines:
        need, acc, start = norm_letters(fl), "", i
        while len(acc) < len(need) and i < len(seq):
            acc += norm_letters(seq[i]["t"]); i += 1
        if acc != need:
            return None, blocks, f"French slots not usable: a slot straddles two French lines ('{fl[:25]}')"
        segs.append(seq[start:i])
    return segs, blocks, None


def gate(segs, blocks, syl):
    """-> (slots per target line, kind) or (None, reason)."""
    if len(segs) != len(syl):
        # Regrouped lines: same syllable total, and every line end of one text is also a line end of the
        # other (the translation joined or split whole lines). Then the slots are taken in order.
        fc, tc = [len(x) for x in segs], [sum(len(w) for w in ws) for ws in syl]
        cf = {sum(fc[:i + 1]) for i in range(len(fc))}
        ct = {sum(tc[:i + 1]) for i in range(len(tc))}
        if sum(fc) == sum(tc) and (cf <= ct or ct <= cf):
            flat, out, i = [x for seg in segs for x in seg], [], 0
            for c in tc:
                out.append(flat[i:i + c]); i += c
            return out, "regrouped"
        return None, f"different line count ({len(syl)} vs French {len(segs)}; {sum(tc)} vs {sum(fc)} syllables)"
    out, kind = [], "exact"
    for li, (fs, words) in enumerate(zip(segs, syl)):
        nt = sum(len(w) for w in words)
        if nt == len(fs):
            out.append(fs); continue
        if nt < len(fs):
            return None, f"line {li + 1}: {nt} syllables for {len(fs)} French notes (would need a melisma choice)"
        extra = []
        for bi in sorted({s["block"] for s in fs}):
            inb = [s for s in fs if s["block"] == bi]
            lo, hi = min(s["cx"] for s in inb), max(s["cx"] for s in inb)
            for x in union_x(blocks[bi]):
                if lo + 2 < x < hi - 2 and all(abs(x - s["cx"]) >= 2 for s in inb):
                    t = inb[0]
                    extra.append(dict(t, t="", cx=x, x0=x, x1=x, block=bi, extra=True))
        if len(fs) + len(extra) != nt:
            return None, f"line {li + 1}: {nt} syllables for {len(fs)} French notes (+{len(extra)} notes sung in other verses)"
        out.append(sorted(fs + extra, key=lambda s: (s["block"], s["cx"])))
        kind = "union"
    return out, kind


# ---------------------------------------------------------------- typesetting
FONT, FONT_B, FONT_I = "Times-Roman", "Times-Bold", "Times-Italic"
MAX_SHIFT = 3.5     # pt a syllable may sit right of its note centre to avoid touching the previous one


_FONTS = {}


def tlen(fitz, t, size, font=FONT):
    """Advance width with the real Times metrics (fitz.get_text_length gives width 0 to non-ASCII letters
    such as ä ö ü ß, which made umlaut syllables overlap)."""
    key = {FONT: "tiro", FONT_B: "tibo", FONT_I: "tiit"}[font]
    if key not in _FONTS:
        _FONTS[key] = fitz.Font(key)
    return _FONTS[key].text_length(latin1(t), fontsize=size)


def extender_end(block, slot):
    """End x of a French extender line starting right after this French syllable, else None."""
    best = None
    for a, b, y in block["lines"]:
        if slot["x1"] - 1 <= a <= slot["x1"] + 5 and b - a > 5:
            best = max(best or 0, b)
    return best


def place_underlay(fitz, pages, blocks, slots, syl, W):
    """Insert verse 1. Returns list of placed items for QA, or raises QAFail."""
    items = []            # per syllable: page, block, x0, x1, y, size, text, word_end, line, extender_to
    for li, (fs, words) in enumerate(zip(slots, syl)):
        flat = [(w, k) for w in words for k in range(len(w))]
        for (w, k), s in zip(flat, fs):
            items.append({"page": blocks[s["block"]]["page"], "block": s["block"], "cx": s["cx"], "y": s["by"],
                          "size": s["size"], "t": w[k], "word_end": k == len(w) - 1, "line": li, "fr": s})
    byblock = collections.defaultdict(list)
    for it in items:
        byblock[it["block"]].append(it)
    for bi, row in byblock.items():
        row.sort(key=lambda it: it["cx"])
        size = row[0]["size"]
        for f in (1.0, 0.95, 0.9, 0.85):
            sz = round(size * f, 2)
            for it in row:
                core = it["t"].rstrip(",.;:!?\"'")
                wc = tlen(fitz, core, sz)
                it["x0"] = it["cx"] - wc / 2
                it["x1"] = it["x0"] + tlen(fitz, it["t"], sz)
                it["sz"] = sz
            # a syllable that would touch its left neighbour is pushed right (as LilyPond does when it
            # widens a measure), by at most MAX_SHIFT pt off its note centre
            shift_ok = True
            for a_, b_ in zip(row, row[1:]):
                d = a_["x1"] + 1.2 - b_["x0"]
                if d > 0:
                    b_["x0"] += d; b_["x1"] += d
                    if b_["x0"] + tlen(fitz, b_["t"].rstrip(",.;:!?\"'"), sz) / 2 - b_["cx"] > MAX_SHIFT:
                        shift_ok = False
            if shift_ok:
                break
        else:
            raise QAFail(f"syllables overlap on a row of page {row[0]['page'] + 1} even at 85 % size and {MAX_SHIFT} pt shift")
        if row[0]["x0"] < 15 or row[-1]["x1"] > W - 8:
            raise QAFail("underlay outside the page")
    # verse numbers ("1." where the French stack had them)
    for bi in byblock:
        for x, y, t, sz in blocks[bi]["vno"]:
            if t.startswith("1"):
                first = min(byblock[bi], key=lambda it: it["cx"])
                if x + tlen(fitz, "1.", sz, FONT_B) < first["x0"] - 1:
                    pages[blocks[bi]["page"]].insert_text((x, y), "1.", fontname=FONT_B, fontsize=sz)
    seq = sorted(items, key=lambda it: (it["block"], it["cx"]))
    for i, it in enumerate(seq):
        pg = pages[it["page"]]
        pg.insert_text((it["x0"], it["y"]), latin1(it["t"]), fontname=FONT, fontsize=it["sz"])
        nxt = seq[i + 1] if i + 1 < len(seq) else None
        yline = it["y"] - it["sz"] * 0.28
        if not it["word_end"] and not it["t"].endswith("-"):
            if nxt and nxt["block"] == it["block"]:
                g0, g1 = it["x1"], nxt["x0"]
                L = min(3.2, g1 - g0 - 1.4)              # shorter hyphen in a tight gap, none below 1.4 pt
                if L >= 1.4:
                    m = (g0 + g1) / 2
                    pg.draw_line((m - L / 2, yline), (m + L / 2, yline), width=0.45)
            else:                                      # word continues on the next system
                if it["x1"] + 5 < pg.rect.width - 8:
                    pg.draw_line((it["x1"] + 1.4, yline), (it["x1"] + 4.6, yline), width=0.45)
        elif it["word_end"] and not it["fr"].get("extra"):
            end = extender_end(blocks[it["block"]], it["fr"])
            if end:
                if nxt and nxt["block"] == it["block"]:
                    end = min(end, nxt["x0"] - 1.5)
                if end - it["x1"] > 3:
                    pg.draw_line((it["x1"] + 1, it["y"] + 0.6), (end, it["y"] + 0.6), width=0.5)
    return items


def wrap(fitz, text, size, width, font=FONT):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if cur and tlen(fitz, t, size, font) > width:
            lines.append(cur); cur = w
        else:
            cur = t
    if cur:
        lines.append(cur)
    return lines


def verse_blocks(fitz, verses, size, colw):
    """-> list of (height, [(dx, text, font)...]) per verse; numbered first line, 'Refrain:' in italic."""
    lh = size * 1.22
    out = []
    for v in verses:
        v = clean_text(v).strip()
        m = re.match(r"^(\d+)\.\s*", v)
        num = m.group(1) + "." if m else ""
        body = v[m.end():] if m else v
        rows = []
        for li, l in enumerate(x.strip() for x in body.split("\n")):
            if not l:
                continue
            if LABEL.fullmatch(l):
                rows.append((12, "Refrain:", FONT_I)); continue
            for k, part in enumerate(wrap(fitz, l, size, colw - 18)):   # continuation lines indented 6 pt more
                rows.append((12 + (6 if k else 0), part, FONT))
        if num:
            rows.insert(0, (0, num, FONT_B))
        out.append((lh * (len(rows) - (1 if num else 0)) + lh * 0.6, rows))
    return out


def layout_verses(fitz, doc, last_index, verses, size, top_y):
    """Verses 2..n below the music on the last page if they fit (one full-width column, else two columns),
    otherwise on appended pages of the same size (again one column if it fits, else two)."""
    W, H = doc[0].rect.width, doc[0].rect.height
    mx, gut = 40, 16
    lh = size * 1.22

    def columns(vb, avail):
        cols, cur, h = [], [], 0
        for b in vb:
            if b[0] > avail:
                return None
            if cur and h + b[0] > avail:
                cols.append(cur); cur, h = [], 0
            cur.append(b); h += b[0]
        if cur:
            cols.append(cur)
        return cols

    def plan(avail):
        """-> (ncols per page, colw, cols) or None; prefers one column."""
        for per_page in (1, 2):
            colw = (W - 2 * mx - gut * (per_page - 1)) / per_page
            cols = columns(verse_blocks(fitz, verses, size, colw), avail)
            if cols:
                return per_page, colw, cols
        return None

    avail = H - 24 - top_y
    p = plan(avail) if avail > 3 * lh else None
    if p and len(p[2]) <= p[0]:
        per_page, colw, cols = p
        pages = [(last_index, top_y, cols)]
    else:
        p = plan(H - 64)
        if p is None:
            raise QAFail("a verse is taller than a page")
        per_page, colw, cols = p
        pages = []
        for k in range(0, len(cols), per_page):
            doc.new_page(width=W, height=H)
            pages.append((len(doc) - 1, 40, cols[k:k + per_page]))
    for pno, y0, cs in pages:
        pg = doc[pno]                  # fetch by number: page objects from new_page go stale after the next one
        for ci, col in enumerate(cs):
            x = mx + ci * (colw + gut)
            y = y0 + size
            for h, rows in col:
                yy = y
                for dx, t, f in rows:
                    if f == FONT_B and re.fullmatch(r"\d+\.", t):
                        pg.insert_text((x, yy), t, fontname=FONT_B, fontsize=size)
                        continue
                    pg.insert_text((x + dx, yy), latin1(t), fontname=f, fontsize=size)
                    yy += lh
                y += h


class QAFail(Exception):
    pass


def readback(page):
    """(underlay/verse) text we inserted: base-14 Times spans, in content-stream order."""
    out = []
    for b in page.get_text("dict", sort=False)["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if s["font"] in ("Times-Roman", "Times-Italic"):
                    out.append(s)
    return out


# ---------------------------------------------------------------- main
def load_notes_only():
    spec = importlib.util.spec_from_file_location("notes_only", os.path.join(HERE, "build-notes-only.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def build_one(fitz, no, n, lang, src_path, fr_v1, verses, out_dir, a, report):
    doc0 = fitz.open(src_path)
    segs, blocks, why = french_lines(n, doc0, fr_v1)
    if why:
        return None, why, None
    syl = [syllabify_line(l, lang) for l in verse_lines(verses[0])]
    slots, kind = gate(segs, blocks, syl)
    if slots is None:
        return None, kind, None
    if a.measure_only:
        return 0, None, kind
    doc = fitz.open(src_path)
    keep = []
    for i, pg in enumerate(doc, 1):
        if no.music_count(pg) == 0 and any(no.music_count(q) > 0 for q in doc):
            continue
        no.strip_lyrics(fitz, pg, i, True, True)
        keep.append(i - 1)
    if any(b["page"] not in keep for b in blocks):
        raise QAFail("lyrics on a dropped page")
    doc.select(keep)
    remap = {old: new for new, old in enumerate(keep)}
    for b in blocks:
        b["page"] = remap[b["page"]]
    W = doc[0].rect.width
    items = place_underlay(fitz, doc, blocks, slots, syl, W)
    last = len(doc) - 1
    pg = doc[last]
    ys = [s["bbox"][3] for s in no.spans(pg) if s["text"].strip()] + [d["rect"].y1 for d in pg.get_drawings()]
    top = max(ys) + 14 if ys else 40
    size = blocks[0]["rows"][0][0]["size"] if blocks else 8.6
    rest = verses[1:]
    if rest:
        layout_verses(fitz, doc, last, rest, round(size, 1), top)
    # ---- QA read-back
    under, text = [], []
    for p in doc:
        for s in readback(p):
            is_text = p.number > last or (p.number == last and s["bbox"][1] >= top - 2)
            (text if is_text else under).append(s)
        for s in readback(p):
            r = s["bbox"]
            if r[0] < 0 or r[1] < 0 or r[2] > p.rect.width or r[3] > p.rect.height:
                raise QAFail(f"text outside the page: {s['text']!r}")
    # independent overlap check on the rendered glyph boxes of the underlay (per baseline)
    for p in doc:
        if p.number > last:
            continue
        rows = collections.defaultdict(list)
        for b in p.get_text("rawdict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    if s["font"] == "Times-Roman" and not (p.number == last and s["bbox"][1] >= top - 2):
                        for c in s["chars"]:
                            if not c["c"].isspace():
                                rows[round(c["origin"][1])].append(c["bbox"])
        for y, cs in rows.items():
            cs.sort(key=lambda r: r[0])
            for r0, r1 in zip(cs, cs[1:]):
                if r1[0] < r0[2] - 0.3:
                    raise QAFail(f"glyphs overlap on page {p.number + 1} at y={y}")
    want_u = norm_letters("".join(verse_lines(verses[0])))
    got_u = norm_letters("".join(s["text"] for s in under))
    if got_u != want_u:
        raise QAFail(f"underlay read-back differs from verse 1 ({len(got_u)} vs {len(want_u)} letters)")
    want_t = norm_letters("".join(re.sub(r"^\s*\d+\.", "", clean_text(v)) for v in rest))
    got_t = norm_letters("".join(s["text"] for s in text))
    if got_t != want_t:
        raise QAFail(f"verse-text read-back differs ({len(got_t)} vs {len(want_t)} letters)")
    for li, words in enumerate(syl):
        placed = "".join(it["t"] for it in items if it["line"] == li)
        if placed != clean_text(verse_lines(verses[0])[li]).replace(" ", ""):
            raise QAFail(f"line {li + 1}: placed syllables do not rebuild the line")
    if a.pdf_out:
        os.makedirs(os.path.join(a.pdf_out, lang), exist_ok=True)
        doc.save(os.path.join(a.pdf_out, lang, f"{n:03d}.pdf"))
    k = 0
    for k, p in enumerate(doc, 1):
        z = a.width / p.rect.width
        pix = p.get_pixmap(matrix=fitz.Matrix(z, z), colorspace=fitz.csGRAY)
        pix.save(os.path.join(out_dir, f"{n:03d}-{k}.jpg"), jpg_quality=a.quality)
    for f in os.listdir(out_dir):
        m = re.fullmatch(rf"{n:03d}-(\d+)\.jpg", f)
        if m and int(m.group(1)) > k:
            os.remove(os.path.join(out_dir, f))
    return k, None, kind


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--langs", default="en,de")
    ap.add_argument("--only", default="all")
    ap.add_argument("--width", type=int, default=1000)
    ap.add_argument("--quality", type=int, default=72)
    ap.add_argument("--report", help="write per hymn / language result JSON here")
    ap.add_argument("--measure-only", action="store_true", help="gate only, no images, manifest untouched")
    ap.add_argument("--pdf-out", help="also save the built PDFs here (QA)")
    a = ap.parse_args()
    import fitz
    no = load_notes_only()
    songs = {L: {s["song_number"]: s for s in json.load(open(os.path.join(ROOT, "src", f"songs_{L}.json")))}
             for L in ["fr"] + a.langs.split(",")}
    todo = list(range(1, 272)) if a.only == "all" else sorted(int(x) for x in a.only.split(","))
    man = json.load(open(MANIFEST)) if os.path.exists(MANIFEST) else {"baseUrl": BASE_URL, "sets": {}}
    report = {}
    for lang in a.langs.split(","):
        out_dir = os.path.join(ROOT, "web", "scores", f"{lang}-full")
        os.makedirs(out_dir, exist_ok=True)
        pages = man["sets"].setdefault(f"{lang}-full", {"pages": {}})["pages"]
        if a.only == "all" and not a.measure_only:
            pages.clear()
        for n in todo:
            src = os.path.join(a.pdf_dir, "fr", f"{n:03d}.pdf")
            try:
                k, why, kind = build_one(fitz, no, n, lang, src, songs["fr"][n]["verses"][0], songs[lang][n]["verses"], out_dir, a, report)
            except (QAFail, no.SafetyFail) as e:
                k, why, kind = None, f"QA: {e}", None
            report.setdefault(lang, {})[n] = {"ok": why is None, "kind": kind, "reason": why, "pages": k}
            if not a.measure_only:
                if why is None:
                    pages[str(n)] = k
                else:
                    pages.pop(str(n), None)
                    for f in os.listdir(out_dir):
                        if re.fullmatch(rf"{n:03d}-\d+\.jpg", f):
                            os.remove(os.path.join(out_dir, f))
            print(f"{lang} {n:03d}: {'OK ' + kind + f' {k} pages' if why is None else 'excluded: ' + why}", flush=True)
        man["sets"][f"{lang}-full"]["pages"] = dict(sorted(pages.items(), key=lambda kv: int(kv[0])))
        ok = [n for n, r in report[lang].items() if r["ok"]]
        print(f"{lang}: {len(ok)} of {len(todo)} hymns pass", flush=True)
    if not a.measure_only:
        man["baseUrl"] = BASE_URL
        json.dump(man, open(MANIFEST, "w"), indent=1); open(MANIFEST, "a").write("\n")
    if a.report:
        json.dump(report, open(a.report, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
