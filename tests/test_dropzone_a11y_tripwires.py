"""Tripwire T: sambungan gate<->layout, baseline kontras, kanari pathFill.

Spec: verdict @dara/@banggapupa ronde d9afc27 (bentuk A+B beku), berpijak pada
ARCHITECTURE.md 20.13 (gate, jangkar input[type=file]) + 20.11.11 (rantai daun,
ambang glyph 3:1). Tidak ada nomor section baru: seluruh rujukan menunjuk ke
section yang benar-benar ada di ARCHITECTURE.md.

Kenapa berkas ini ada -- ia TIDAK mengulang penguncian token.
Warna teks `#475569` sudah dikunci di `tests/test_ui_components.py`
(`TestSlate500OnSlate100Pill`, `TestNoStaleHexTextColor`). Yang NOL sebelum T:

    asersi ejaan `stFileUploaderDropzone` yang dibaca scripts/geo_gate.py   0
    asersi rule `... [data-testid=...] svg { color: ... }` di ui/layout.py  0
    asersi `pathFill`                                                       0

Tiga nol itu adalah SAMBUNGAN antara alat ukur dan CSS yang diukur. Selama
sambungan itu terbuka, `geo_gate.py` bisa lulus sembilan lebar sementara
`ui/layout.py` memakai ejaan lain, dan tidak ada satu pun tes yang merah.

Dua ambang, dua himpunan, dilarang dicampur (SC 1.4.3 teks vs SC 1.4.11 glyph):

    FAIL teks : 4.5:1  baseline `{#CBD5E1 separator, 1.419}` -- satu entri, exempt
    GLYPH     : 3.0:1  terendah terukur 3.184; 3.184 < 4.5, jadi salah ambang = merah
"""

import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
GATE = ROOT / "scripts" / "geo_gate.py"
LAYOUT = ROOT / "ui" / "layout.py"

# Literal dirakit, bukan ditulis utuh: berkas ini ikut dipindai asersi A3, dan ia
# tidak boleh menjadi satu-satunya pembawa token usang yang dicarinya sendiri.
STALE_HEX = "#" + "94A3B8"
APPROVED_GLYPH = "#475569"
DZ_BASE_BG = "#FFFFFF"
DZ_HOVER_BG = "#F8F7FF"

TEXT_MIN = 4.5   # WCAG AA SC 1.4.3, teks
GLYPH_MIN = 3.0  # WCAG AA SC 1.4.11, non-teks (glyph ikon)

RULE = re.compile(r"([^{}]*)\{([^{}]*)\}")
# Ejaan dropzone dibaca dari `closest()` yang BERPIJAK pada FIN[0] (input[type=file]),
# bukan setiap `closest('[data-testid=...]')` di gate: `stHorizontalBlock` juga
# di-closest di sana, dan mencampurnya membuat tes menuntut layout.py memuat dua ejaan.
DZ_CLOSEST = re.compile(
    r"""FIN\[0\]\.closest\(\s*'\[data-testid="([^"]+)"\]'\s*\)"""
)
# Deklarasi non-teks dibuang sebelum mencari token teks (ambangnya 3:1, bukan 4.5:1).
NON_TEXT = re.compile(r"(?:border[a-z-]*|background|box-shadow|fill|stroke)\s*:\s*[^;\"']*")


def _rgb(h: str) -> tuple:
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _lin(c: float) -> float:
    c = c / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _lum(h: str) -> float:
    r, g, b = _rgb(h)
    return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)


def ratio(fg: str, bg: str) -> float:
    hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


class TestDropzoneSpellingLinksGateAndLayout(unittest.TestCase):
    """A1 -- ejaan testid dibaca dari geo_gate.py, bukan di-hardcode di tes.

    Kalau ejaan di-hardcode, tes tetap hijau saat kedua berkas bergerak bersama
    ke ejaan yang sama-sama salah. Sumber kebenaran = apa yang benar-benar
    di-`closest()` oleh probe.
    """

    def _gate_testids(self) -> list:
        found = DZ_CLOSEST.findall(GATE.read_text(encoding="utf-8"))
        self.assertTrue(
            found,
            "geo_gate.py tidak lagi memakai closest('[data-testid=...]') pada "
            "input[type=file]; tripwire T kehilangan sumber ejaan dan jadi buta",
        )
        return found

    def test_layout_spelling_matches_gate(self):
        found = self._gate_testids()
        self.assertEqual(
            len(set(found)), 1,
            f"geo_gate.py memakai lebih dari satu ejaan dropzone: {sorted(set(found))}",
        )
        tid = found[0]
        layout = LAYOUT.read_text(encoding="utf-8")
        self.assertIn(
            f'data-testid="{tid}"', layout,
            f"ui/layout.py tidak menyebut ejaan yang dibaca geo_gate.py: {tid!r}",
        )
        # Ejaan mati yang pernah hidup di repo (defect 1161270) tidak boleh kembali.
        self.assertNotIn(
            "stFileUploadDropzone", layout,
            "ejaan mati stFileUploadDropzone kembali ke ui/layout.py",
        )

    def test_tripwire_has_teeth(self):
        """Ejaan yang tidak dipakai gate wajib tidak lolos pencocokan."""
        tid = self._gate_testids()[0]
        stale_rule = 'section[data-testid="stFileUploadDropzone"] { color: #475569; }'
        self.assertNotIn(f'data-testid="{tid}"', stale_rule)


class TestDropzoneGlyphRule(unittest.TestCase):
    """A2 -- selektor kita wajib berakhir `svg` di dalam dropzone, dan wajib mengecat.

    `section` telanjang sudah rgb(15,23,42); rule yang mengenai `section` akan
    mengecat teks instruksi, bukan cuma glyph. Jadi akhir selektor adalah bagian
    dari kontrak, bukan detail gaya penulisan.
    """

    def _rules(self) -> list:
        return [(s.strip(), b) for s, b in RULE.findall(LAYOUT.read_text(encoding="utf-8"))]

    def test_svg_rule_ends_at_svg_inside_dropzone(self):
        tid = DZ_CLOSEST.findall(GATE.read_text(encoding="utf-8"))[0]
        hits = [
            (s, b) for s, b in self._rules()
            if f'data-testid="{tid}"' in s and s.endswith("svg")
        ]
        self.assertEqual(
            len(hits), 1,
            f"rule svg dropzone wajib tepat satu, dapat {len(hits)}: {[s for s, _ in hits]}",
        )
        _sel, body = hits[0]
        m = re.search(r"color\s*:\s*(#[0-9A-Fa-f]{6})", body)
        self.assertIsNotNone(m, f"rule svg dropzone tidak menyatakan warna teks: {body!r}")
        glyph = m.group(1)
        self.assertEqual(
            glyph.upper(), APPROVED_GLYPH,
            f"glyph dropzone diaudit sebagai {APPROVED_GLYPH}, bukan {glyph}",
        )
        # Ambang SC 1.4.11 untuk glyph, DAN hover wajib ikut: hover #F8F7FF adalah
        # satu-satunya jalur yang memindahkan warna tanpa menggeser dzH.
        for bg in (DZ_BASE_BG, DZ_HOVER_BG):
            with self.subTest(bg=bg):
                got = ratio(glyph, bg)
                self.assertGreaterEqual(
                    got, GLYPH_MIN,
                    f"glyph {glyph} di atas {bg} = {got:.3f} < {GLYPH_MIN}:1 (SC 1.4.11)",
                )


class TestNoStaleSlate400(unittest.TestCase):
    """A3 -- nol literal usang di seluruh *.py, setelah deklarasi non-teks dibuang."""

    SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", "node_modules", "models"}

    def _py_files(self) -> list:
        out = []
        for p in ROOT.rglob("*.py"):
            if self.SKIP_DIRS & set(p.relative_to(ROOT).parts):
                continue
            out.append(p)
        return out

    def test_scan_is_not_blind(self):
        files = self._py_files()
        self.assertGreaterEqual(
            len(files), 10, f"pemindaian hanya menyentuh {len(files)} berkas *.py -- buta"
        )
        rels = {str(p.relative_to(ROOT)) for p in files}
        for required in ("app.py", "ui/layout.py", "ui/components.py"):
            self.assertIn(required, rels, f"{required} tidak ikut dipindai")

    def test_zero_stale_hex_as_text_declaration(self):
        offenders = []
        for p in self._py_files():
            text_only = NON_TEXT.sub("", p.read_text(encoding="utf-8")).upper()
            if STALE_HEX in text_only:
                offenders.append(str(p.relative_to(ROOT)))
        self.assertEqual(
            offenders, [],
            f"{STALE_HEX} masih dipakai sebagai warna teks di {offenders} "
            "(SC 1.4.3 butuh 4.5:1; token itu 2.451:1 di atas #FFFFFF)",
        )

    def test_tripwire_has_teeth(self):
        poisoned = '<span style="font-size:0.72rem;color: ' + STALE_HEX + ';">x</span>'
        self.assertIn(STALE_HEX, NON_TEXT.sub("", poisoned))
        allowed = '<div style="border-left: 1px solid ' + STALE_HEX + ';"></div>'
        self.assertNotIn(
            STALE_HEX, NON_TEXT.sub("", allowed),
            "deklarasi non-teks (ambang 3:1) tidak boleh ikut dilarang",
        )


class TestContrastBaselineTwoSets(unittest.TestCase):
    """B -- dua himpunan, dua ambang. Dicampur = baseline salah tebal.

    Himpunan `FAIL` teks dibekukan pada `d9afc27`: SATU entri exempt. Entri exempt
    didefinisikan sebagai rasio DI BAWAH ambangnya sendiri -- kalau ia lolos 4.5:1,
    ia bukan exempt, ia lolos, dan menyebutnya exempt adalah kebohongan pengukuran.
    """

    TEXT_FAIL = {"#CBD5E1": ("#F8FAFC", 1.419)}   # separator glyph, bukan teks konten
    GLYPH_LOWEST = 3.184                          # putih di atas gradien, terukur gate

    def test_text_fail_set_is_exactly_one_exempt_entry(self):
        self.assertEqual(len(self.TEXT_FAIL), 1, "baseline FAIL teks beku: tepat satu entri")
        for hexv, (bg, frozen) in self.TEXT_FAIL.items():
            got = ratio(hexv, bg)
            with self.subTest(hex=hexv, bg=bg):
                self.assertAlmostEqual(
                    got, frozen, delta=0.002,
                    msg=f"{hexv} di atas {bg} = {got:.4f}, baseline beku {frozen}",
                )
                self.assertLess(
                    got, TEXT_MIN,
                    f"{hexv} di atas {bg} = {got:.3f} lolos {TEXT_MIN}:1 -- "
                    "entri yang lolos tidak boleh berada di himpunan exempt",
                )

    def test_approved_glyph_is_not_in_exempt_set(self):
        self.assertGreaterEqual(ratio(APPROVED_GLYPH, "#F8FAFC"), TEXT_MIN)
        self.assertNotIn(APPROVED_GLYPH, self.TEXT_FAIL)

    def test_glyph_threshold_never_conflated_with_text(self):
        self.assertNotEqual(GLYPH_MIN, TEXT_MIN, "dua himpunan, dua ambang: wajib beda")
        self.assertGreaterEqual(
            self.GLYPH_LOWEST, GLYPH_MIN,
            f"glyph terendah {self.GLYPH_LOWEST} di bawah {GLYPH_MIN}:1 (SC 1.4.11)",
        )
        # Gigi: kalau angka ini pernah >= 4.5, dua ambang tidak bisa dibedakan lagi
        # dan tes ini berhenti menjaga apa pun.
        self.assertLess(
            self.GLYPH_LOWEST, TEXT_MIN,
            f"glyph terendah {self.GLYPH_LOWEST} >= {TEXT_MIN}: ambang 3:1 dan 4.5:1 "
            "tidak lagi bisa dibedakan oleh baseline ini",
        )


class TestPathFillCanary(unittest.TestCase):
    """B (kanari) -- no-op masa depan yang muncul SEBELUM suite merah.

    Glyph mewarisi warna lewat `fill: currentColor` dari `color` svg, jadi
    `getComputedStyle(path).fill` hari ini `none`. Kalau Streamlit memindahkan
    warna ke atribut literal pada `path`, rule kita jadi no-op tanpa satu pun
    `dzH`/`gapToDz` bergeser -- `pathFill` berubah dari `none` adalah satu-satunya
    gejala yang lebih dulu. Instrumen ini WAJIB ada di gate; tanpa itu kanari cuma
    niat, bukan pengukuran.
    """

    CANARY = ("none", "rgb(71,85,105)")

    @staticmethod
    def canary_ok(path_fill, svg_fill) -> bool:
        return path_fill == "none" and svg_fill == "rgb(71,85,105)"

    def test_instrument_exists_in_gate(self):
        src = GATE.read_text(encoding="utf-8")
        for needle in (
            "pathFill:",
            "svgFill:",
            "getComputedStyle(p).fill",
            "getComputedStyle(s).fill",
        ):
            with self.subTest(needle=needle):
                self.assertIn(needle, src, f"kanari tidak terukur: {needle!r} hilang dari gate")

    def test_canary_has_teeth(self):
        self.assertTrue(self.canary_ok(*self.CANARY))
        for bad in (
            ("none", "rgb(136,176,215)"),
            ("rgb(136,176,215)", "rgb(136,176,215)"),
            ("none", None),
            (None, None),
        ):
            with self.subTest(bad=bad):
                self.assertFalse(
                    self.canary_ok(*bad),
                    f"kanari hijau pada keadaan yang justru cacat: {bad}",
                )


if __name__ == "__main__":
    unittest.main()
