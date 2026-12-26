"""Tests for the confidence gate and syllabifier of build-full-scores.py (no PDFs needed).
Run: <venv with pyphen>/bin/python -I scripts/scores/test_build_full_scores.py"""
import importlib.util, os, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("bfs", os.path.join(HERE, "build-full-scores.py"))
bfs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bfs)


def syl(line, lang="de"):
    return ["".join(w) if len(w) == 1 else "-".join(w) for w in bfs.syllabify_line(line, lang)]


def count(line, lang="de"):
    return sum(len(w) for w in bfs.syllabify_line(line, lang))


def slots(block, xs):
    return [{"t": "x", "cx": x, "x0": x - 2, "x1": x + 2, "block": block, "by": 100, "size": 8.6} for x in xs]


class Syllables(unittest.TestCase):
    def test_german_counts(self):
        self.assertEqual(count("Wir nahn, o Gott, Dich zu loben,"), 8)
        self.assertEqual(count("allmächt'ger Schöpfer Du!"), 6)
        self.assertEqual(count("Seele"), 2)
        self.assertEqual(count("neue Treue"), 4)
        self.assertEqual(count("geehrt"), 2)
        self.assertEqual(count("Quelle"), 2)
        self.assertEqual(count("Hallelujah!"), 4)

    def test_english_counts(self):
        self.assertEqual(count("Just as I am, without one plea,", "en"), 8)
        self.assertEqual(count("O Lamb of God, I come!", "en"), 6)
        self.assertEqual(count("glories", "en"), 2)

    def test_syllables_rebuild_the_line(self):
        for line in ("allmächt'ger Schöpfer Du!", "Gott-Vater, sei gelobt!", "„Komm!“ – sprach Er."):
            words = bfs.syllabify_line(line, "de")
            self.assertEqual("".join(s for w in words for s in w), bfs.clean_text(line).replace(" ", ""))
        self.assertIn("mächt'", bfs.syllabify_line("allmächt'ger", "de")[0])

    def test_verse_lines_labels_and_repeats(self):
        v = "1. Eins zwei\nRefrain:\nA b (bis)\n:/: c d :/:"
        self.assertEqual(bfs.verse_lines(v), ["Eins zwei", "A b", "A b", "c d c d"])


class Gate(unittest.TestCase):
    def test_exact(self):
        segs = [slots(0, [10, 20, 30]), slots(0, [40, 50])]
        out, kind = bfs.gate(segs, [{"rows": []}], [[["a"], ["b", "c"]], [["d", "e"]]])
        self.assertEqual(kind, "exact"); self.assertEqual([len(x) for x in out], [3, 2])

    def test_fewer_syllables_rejected(self):
        out, why = bfs.gate([slots(0, [10, 20, 30])], [{"rows": []}], [[["a"], ["b"]]])
        self.assertIsNone(out); self.assertIn("melisma", why)

    def test_union_extra_note_from_other_verse(self):
        fs = slots(0, [10, 30])
        block = {"rows": [fs, slots(0, [10, 20, 30])]}          # verse 2 sings a note at x=20
        out, kind = bfs.gate([fs], [block], [[["a", "b", "c"]]])
        self.assertEqual(kind, "union"); self.assertEqual([s["cx"] for s in out[0]], [10, 20, 30])

    def test_union_must_match_exactly(self):
        fs = slots(0, [10, 40])
        block = {"rows": [fs, slots(0, [10, 20, 30, 40])]}      # two candidate notes for one extra syllable
        out, why = bfs.gate([fs], [block], [[["a", "b", "c"]]])
        self.assertIsNone(out)

    def test_regrouped_lines(self):
        segs = [slots(0, [1, 2]), slots(0, [3, 4]), slots(0, [5, 6])]
        out, kind = bfs.gate(segs, [{"rows": []}], [[["a", "b"], ["c", "d"]], [["e", "f"]]])   # 4+2 = (2+2)+2
        self.assertEqual(kind, "regrouped"); self.assertEqual([len(x) for x in out], [4, 2])
        out, why = bfs.gate(segs, [{"rows": []}], [[["a", "b", "c"]], [["d", "e", "f"]]])      # 3+3 cuts a line
        self.assertIsNone(out); self.assertIn("line count", why)


if __name__ == "__main__":
    unittest.main()
