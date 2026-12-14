"""Kontrak segmented control: pin versi Streamlit + tripwire CSS yang pernah gagal.

Konteks (kenapa berkas ini ada):

    PR #18  selector `div[data-testid="stRadio"][data-baseweb="radio"]`
            -> `data-baseweb` hanya ada di <label>, container rule tidak pernah match
    PR #19  perbaikan selector (1 baris), lolos
    PR #20  `display: none` pada input radio membunuh tab order (WCAG 2.1.1)
    PR #22  desain iOS-pill diganti Material 3 filled segmented button

Tiga kegagalan itu semuanya tidak terlihat dari diff CSS. Dua di antaranya tidak
terlihat dari tes mana pun di repo ini. Berkas ini menutup celah yang bisa
ditutup secara statis:

    asersi pin versi streamlit                                    0  -> 1
    asersi input radio TIDAK `display: none` (tab order)          0  -> 1
    asersi selector container tanpa `data-baseweb` di wrapper     0  -> 1
    asersi rule focus-visible ada (WCAG 2.4.7)                    0  -> 1
    asersi tidak pakai `:has()` pada rule radio (kompat)          0  -> 1

Yang TIDAK bisa dibuktikan berkas ini: apakah selector benar-benar mengenai DOM
Streamlit yang berjalan. Itu butuh computed style nyata (lihat scripts/ dan
matriks gate di PR #18-#20). Tripwire statis di sini menjaga kontrak teksnya,
bukan menggantikan pengukuran browser.
"""

import ast
import io
import pathlib
import re
import tokenize
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "ui" / "layout.py"
COMPONENTS = ROOT / "ui" / "components.py"
THEME = ROOT / "theme.css"
REQS = ROOT / "requirements.txt"

# Guard scoping hanya memindai berkas-berkas ini. CSS radio yang ditulis di luar
# daftar (mis. blok `unsafe_allow_html=True` baru) tidak tertangkap -- perluas
# daftar saat menambah tempat styling.
SCAN_TARGETS = (LAYOUT, THEME, COMPONENTS)

# Streamlit dipin karena styling ini menyentuh internal DOM, bukan API publik.
PINNED = "1.50.0"

RADIO = 'div[data-testid="stRadio"]'

# Semua rule segmented di-scope ke satu widget (st.container(key=...) -> kelas
# `st-key-<key>`). Tanpa scope, `flex:1 1 0` + `white-space:nowrap` +
# `overflow:hidden` memotong label panjang di radio lain: model_mode (4 opsi,
# label ~200px) dan chosen_split (3 opsi).
SCOPE = ".st-key-upload_mode_seg"
SCOPE_KEY = "upload_mode_seg"

# Sejak pill yang sama dipakai radio Arsitektur (tab Analisis Model Tunggal),
# rule segmented memakai satu selector `:is(...)` untuk dua scope. Bukan
# kerapian: guard "tepat satu rule per selector" merah kalau CSS diduplikasi,
# dan dua salinan pasti melenceng saat angka pill berikutnya berubah -- bug
# yang sudah terjadi antara PR #22 dan #25.
BACKBONE_SCOPE = ".st-key-backbone_seg"
BACKBONE_KEY = "backbone_seg"
SCOPES = (SCOPE, BACKBONE_SCOPE)
SCOPE_SEL = f":is({', '.join(SCOPES)})"

# Batas token: `.st-key-upload_mode_segX` / `.st-key-upload_mode_seg2` BUKAN
# scope. Pencocokan substring (`startswith`, `in`) meloloskan typo satu karakter
# dan rename kelas, padahal efeknya CSS match nol elemen sementara suite hijau --
# persis kelas kegagalan PR #18 yang berkas ini dibuat untuk mencegah.
SCOPE_RE = re.compile(r"(?:" + re.escape(SCOPE_SEL) + "|" + re.escape(SCOPE)
                       + r"(?![A-Za-z0-9_-]))")

RULE = re.compile(r"([^{}]*)\{([^{}]*)\}", re.S)


def rules():
    """(selector, body) untuk setiap rule CSS di ui/layout.py.

    Komentar sebelum rule ikut tertangkap regex `[^{}]*`, jadi harus dibuang
    dulu -- kalau tidak, kata "label" di komentar membuat filter selector
    meleset dan rule container dianggap tidak ada.
    """
    out = []
    for sel, body in RULE.findall(LAYOUT.read_text(encoding="utf-8")):
        out.append((re.sub(r"/\*.*?\*/", "", sel, flags=re.S).strip(), body))
    return out


def media_rules():
    """(media_query, selector, body) untuk rule yang dibungkus `@media`.

    `rules()` memotong pada kurung kurawal pertama, jadi ia melihat isi blok
    `@media` sebagai rule biasa dan konteks media-nya hilang -- tes yang cuma
    pakai `rules()` akan hijau walau rule narrow-viewport tidak pernah aktif
    (mis. media query ditulis `max-width: 60px`). Di sini blok media dilacak
    lewat keseimbangan kurung kurawal supaya kondisinya ikut diuji.
    """
    css = LAYOUT.read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r"@media\s*\(([^{}]*)\)\s*\{", css):
        depth, i = 1, m.end()
        while i < len(css) and depth:
            if css[i] == "{":
                depth += 1
            elif css[i] == "}":
                depth -= 1
            i += 1
        inner = css[m.end():i - 1]
        for sel, body in RULE.findall(inner):
            sel = re.sub(r"/\*.*?\*/", "", sel, flags=re.S).strip()
            out.append((m.group(1).strip(), sel, body))
    return out


def radio_rules():
    return [(s, b) for s, b in rules() if RADIO in s]


def selector_parts(sel: str):
    """Pecah selector group di koma level 0 saja.

    `:is(.a, .b)` membawa koma di dalam kurung. `sel.split(",")` memecahnya jadi
    potongan yang tidak lagi diawali scope, dan guard scoping merah palsu pada
    selector yang justru benar -- jebakan yang sama bentuknya dengan komentar
    CSS yang mencemari assertion negatif di PR #25.
    """
    parts, depth, cur = [], 0, ""
    for ch in sel:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def strip_comments(text: str, suffix: str) -> str:
    """Buang komentar CSS/Python, JANGAN buang string.

    Jebakan yang sudah kena tiga kali di PR ini:
      * `/* ... */` ikut tertangkap regex rule dan mencemari selector
      * komentar `#` berisi contoh selector -> guard merah palsu -> guard dimatikan
      * regex triple-quote yang salah makan seluruh isi berkas -> guard hijau
        selamanya karena memindai kekosongan. CSS segmented di `ui/layout.py`
        HIDUP di dalam string triple-quote `st.markdown`, jadi string tidak boleh
        disentuh sama sekali.

    Docstring dibuang lewat `ast` (rentang baris presisi), komentar `#` lewat
    `tokenize` (posisi kolom), jadi `#` di dalam string CSS tidak ikut terpotong.
    """
    if suffix == ".css":
        return re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    if suffix != ".py":
        return text
    try:
        tree = ast.parse(text)
    except SyntaxError:  # pragma: no cover - berkas repo selalu valid
        return text
    lines = text.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            body = getattr(node, "body", None) or []
            first = body[0] if body else None
            if (isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant)
                    and isinstance(first.value.value, str)):
                for i in range(first.lineno - 1, (first.end_lineno or first.lineno)):
                    lines[i] = ""
    stripped = "\n".join(lines)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(stripped).readline))
    except tokenize.TokenError:  # pragma: no cover
        return stripped
    buf = stripped.splitlines()
    for tok in toks:
        if tok.type == tokenize.COMMENT:
            row, col = tok.start
            buf[row - 1] = buf[row - 1][:col]
    return "\n".join(buf)


def unscoped_radio_lines(path: pathlib.Path) -> list:
    """Baris selector radio (`RADIO`) yang tidak diawali token scope persis."""
    css = strip_comments(path.read_text(encoding="utf-8"), path.suffix)
    hits = []
    for ln in css.splitlines():
        if RADIO in ln and not SCOPE_RE.search(ln):
            hits.append(ln.strip())
    return hits


def container_problems(selector: str) -> list:
    """Wrapper `div[data-testid="stRadio"]` tidak punya `data-baseweb`.

    Rule yang menempelkan `[data-baseweb="radio"]` ke wrapper tidak akan pernah
    match -- itu persis bug PR #18. Container = elemen `stRadio` itu sendiri.
    """
    bad = []
    if "[data-baseweb" in selector.split(">")[0]:
        bad.append("data-baseweb menempel di wrapper stRadio (tidak ada di DOM)")
    if 'div[role="radiogroup"]' not in selector:
        bad.append("rule container tidak menargetkan div[role=radiogroup]")
    return bad


def sr_only_problems(body: str) -> list:
    """Input radio wajib sr-only, bukan `display: none`.

    `display: none` mengeluarkan input dari tab order dan accessibility tree:
    panah kiri/kanan mati, Tab tidak pernah berhenti di group (WCAG 2.1.1).
    """
    bad = []
    flat = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    if re.search(r"display\s*:\s*none", flat):
        bad.append("display:none mengeluarkan input dari tab order (WCAG 2.1.1)")
    for prop in ("opacity: 0", "position: absolute", "width: 1px", "height: 1px"):
        if prop.replace(" ", "") not in flat.replace(" ", ""):
            bad.append(f"properti sr-only hilang: {prop}")
    if "pointer-events: none" not in flat.replace("  ", " "):
        # pointer-events:none wajib: input 1px absolut tidak boleh menutupi area klik
        bad.append("pointer-events:none hilang -- input 1px bisa menutupi area klik")
    return bad


def focus_ring_problems(selector: str, body: str) -> list:
    bad = []
    if "focus-visible" not in selector:
        bad.append("rule fokus tidak memakai :focus-visible (pointer user ikut kena kalau :focus-within)")
    if "~" not in selector:
        bad.append("rule fokus tidak memakai sibling combinator (input mendahului div pill)")
    if ":has(" in selector:
        bad.append(":has() tidak didukung Firefox <121 / Chrome <105 / Safari <15.4")
    flat = body.replace("  ", " ")
    if "outline: 3px solid" not in flat:
        bad.append("outline 3px solid hilang (WCAG 2.4.7 butuh indikator fokus)")
    if "#0F172A" not in flat:
        bad.append("warna outline bukan #0F172A -- harus kontras di atas putih DAN primary")
    if "outline-offset: -3px" not in flat:
        bad.append("outline wajib inset: container overflow:hidden memotong ring keluar")
    return bad


class TestStreamlitVersionPinned(unittest.TestCase):
    """Pin eksplisit: parity localhost <-> cloud harus bisa ditegakkan."""

    def test_requirements_pin_exact(self):
        text = REQS.read_text(encoding="utf-8")
        line = [ln for ln in text.splitlines() if ln.strip().startswith("streamlit")]
        self.assertEqual(len(line), 1, f"entri streamlit harus tepat satu: {line}")
        spec = line[0].split("#")[0].strip()
        self.assertEqual(
            spec, f"streamlit=={PINNED}",
            f"streamlit harus dipin eksak, dapat {spec!r}. "
            "Segmented control bergantung pada internal DOM; rentang versi bebas "
            "membuat klaim DONE hanya berlaku untuk environment yang diukur.",
        )

    def test_pin_has_teeth(self):
        for bad in ("streamlit>=1.30.0", "streamlit>=1.50.0", "streamlit", "streamlit~=1.50"):
            with self.subTest(bad=bad):
                line = bad.split("#")[0].strip()
                self.assertNotEqual(line, f"streamlit=={PINNED}")


class TestContainerSelector(unittest.TestCase):
    """PR #18: `data-baseweb` di wrapper tidak ada di DOM -> rule tidak pernah match."""

    def test_exactly_one_container_rule_and_it_matches_real_dom(self):
        hits = [
            (s, b) for s, b in radio_rules()
            if 'div[role="radiogroup"]' in s and "input" not in s and "label" not in s
        ]
        self.assertEqual(len(hits), 1, f"rule container wajib tepat satu: {[s for s, _ in hits]}")
        sel, body = hits[0]
        self.assertEqual(container_problems(sel), [], f"selector container cacat: {sel}")
        flat = body.replace("  ", " ")
        for prop in (
            "border: 1px solid #CBD5E1",   # M3 outline
            "border-radius: 9999px",       # full pill
            "gap: 0",                      # segments share the container edge
            "padding: 0",
            "min-height: 44px",   # pill 46px: target ketuk WCAG 2.5.5 AAA (44px)
            "flex-wrap: wrap",    # backbone 3 label panjang: wrap, bukan ellipsis"
            "width: fit-content",  # hug: pill selebar isinya, bukan selebar kolom
            "max-width: 100%",     # hug tetap tidak boleh melewati kolom di layar sempit
            "overflow: hidden",
        ):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat, f"token container hilang: {prop}")

    def test_old_broken_selector_is_rejected(self):
        bad = f'div[data-testid="stRadio"][data-baseweb="radio"] > div[role="radiogroup"]'
        self.assertNotEqual(container_problems(bad), [], "selector PR #18 harus tertolak")
        good = f'div[data-testid="stRadio"] > div[role="radiogroup"]'
        self.assertEqual(container_problems(good), [])


class TestRadioInputStaysFocusable(unittest.TestCase):
    """PR #20: `display:none` membunuh navigasi keyboard."""

    def test_input_rule_is_sr_only(self):
        hits = [
            (s, b) for s, b in radio_rules()
            if s.endswith('input[type="radio"]') and ":" not in s.split('input[type="radio"]')[1]
        ]
        self.assertEqual(len(hits), 1, f"rule sr-only input wajib tepat satu: {[s for s, _ in hits]}")
        sel, body = hits[0]
        self.assertEqual(sr_only_problems(body), [], f"rule input cacat: {sel}\n{body}")

    def test_display_none_variant_is_rejected(self):
        self.assertNotEqual(
            sr_only_problems("display: none;"), [],
            "display:none harus tertolak -- ini regresi PR #20",
        )

    def test_no_radio_rule_removes_input_from_layout_by_display_none(self):
        offenders = [
            s for s, b in radio_rules()
            if 'input[type="radio"]' in s and re.search(r"display\s*:\s*none", re.sub(r"/\*.*?\*/", "", b, flags=re.S))
        ]
        self.assertEqual(offenders, [], f"rule radio memakai display:none: {offenders}")


class TestFocusVisibleContract(unittest.TestCase):
    """PR #20: tanpa ring, WCAG 2.4.7 (Level AA) gagal."""

    def test_focus_rule_exists_and_is_compatible(self):
        hits = [(s, b) for s, b in radio_rules() if "focus-visible" in s]
        self.assertEqual(len(hits), 1, f"rule focus-visible wajib tepat satu: {[s for s, _ in hits]}")
        sel, body = hits[0]
        self.assertEqual(focus_ring_problems(sel, body), [], f"rule fokus cacat: {sel}\n{body}")

    def test_has_variant_is_rejected(self):
        bad = (
            f'{RADIO} label[data-baseweb="radio"]:has(input[type="radio"]:focus-visible)',
            "outline: 2px solid #0F172A;",
        )
        self.assertNotEqual(focus_ring_problems(*bad), [], ":has() harus tertolak (kompatibilitas)")

    def test_focus_within_variant_is_rejected(self):
        bad = (f'{RADIO} label:focus-within', "outline: 2px solid #0F172A;")
        problems = focus_ring_problems(*bad)
        self.assertNotEqual(problems, [], ":focus-within ikut nyala saat klik mouse")


class TestMaterial3SegmentGeometry(unittest.TestCase):
    """M3 filled segmented button: tiap segmen rata, tipografi di div dalam.

    `font-weight` pada <label> terbaca 400 di DOM Streamlit (label punya
    style inline sendiri), jadi tipografi wajib di `label > div:last-child`.
    """

    def _rule(self, suffix):
        hits = [(s, b) for s, b in radio_rules() if s.endswith(suffix)]
        self.assertEqual(len(hits), 1, f"rule {suffix} wajib tepat satu: {[s for s, _ in hits]}")
        return hits[0]

    def test_segments_size_to_their_label(self):
        """Segmen tidak dibagi rata lagi: basis = lebar isi label.

        `flex: 1 1 0` membuat dua segmen 209px berisi teks 13px (slack 75px) --
        itu pill gemuk yang dilaporkan user. `0 1 auto` membuat segmen seukuran
        labelnya (terukur 65.64 / 64.44px pada 13px untuk label `Unggah` /
        `Kamera`); tinggi 44px dipegang di sini supaya segmen tidak bergantung
        padding vertikal dan tetap memenuhi target ketuk WCAG 2.5.5 AAA.
        """
        sel, body = self._rule('label[data-baseweb="radio"]')
        flat = body.replace("  ", " ")
        for prop in ("flex: 0 1 auto", "min-height: 44px", "min-width: 0"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat)
        self.assertNotIn("flex: 1 1 0", flat, "pembagian rata = sumber pill gemuk")

    def test_label_carries_no_typography(self):
        _, body = self._rule('label[data-baseweb="radio"]')
        self.assertNotIn("font-weight", body, "font-weight di label dibaca 400 -- pindahkan ke div:last-child")

    def test_inner_div_carries_m3_typography(self):
        _, body = self._rule('label[data-baseweb="radio"] > div:last-child')
        flat = body.replace("  ", " ")
        for prop in ("font-weight: 500", "letter-spacing: 0.1px", "white-space: nowrap",
                     "align-self: stretch", "padding: 0 8px",
                     "font-size: 0.8125rem", "flex: 0 0 auto",
                     "color: #1E293B"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat)


class TestSelectorScoping(unittest.TestCase):
    """Segmented CSS hanya boleh mengenai widget upload mode.

    Radio lain di app ini bukan kandidat segmented button: M3 membatasi label
    pendek + maks 5 segmen, sementara `model_mode` punya 4 label panjang dan
    `chosen_split` 3 opsi. Tanpa scope, `white-space:nowrap` + `overflow:hidden`
    memotong teksnya tanpa ellipsis dan tanpa indikator apa pun.
    """

    def test_every_radio_rule_is_scoped(self):
        # tiap bagian selector group diuji sendiri: `SCOPE, div[stRadio]` lolos
        # pemeriksaan prefix tapi tetap menyisakan satu rule global yang aktif.
        offenders = []
        for sel, _ in radio_rules():
            for part in selector_parts(sel):
                if not SCOPE_RE.match(part.strip()):
                    offenders.append(sel)
                    break
        self.assertEqual(offenders, [], f"rule radio tanpa scope: {offenders}")

    def test_no_unscoped_radio_selector_in_repo(self):
        """Guard berlaku untuk layout.py, theme.css, DAN components.py.

        CSS radio tidak hanya hidup di layout.py: `ui/components.py` penuh
        `unsafe_allow_html=True`, dan `theme.css` ada di root. Guard yang cuma
        memindai satu berkas hijau saat CSS ditulis di dua tempat lain.
        """
        offenders = {p.name: unscoped_radio_lines(p) for p in SCAN_TARGETS}
        offenders = {k: v for k, v in offenders.items() if v}
        self.assertEqual(offenders, {}, f"selector radio tanpa {SCOPE}: {offenders}")

    def test_guard_catches_unscoped_rule_in_synthetic_files(self):
        """Tes negatif sintetis: guard dibuktikan menggigit, bukan cuma repo bersih."""
        py = (
            "def f():\n"
            "    st.markdown(f'''\n"
            f'    {SCOPE} div[data-testid="stRadio"] {{ border-radius: 9999px; }}\n'
            '    div[data-testid="stRadio"] { border-radius: 4px; }\n'
            "    ''')\n"
        )
        hits = [ln.strip() for ln in strip_comments(py, ".py").splitlines()
                if RADIO in ln and not SCOPE_RE.search(ln)]
        self.assertEqual(len(hits), 1, f"rule unscoped di string Python harus terdeteksi: {hits}")
        self.assertIn("border-radius: 4px", hits[0])

        css = f"/* contoh: {RADIO} tanpa scope tidak dihitung */\n{SCOPE} {RADIO} {{ color: red; }}\n"
        self.assertEqual([ln for ln in strip_comments(css, ".css").splitlines()
                          if RADIO in ln and not SCOPE_RE.search(ln)], [])

    def test_token_boundary_rejects_lookalike_scope(self):
        """Typo/rename satu karakter membuat CSS match nol elemen; harus merah."""
        for sel in (
            '.st-key-upload_mode_segX div[data-testid="stRadio"]',
            '.st-key-upload_mode_seg2 div[data-testid="stRadio"]',
            '.st-key-upload_mode_seg-other div[data-testid="stRadio"]',
            '.st-key-backbone_segX div[data-testid="stRadio"]',
        ):
            with self.subTest(sel=sel):
                self.assertIsNone(SCOPE_RE.match(sel))
        self.assertIsNotNone(SCOPE_RE.match(f'{SCOPE} div[data-testid="stRadio"]'))

    def test_comment_strip_does_not_eat_the_css(self):
        """Versi destruktif (regex triple-quote salah) memindai kekosongan."""
        stripped = strip_comments(LAYOUT.read_text(encoding="utf-8"), ".py")
        self.assertGreater(len(stripped), 20000, "strip_comments membuang isi berkas")
        self.assertIn("border-radius: 9999px", stripped, "CSS segmented hilang dari hasil strip")
        self.assertNotIn("# Semua rule segmented", stripped, "komentar Python harusnya dibuang")

    def test_commented_examples_do_not_red_the_guard(self):
        """Komentar `#`/docstring berisi contoh selector bukan pelanggaran."""
        py = (
            '"""Contoh: div[data-testid="stRadio"] tanpa scope."""\n'
            "def f():\n"
            '    # jangan tulis div[data-testid="stRadio"] tanpa scope\n'
            '    st.markdown("body { color: red; }")\n'
        )
        self.assertEqual([ln for ln in strip_comments(py, ".py").splitlines()
                          if RADIO in ln and not SCOPE_RE.search(ln)], [])

    def test_uploader_radio_is_wrapped_in_scope_container(self):
        src = COMPONENTS.read_text(encoding="utf-8")
        self.assertIn(f'st.container(key="{SCOPE_KEY}")', src,
                      f"render_uploader wajib dibungkus st.container(key={SCOPE_KEY!r}); "
                      "tanpa wrapper, kelas scope tidak pernah ada dan seluruh CSS segmented mati senyap")
        wrapper_at = src.index(f'st.container(key="{SCOPE_KEY}")')
        radio_at = src.index('key="image_input_mode"')
        self.assertLess(wrapper_at, radio_at, "radio mode input harus berada SETELAH pembuka container scope")
        indent_wrapper = len(src[:wrapper_at].splitlines()[-1]) - len(src[:wrapper_at].splitlines()[-1].lstrip())
        seg = src[wrapper_at:src.index("else:", radio_at)]
        line_radio = next(ln for ln in seg.splitlines() if "st.radio(" in ln)
        self.assertGreater(len(line_radio) - len(line_radio.lstrip()), indent_wrapper,
                           "st.radio harus terindentasi di dalam blok with st.container(...)")


class TestGroupHugsItsContent(unittest.TestCase):
    """Pill selebar isinya, bukan selebar kolom.

    Riwayatnya berbalik arah: PR #22 meregangkan grup karena grup shrink-to-fit
    membagi lebar ke rata-rata label (grup 250.8px -> segmen 124.4px -> kotak
    teks 92px, sedangkan label terpanjang saat itu butuh 102px) sehingga
    ellipsis muncul di label normal. Label lalu dipendekkan ("Unggah"/"Kamera",
    kotak teks 49.64px), jadi angka 102px di atas historis: menjelaskan kenapa
    stretch dan hug sama-sama pernah dipakai, bukan ambang yang berlaku. Dengan
    tipografi diperbaiki (13px, rule `<p>`) segmen seukuran labelnya sendiri. Yang
    diregangkan kini hanya rantai container (agar pill rata kiri); radiogroup
    kembali `fit-content` karena `width: 100%` menghasilkan dua segmen 209px
    berisi teks 82.8px -- pill gemuk yang dilaporkan user.
    """

    def test_group_chain_is_stretched(self):
        chain = f'{SCOPE} > div[data-testid="stElementContainer"]'
        hits = [body for sel, body in rules()
                if chain in selector_parts(sel)]
        self.assertEqual(len(hits), 1, f"rule stretch rantai container hilang: {len(hits)}")
        flat = hits[0].replace("  ", " ")
        for prop in ("width: 100%", "align-items: stretch", "align-self: stretch"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat)

    def test_radiogroup_hugs_its_content(self):
        hits = [(sel, body) for sel, body in radio_rules()
                if sel.endswith('> div[role="radiogroup"]')]
        self.assertEqual(len(hits), 1)
        # Komentar dibuang dulu: rationale di CSS menyebut `width: 100%` sebagai
        # pola yang ditolak, dan assertion negatif akan menangkap teks komentar.
        flat = re.sub(r"/\*.*?\*/", " ", hits[0][1], flags=re.S).replace("  ", " ")
        for prop in ("width: fit-content", "max-width: 100%", "overflow: hidden",
                     "min-height: 44px", "flex-wrap: wrap"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat)
        self.assertNotIn("max-width: 420px", flat,
                         "cap 420px diganti hug; kalau cap kembali, pill melebar lagi")
        self.assertIsNone(re.search(r"(?<![\w-])width: 100%", flat),
                          "width: 100% = sumber pill 209px (jangan tertukar dgn max-width)")


class TestTextNodeTypography(unittest.TestCase):
    """Rule `<p>` wajib membawa tipografi sendiri.

    Streamlit menata `<p>` dengan style internalnya (computed 16px). `font-size`
    yang diwarisi dari `div:last-child` karena itu **tidak pernah** sampai ke
    teks yang terlihat: saat diukur, `<p>` tetap 16px pada pill 44px (label
    "Unggah Berkas" kala itu 101.7px). Angka itu historis -- pill sekarang 46px
    dan label 49.64px -- tapi mekanismenya tidak berubah, jadi tetap dikunci
    statis di sini. Ini bug yang tidak kelihatan dari diff CSS, hanya dari
    computed style di DOM.
    """

    def test_text_rule_sets_full_typography(self):
        hits = [(s, b) for s, b in radio_rules() if s.endswith("> div:last-child p")]
        self.assertEqual(len(hits), 1, f"rule p wajib tepat satu: {[s for s, _ in hits]}")
        # Komentar dibuang dulu: rationale di CSS menyebut nama properti yang
        # ditolak (`font-weight: 500`, `font-family: inherit`), jadi tanpa strip
        # assertion-nya lulus/gagal karena teks komentar, bukan karena deklarasi.
        flat = re.sub(r"/\*.*?\*/", " ", hits[0][1], flags=re.S).replace("  ", " ")
        # Tiga properti, bukan satu: `font-size` saja menyisakan teks 13px
        # ber-weight 400 ber-font "Source Sans" (style `<p>` bawaan Streamlit)
        # di dalam pill yang menuntut 500/600 -- terukur di DOM.
        for prop in ("font-size: 0.8125rem", "line-height: 1.25",
                     "font-family: var(--font-sans)", "font-weight: inherit"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat, f"tipografi <p> hilang: {prop}")
        self.assertNotIn("font-weight: 400", flat, "400 = weight bawaan <p>, bukan 500/600 M3")
        self.assertNotIn("font-weight: 500", flat, "500 literal mematikan 600 di segmen aktif")
        self.assertNotIn("font-weight: 600", flat, "600 literal mematikan 500 di segmen pasif")
        self.assertNotIn("font-family: inherit", flat,
                         "inherit mewarisi 'Source Sans' dari stMarkdownContainer")
        self.assertNotIn("0.875rem", flat, "14px tidak pernah sampai ke <p> -- pakai 13px")

    def test_padding_variable_is_gone(self):
        """`--seg-pad-x` hanya menambal segmen sempit; hug membuatnya mati."""
        css = strip_comments(LAYOUT.read_text(encoding="utf-8"), ".py")
        # Komentar CSS di dalam string tidak dibuang `strip_comments` (string
        # tidak boleh disentuh), jadi rationale yang menyebut nama variabel itu
        # harus dibuang terpisah sebelum assertion negatif.
        css = re.sub(r"/\*.*?\*/", " ", css, flags=re.S)
        self.assertNotIn("--seg-pad-x", css, "variabel padding sisa -- padding sudah 8px tetap")
        self.assertEqual([(m, s) for m, s, _ in media_rules() if SCOPE in s], [],
                         "tidak boleh ada @media override untuk segmented (pill sudah hug)")


class TestLongLabelDegradation(unittest.TestCase):
    """Label lebih panjang harus terlihat terpotong, bukan hilang tanpa jejak.

    `text-overflow: ellipsis` di flex container (div:last-child) TIDAK dirender
    Chromium: teks jadi anonymous flex item dan propertinya mati senyap. Yang
    mengellipsis adalah anak block-nya (`p` di dalam div[data-testid=
    "stMarkdownContainer"]), dengan wrapper `min-width: 0` supaya boleh menyusut.
    """

    def test_text_node_rule_carries_ellipsis(self):
        hits = [(s, b) for s, b in radio_rules() if "text-overflow: ellipsis" in b]
        self.assertEqual(len(hits), 1, f"rule ellipsis wajib tepat satu: {[s for s, _ in hits]}")
        sel, body = hits[0]
        self.assertRegex(sel, r"> div:last-child p$")
        flat = body.replace("  ", " ")
        for prop in ("overflow: hidden", "text-overflow: ellipsis", "white-space: nowrap"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat)

    def test_markdown_wrapper_allows_shrink(self):
        hits = [(s, b) for s, b in radio_rules() if 'div[data-testid="stMarkdownContainer"]' in s]
        self.assertEqual(len(hits), 1, f"rule wrapper markdown wajib tepat satu: {[s for s, _ in hits]}")
        self.assertTrue(
            hits[0][0].endswith('> div:last-child > div[data-testid="stMarkdownContainer"]'),
            hits[0][0],
        )
        self.assertIn("min-width: 0", hits[0][1])

    def test_flex_container_does_not_fake_ellipsis(self):
        base = 'label[data-baseweb="radio"] > div:last-child'
        hits = [(s, b) for s, b in radio_rules() if s.endswith(base)]
        self.assertEqual(len(hits), 1, [s for s, _ in hits])
        self.assertNotIn("text-overflow", hits[0][1],
                         "text-overflow di flex container tidak dirender Chromium (properti mati)")
        for sel, body in radio_rules():
            if "> div:last-child" in sel and not sel.endswith(("p", "stMarkdownContainer]")):
                self.assertNotIn("text-overflow", body, f"ellipsis di flex container: {sel}")


class TestPillStillPainted(unittest.TestCase):
    """Fix a11y tidak boleh menghapus gaya pill (regresi visual)."""

    def test_checked_pill_rule(self):
        hits = [(s, b) for s, b in radio_rules() if "checked" in s and "~" in s]
        self.assertEqual(len(hits), 1, f"rule pill aktif wajib tepat satu: {[s for s, _ in hits]}")
        sel, body = hits[0]
        flat = body.replace("  ", " ")
        for prop in ("background: #7047EB", "color: #FFFFFF", "font-weight: 600"):
            with self.subTest(prop=prop):
                self.assertIn(prop, flat, f"token pill aktif hilang: {prop}")


class TestSharedPillAcrossWidgets(unittest.TestCase):
    """Pill upload dan pill Arsitektur wajib satu sumber, bukan dua salinan.

    Selector `:is()` yang tidak disertai `key=` di widget menghasilkan CSS yang
    match nol elemen: suite hijau, DOM tidak tersentuh. Itu kelas kegagalan yang
    sama dengan selector `data-baseweb` di PR #18, cuma naik satu level ke
    penamaan widget.
    """

    def test_backbone_radio_declares_scope_key(self):
        src = (ROOT / "app.py").read_text(encoding="utf-8")
        self.assertIn(f'key="{BACKBONE_KEY}"', src,
                      f"radio Arsitektur wajib punya key={BACKBONE_KEY!r}; tanpa itu "
                      "kelas scope tidak pernah ada")
        anchor = src.index('"Arsitektur:"')
        window = src[anchor:anchor + 600]
        self.assertIn(f'key="{BACKBONE_KEY}"', window,
                      "key backbone harus berada di call st.radio yang sama dengan "
                      "label \"Arsitektur:\", bukan widget lain")

    def test_every_radio_rule_uses_the_shared_scope_selector(self):
        offenders = [sel for sel, _ in radio_rules() if not sel.startswith(SCOPE_SEL)]
        self.assertEqual(offenders, [],
                         f"rule radio yang tidak memakai {SCOPE_SEL} (pill kedua widget "
                         f"akan melenceng sendiri): {offenders}")

    def test_single_scope_prefix_survives_only_for_upload_only_rules(self):
        # Rantai container upload (`st.container(key=...)`) memang upload-only:
        # kelas scope-nya ada di induk stElementContainer, bukan di container
        # elemen seperti `key=` pada widget. Jadi rule chain tetap satu scope --
        # tapi tidak boleh ada rule radio yang ikut sempit.
        chain = [sel for sel, _ in rules() if "stElementContainer" in sel]
        self.assertTrue(chain)
        for sel in chain:
            self.assertNotIn(RADIO, sel, f"rule radio tersempit ke satu scope: {sel}")


class TestLabelLengthGuard(unittest.TestCase):
    """Label tidak boleh menggelembung lagi -- lebar pill = lebar teks.

    CSS sudah mentok: segmen = teks + 2x7px padding, jadi satu-satunya jalan
    memendekkan pill adalah memendekkan label. Ambang `<= 9` karakter dipilih
    dari kata yang dipakai sekarang ("Unggah" 6, "Kamera" 6) dengan sisa ruang
    untuk sinonim pendek; ia tidak mengunci katanya, jadi copy masih boleh
    berubah selama tetap pendek. Ini guard karakter, bukan px absolut.
    """

    MAX_LABEL_CHARS = 9

    def _constants(self):
        src = strip_comments(COMPONENTS.read_text(encoding="utf-8"), ".py")
        found = dict(re.findall(r'^(INPUT_MODE_(?:UPLOAD|CAMERA)) = "([^"]*)"', src, re.M))
        self.assertEqual(sorted(found), ["INPUT_MODE_CAMERA", "INPUT_MODE_UPLOAD"],
                         "konstanta label mode input hilang dari ui/components.py")
        return found

    def test_each_label_stays_short(self):
        for name, label in self._constants().items():
            with self.subTest(const=name, label=label):
                self.assertTrue(label, f"{name} kosong")
                self.assertLessEqual(
                    len(label), self.MAX_LABEL_CHARS,
                    f"{name}={label!r} ({len(label)} karakter) menggelembungkan pill: "
                    f"lebar segmen = lebar teks + 14px padding, dan CSS tidak bisa turun lagi",
                )

    def test_radio_options_use_the_constants_not_literals(self):
        src = strip_comments(COMPONENTS.read_text(encoding="utf-8"), ".py")
        radio_at = src.index('key="image_input_mode"')
        window = src[max(0, radio_at - 800):radio_at]
        call_at = window.rindex("st.radio(")
        call = window[call_at:]
        self.assertIn("options=[INPUT_MODE_UPLOAD, INPUT_MODE_CAMERA]", call.replace("\n", " "),
                      "st.radio wajib memakai konstanta; literal di options=[...] lolos "
                      "guard panjang karena yang diperiksa cuma konstanta")
        for name in ("INPUT_MODE_UPLOAD", "INPUT_MODE_CAMERA"):
            self.assertIn(name, call, f"{name} tidak dirujuk di call st.radio yang sama")

    def test_old_long_labels_gone_from_code(self):
        """Nama lama boleh tinggal di komentar (menjelaskan riwayat), tidak di kode.

        Dua lapis strip: `#`/docstring Python (strip_comments) dan komentar CSS
        `/* */` di dalam string. `strip_comments` sengaja tidak menyentuh isi
        string -- kalau komentar CSS tidak dibuang terpisah, guard ini merah
        karena rationale riwayat, bukan karena label hidup di kode.
        """
        for path in (COMPONENTS, LAYOUT):
            src = re.sub(r"/\*.*?\*/", " ",
                         strip_comments(path.read_text(encoding="utf-8"), path.suffix),
                         flags=re.S)
            for label in ("Unggah Berkas", "Kamera Live"):
                with self.subTest(path=path.name, label=label):
                    self.assertNotIn(label, src,
                                     f'label lama {label!r} masih dipakai di kode {path.name}')


if __name__ == "__main__":
    unittest.main()
