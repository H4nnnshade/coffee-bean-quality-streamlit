"""Footer without a surface: transparent band, token-bound geometry, live gate.

Contract (ARCHITECTURE.md §21b, rev. 2026-12-04b):
  - the wrapper is a band sized to the content column, declared **once per
    property** in an exact allowlist. Substring checks cannot do this job: a
    later declaration (`width: 100%;width: calc(100% + 48px)`) or a different
    property (`margin-inline: -24px`) walks straight past `count()` /
    `assertNotIn`. The allowlist parses the `style` attribute into declarations
    and fails on duplicates, unknown properties, value drift, and any
    viewport/calc/negative value on a band-edge property,
  - **no surface**: `background`, `box-shadow`, `border-radius`, the three side
    borders, plus `filter`/`opacity` (both can fake a surface) are banned in
    **every `style` attribute of the block**, not just the wrapper — an inner
    div/span paints chrome just as visibly, so the silver card cannot creep back
    in through a child. Prefix families (`border*`, `outline*`) are denied too,
    because exact matching let `border-block-start` and `outline` walk past every
    test (`SURFACE_PREFIXES_FROZEN` pins the family, `_is_surface_prop` exempts
    only the wrapper's own `border-top` by position *and* exact value),
  - **no viewport geometry anywhere**: `ANY_VU` is a generic unit regex
    (`vw|vh|vmin|vmax`), not the literals `50vw`/`100vw` — `width: 140vw` on an
    inner row passed all 20 tests while the scanner counted literals.
    `geometry_violations` runs `ANY_VU`, `calc(`/`var(`, `GEOMETRY_PROPS` and
    negative values over every `style` in the block. The single exemption is the
    wrapper `padding` declaration matched as a whole against `CARD_STYLE`, never
    `vw` stripped out of it,
  - the divider is a single `border-top` bound to `color.footer.divider`; zero
    `st.markdown("---")` (Streamlit renders it as its own container, which is
    how a grey line escaped the band),
  - every footer hex is bound to `tokens.json::color.footer.*` (guard 7):
    divider and both inks must equal their tokens, so the band cannot drift
    away from the design system while the suite stays green,
  - ink is measured against the token `color.footer.anchor-surface` (`#F8FAFC`,
    the real page surface the band lands on), at the **repo floor of 4.8:1**
    (§19.3) — not 4.5. `#64748B` clears AA at 4.55:1 but fails the floor and is
    banned; it drops to 4.34:1 the moment the surface tints to `#F1F5F9`.

Scope limits, stated so nobody reads them as covered: this file reads the
`render_footer` source slice and the rendered markup only. A global rule in the
stylesheet (`ui/layout.py` CSS block, `theme.css`) that moved the band would not
be seen here; that is what the DOM gate measures. Ink is asserted on `color:` /
`text-fill-color` declarations only — the brand mark draws white glyphs on its
own purple plate, which is non-text contrast, not footer ink.

`padding` is the one property that legitimately carries `vw` inside a `clamp()`:
it is interior breathing room and never moves a band edge. It is pinned by exact
value in the allowlist, so drift still fails; the vw/calc ban applies only to
band-edge properties.
"""

import json
import pathlib
import re
import unittest
from unittest.mock import patch

from ui.layout import render_footer

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "ui" / "layout.py"
TOKENS_PATH = ROOT / "tokens.json"

# The band paints nothing, so ink lands on the page surface. That surface is a
# token, not a constant invented here: `color.footer.anchor-surface`.
ANCHOR_SURFACE = "#F8FAFC"
DIVIDER = "#E2E8F0"

INK_PRIMARY = "#0F172A"
INK_SECONDARY = "#475569"

# Repo floor for text contrast (ARCHITECTURE.md §19.3), stricter than AA 4.5.
TEXT_FLOOR = 4.8

# Literals are assembled so this file does not read as a live declaration of
# the hexes it bans (`tests/test_dropzone_a11y_tripwires.py` scans every *.py).
OLD_SURFACE = "#" + "1E293B"
STALE_HEX = "#" + "94A3B8"
SLATE_500 = "#" + "64748B"
CONTRAST_BANNED = (
    SLATE_500,        # 4.55:1 on #F8FAFC — passes AA, fails the 4.8 floor
    "#" + "FFFFFF",   # 1.05:1 on #F8FAFC
    "#" + "CBD5E1",   # 1.42:1 on #F8FAFC
)

# The wrapper's complete style, property by property. Any extra property, any
# duplicate, any different value = FAIL. This is the gate that closes the
# cascade hole: `count("width: 100%") == 1` is satisfied by a second `width`
# declaration appended after it.
CARD_STYLE = {
    "width": "100%",
    "box-sizing": "border-box",
    "border-top": f"1px solid {DIVIDER}",
    "margin": "18px 0 0 0",
    "padding": "18px clamp(12px, 4vw, 24px) 14px clamp(12px, 4vw, 24px)",
    "text-align": "center",
    "color": INK_SECONDARY,
    "font-size": "0.80rem",
    "display": "flex",
    "flex-direction": "column",
    "gap": "6px",
    "align-items": "center",
}

# Properties that paint a surface or a box. Denied independently of the
# allowlist so a re-added card fails with its own message, not a generic
# "outside allowlist" line.
SURFACE_PROPS = (
    "background", "background-color", "background-image",
    "box-shadow", "border-radius", "border",
    "border-right", "border-bottom", "border-left",
    # Not paint, but both can fake a surface: `filter: brightness(0)` on a span
    # renders a dark box, and §20.11.13 already classes both as paint layers.
    # The shipped markup carries neither in the block, so this cannot false-fail.
    "filter", "opacity",
)

# Prefix families: exact matching let `border-block-start` and `outline` walk past
# every test (measured: both green in an inner style). The wrapper's own
# `border-top` divider is the single exemption — decided by position *and* exact
# value, never by stripping the family out of the property name.
SURFACE_PREFIXES = ("border", "outline")
SURFACE_PREFIXES_FROZEN = frozenset({"border", "outline"})

# Frozen copy of the deny-list. `test_surface_deny_list_is_frozen` compares the
# live tuple against this set, because a loop over `SURFACE_PROPS` cannot see the
# list shrink: deleting a prop also deletes the case that proves it bites
# (measured: `del "filter"` left a self-referential loop fully green).
SURFACE_PROPS_FROZEN = frozenset({
    "background", "background-color", "background-image",
    "box-shadow", "border-radius", "border",
    "border-right", "border-bottom", "border-left",
    "filter", "opacity",
})

# Properties that can move or resize the band edge. `padding` is excluded on
# purpose: interior vw inside `clamp()` is legal and its exact value is pinned.
EDGE_PROPS = frozenset({
    "width", "box-sizing", "margin", "margin-left", "margin-right",
    "margin-inline", "margin-inline-start", "margin-inline-end",
    "padding-left", "padding-right", "padding-inline", "padding-inline-start",
    "padding-inline-end", "position", "transform", "left", "right", "inset",
    "inset-inline", "inset-inline-start", "inset-inline-end",
})

# Generic viewport-unit scan, not the literals `50vw`/`100vw`: `width: 140vw` on
# an inner row passed the literal test 20/20 (measured). One exemption only, the
# wrapper's own `padding`, matched whole against CARD_STYLE below.
# Case-folded: `140VW` and `CALC(` both passed 22/22 on b69152f (measured).
ANY_VU = re.compile(r"\d+(?:\.\d+)?(?:vw|vh|vmin|vmax)", re.IGNORECASE)
POSITION_PROPS = frozenset({
    "position", "transform", "translate", "top", "right", "bottom", "left",
    "inset", "inset-inline", "inset-inline-start", "inset-inline-end",
})

# `color:` / `-webkit-text-fill-color:` only: non-text fills and borders are
# outside the text threshold. The `(?:-[a-z]+-)?` alternative exists because the
# lookbehind alone let `-webkit-text-fill-color` walk past.
INK_DECL = re.compile(
    r"(?<![-\w])(?:color|(?:-[a-z]+-)?text-fill-color)\s*:\s*([^;\"']*)",
    re.IGNORECASE,
)

HEX6 = re.compile(r"#[0-9A-Fa-f]{6}")
STYLE_ATTR = re.compile(r"<div style=\"([^\"]*)\"")
# Every style attribute in the block, wrapper first: a paint on an inner div/span
# re-adds chrome just as visibly (measured: brand-row background passed all 17).
STYLE_ANY = re.compile(r'style="([^"]*)"')

# Four roles: the anchor surface is the measurement reference, not a paint, so
# it lives in tokens only and never in the markup.
REQUIRED_ROLES = (
    "anchor-surface",
    "divider",
    "ink-primary",
    "ink-secondary",
)
MARKUP_ROLES = ("divider", "ink-primary", "ink-secondary")

# Sixteen mutations the gate must catch: D1–D10 on the wrapper (allowlist and
# box model), P8–P13 on inner `style` attributes (viewport units uppercase too,
# prefix families, negative offsets) where the wrapper-only scan is blind.
MUTATIONS = (
    ("D1 drop border-top", f"border-top: 1px solid {DIVIDER};", ""),
    ("D2 add background", f"border-top: 1px solid {DIVIDER};",
     f"border-top: 1px solid {DIVIDER};background: #FFFFFF;"),
    ("D3 add box-shadow", f"border-top: 1px solid {DIVIDER};",
     f"border-top: 1px solid {DIVIDER};box-shadow: 0 1px 3px rgba(15, 23, 42, 0.06);"),
    ("D4 add border-radius", f"border-top: 1px solid {DIVIDER};",
     f"border-top: 1px solid {DIVIDER};border-radius: 14px;"),
    ("D5 duplicate width", "width: 100%;",
     "width: 100%;width: calc(100% + 48px);"),
    ("D6 width calc", "width: 100%;", "width: calc(100% + 48px);"),
    ("D7 negative margin-inline", "margin: 18px 0 0 0;",
     "margin: 18px 0 0 0;margin-inline: -24px;"),
    ("D8 transform", "margin: 18px 0 0 0;",
     "margin: 18px 0 0 0;transform: translateX(-24px);"),
    ("D9 position + left", "margin: 18px 0 0 0;",
     "margin: 18px 0 0 0;position: relative;left: -24px;"),
    ("D10 content-box", "box-sizing: border-box;", "box-sizing: content-box;"),
)

# Cross-style mutations: `card_violations` reads the wrapper only, so these four
# must be caught by `surface_violations` (prefix families) or
# `geometry_violations` (viewport units, negative offsets). P8 uses `140vw` on
# purpose — the literal `50vw`/`100vw` scan counted nothing here. P12/P13 add the
# case axis: `140VW` and `CALC(` were green until the scan folded.
GEOMETRY_MUTATIONS = (
    ("P8 inner width 140vw", 1, "width: 140vw;", "geometry"),
    ("P9 inner border-block-start", 2,
     "border-block-start: 3px solid #0F172A;", "surface"),
    ("P10 inner outline", 2, "outline: 3px solid #0F172A;", "surface"),
    ("P11 inner margin-inline negative", 1, "margin-inline: -200px;", "geometry"),
    # Case-fold vectors: both passed 22/22 on b69152f before the scan folded.
    ("P12 inner width 140VW", 1, "width: 140VW;", "geometry"),
    ("P13 inner width CALC", 1, "width: CALC(100% + 48px);", "geometry"),
)


def _mutate_style(block: str, idx: int, extra: str) -> str:
    """Prepend `extra` to the `idx`-th `style` attribute, leaving the rest alone."""
    styles = STYLE_ANY.findall(block)
    slot = styles[idx]
    return block.replace(f'style="{slot}"', f'style="{extra}{slot}"', 1)


def _srgb(channel: float) -> float:
    c = channel / 255.0
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def _luminance(hexv: str) -> float:
    hexv = hexv.lstrip("#")
    r, g, b = (int(hexv[i:i + 2], 16) for i in (0, 2, 4))
    return 0.2126 * _srgb(r) + 0.7152 * _srgb(g) + 0.0722 * _srgb(b)


def ratio(fg: str, bg: str) -> float:
    a, b = _luminance(fg), _luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05)


def _footer_blocks():
    with patch("streamlit.markdown") as mock_markdown:
        render_footer()
    return [call[0][0] for call in mock_markdown.call_args_list]


def _footer_source() -> str:
    """Source of `render_footer` only — CSS elsewhere may legally use vw units."""
    src = LAYOUT.read_text(encoding="utf-8")
    start = src.index("def render_footer()")
    end = src.index("\ndef ", start + 1) if "\ndef " in src[start + 1:] else len(src)
    return src[start:end]


def _style_attr(block: str) -> str:
    match = STYLE_ATTR.search(block)
    if not match:
        raise AssertionError("footer wrapper has no style attribute")
    return match.group(1)


def _decls(style: str):
    """`style` attribute -> ordered (property, value) pairs, whitespace-normalised."""
    out = []
    for raw in style.split(";"):
        if not raw.strip():
            continue
        prop, _, val = raw.partition(":")
        out.append((prop.strip().lower(), " ".join(val.split())))
    return out


def _is_surface_prop(prop: str, idx: int, val: str) -> bool:
    """Prefix families count as surface; only the wrapper divider is exempt."""
    if prop.startswith(SURFACE_PREFIXES):
        if idx == 0 and prop == "border-top" and val == f"1px solid {DIVIDER}":
            return False
        return True
    return prop in SURFACE_PROPS


def surface_violations(block: str):
    """Any `style` attribute in the block that paints a surface or a box."""
    out = []
    for idx, style in enumerate(STYLE_ANY.findall(block)):
        for prop, val in _decls(style):
            if _is_surface_prop(prop, idx, val):
                out.append(
                    f"surface property in style[{idx}]: {prop}: {val[:40]!r}")
    return out


def geometry_violations(block: str):
    """Viewport units, calc/var, negative values, positioning — every style.

    The old scan counted the literals `50vw`/`100vw`, so `width: 140vw` on an
    inner row passed 20/20 (measured). `ANY_VU` is case-insensitive and the
    token/negative tests run on the lowercased value, so `140VW` and `CALC(`
    cannot walk past (both passed 22/22 on b69152f). The label keeps the original
    `val` so a FAIL names the paint. The only exemption is the wrapper's own
    `padding`, matched as a whole against CARD_STYLE, never `vw` stripped out of
    a value.
    """
    out = []
    for idx, style in enumerate(STYLE_ANY.findall(block)):
        for prop, val in _decls(style):
            label = f"style[{idx}] {prop}: {val[:40]!r}"
            if idx == 0 and prop == "padding" and val == CARD_STYLE["padding"]:
                continue
            low = val.lower()
            units = ANY_VU.findall(val)
            if units:
                out.append(f"viewport unit in {label}: {units}")
            for tok in ("calc(", "var("):
                if tok in low:
                    out.append(f"{tok} geometry in {label}")
            if prop in POSITION_PROPS:
                out.append(f"positioning property in {label}")
            if re.search(r"(^|\s)-\d", low):
                out.append(f"negative geometry in {label}")
    return out


def card_violations(style: str):
    """Every way the wrapper style can leave the allowlist, as strings."""
    violations = []
    decls = _decls(style)
    props = [p for p, _ in decls]

    for prop in sorted({p for p in props if props.count(p) > 1}):
        violations.append(f"duplicate declaration: {prop}")

    for prop, val in decls:
        if _is_surface_prop(prop, 0, val):
            violations.append(f"surface property present: {prop}: {val!r}")
            continue
        if prop not in CARD_STYLE:
            violations.append(f"property outside allowlist: {prop}")
            continue
        if val != CARD_STYLE[prop]:
            violations.append(
                f"value drift: {prop}: {val!r} != {CARD_STYLE[prop]!r}")
        if prop in EDGE_PROPS:
            if any(tok in val for tok in ("vw", "calc(", "var(")):
                violations.append(f"viewport/calc geometry: {prop}: {val!r}")
            if val.startswith("-") or re.search(r"(^|\s)-\d", val):
                violations.append(f"negative geometry: {prop}: {val!r}")

    if len(decls) != len(CARD_STYLE):
        violations.append(
            f"declaration count {len(decls)} != allowlist {len(CARD_STYLE)}")
    return violations


def load_tokens() -> dict:
    return json.loads(TOKENS_PATH.read_text(encoding="utf-8"))


def token_violations(block: str, tokens: dict):
    """Guard 7: every footer hex must be the token's hex, role by role."""
    footer = (tokens.get("color") or {}).get("footer") or {}
    missing = [role for role in REQUIRED_ROLES if role not in footer]
    if missing:
        return [f"token missing: color.footer.{role}" for role in missing]

    hexes = {role: footer[role]["$value"]["hex"] for role in REQUIRED_ROLES}
    decls = dict(_decls(_style_attr(block)))
    violations = []

    for prop, val in _decls(_style_attr(block)):
        if _is_surface_prop(prop, 0, val):
            violations.append(f"surface property present: {prop}: {val!r}")

    want_divider = f"1px solid {hexes['divider']}"
    if decls.get("border-top") != want_divider:
        violations.append(
            f"border-top not bound to divider token: {decls.get('border-top')!r}")

    inks = set(_ink_values(block))
    if inks != {hexes["ink-primary"], hexes["ink-secondary"]}:
        violations.append(f"ink set {sorted(inks)} != the two token inks")

    markup_hexes = set()
    for style in STYLE_ANY.findall(block):
        markup_hexes |= set(HEX6.findall(style))
    markup_hexes |= inks
    expected = {hexes[role] for role in MARKUP_ROLES}
    if markup_hexes != expected:
        violations.append(
            f"markup hex set {sorted(markup_hexes)} != token set {sorted(expected)}")

    return violations


def _ink_values(block: str):
    return [v.strip() for v in INK_DECL.findall(block)]


class TestFooterSurface(unittest.TestCase):
    """Wrapper style = exact allowlist, parsed, not substring-matched."""

    def test_single_markdown_block(self):
        """One block only: a second call is how an `---` separator sneaks back."""
        blocks = _footer_blocks()
        self.assertEqual(len(blocks), 1)
        self.assertNotIn("\n", blocks[0], "_clean_html must collapse the markup")

    def test_wrapper_declarations_are_exactly_the_allowlist(self):
        """Baseline: zero violations, every property present exactly once."""
        style = _style_attr(_footer_blocks()[0])
        violations = card_violations(style)
        self.assertEqual(violations, [], f"baseline violations={len(violations)}")
        self.assertEqual(len(_decls(style)), len(CARD_STYLE))

    def test_no_surface_properties(self):
        """No paint, no box: the silver card cannot come back through any prop."""
        style = _style_attr(_footer_blocks()[0])
        for prop in SURFACE_PROPS:
            with self.subTest(prop=prop):
                self.assertNotIn(f"{prop}:", style, f"{prop} paints the band again")

    def test_no_surface_properties_anywhere_in_block(self):
        """Deny-list covers every `style` in the block, not just the wrapper.

        Measured hole: `background: #E8EDF3` on the brand row, `box-shadow` +
        `border-radius` on the logo, `border-left` on the tech span all passed
        the wrapper-only scan. The wrapper is style[0]; a paint anywhere else is
        the same chrome to the eye.
        """
        block = _footer_blocks()[0]
        self.assertEqual(surface_violations(block), [])
        mutated = block.replace('<div style="display: flex;',
                                '<div style="background: #E8EDF3;display: flex;', 1)
        self.assertTrue(surface_violations(mutated), "inner-div background evaded the scan")

    def test_surface_deny_list_is_frozen(self):
        """Deny-list tidak boleh menyusut/mulai diam-diam: dibandingkan ke salinan beku."""
        self.assertEqual(set(SURFACE_PROPS), set(SURFACE_PROPS_FROZEN))
        self.assertEqual(len(SURFACE_PROPS), 11)

    def test_every_surface_prop_bites_on_an_inner_style(self):
        """Satu mutasi membuktikan loop jalan; hanya loop membuktikan 11 prop menggigit."""
        block = _footer_blocks()[0]
        styles = STYLE_ANY.findall(block)
        self.assertGreaterEqual(len(styles), 2, "blok tanpa style dalam untuk dimutasi")
        slot = styles[1]
        for prop in SURFACE_PROPS:
            with self.subTest(prop=prop):
                mutated = block.replace(f'style="{slot}"', f'style="{slot}{prop}: x;"', 1)
                self.assertTrue(surface_violations(mutated),
                                f"{prop} di style dalam lolos surface_violations")

    def test_known_mutations_are_caught(self):
        """Teeth: the gate must go red for every mutation class, not just literal."""
        style = _style_attr(_footer_blocks()[0])
        for label, needle, replacement in MUTATIONS:
            with self.subTest(mutation=label):
                self.assertIn(needle, style, f"{label}: needle not in baseline")
                mutated = style.replace(needle, replacement, 1)
                self.assertTrue(
                    card_violations(mutated),
                    f"{label} evaded the declaration gate",
                )

    def test_zero_viewport_unit_geometry(self):
        """ANY_VU over every style; the wrapper `padding` is the only exemption."""
        block = _footer_blocks()[0]
        self.assertEqual(geometry_violations(block), [])
        self.assertEqual(block.count("50vw"), 0)
        self.assertEqual(block.count("100vw"), 0)
        body = _footer_source()
        self.assertNotIn("50vw", body)
        self.assertNotIn("100vw", body)
        self.assertNotIn("position: fixed", body)
        self.assertNotIn("position: absolute", body)

    def test_surface_prefix_families_are_frozen(self):
        """Prefix keluarga dipatok: hapus atau tambah = merah, dua arah."""
        self.assertEqual(set(SURFACE_PREFIXES), set(SURFACE_PREFIXES_FROZEN))
        self.assertEqual(len(SURFACE_PREFIXES), 2)
        block = _footer_blocks()[0]
        samples = {
            "border": "border-block-start: 3px solid #0F172A;",
            "outline": "outline: 3px solid #0F172A;",
        }
        for prefix, extra in samples.items():
            with self.subTest(prefix=prefix):
                mutated = _mutate_style(block, 1, extra)
                self.assertTrue(surface_violations(mutated),
                                f"{prefix}* di style dalam lolos surface_violations")

    def test_cross_style_geometry_mutations_are_caught(self):
        """P8–P11 hidup di style dalam; wrapper-only scan tidak melihatnya."""
        block = _footer_blocks()[0]
        self.assertEqual(geometry_violations(block), [])
        for label, idx, extra, scanner in GEOMETRY_MUTATIONS:
            with self.subTest(mutation=label):
                mutated = _mutate_style(block, idx, extra)
                if scanner == "surface":
                    red = surface_violations(mutated)
                else:
                    red = geometry_violations(mutated)
                self.assertTrue(red, f"{label} evaded {scanner}_violations")
                if label.startswith("P8"):
                    self.assertIn("140vw", " ".join(red),
                                  "P8 harus merah karena 140vw, bukan 100vw")
                if label.startswith("P12"):
                    self.assertIn("140VW", " ".join(red),
                                  "P12 harus merah karena 140VW, bukan vw lowercase")

    def test_clip_guard_retained_as_safety_net(self):
        """`overflow-x: clip` stays, but it no longer props up the geometry."""
        src = LAYOUT.read_text(encoding="utf-8")
        rule = re.search(
            r"section\[data-testid=\"stMain\"\]\s*\{([^}]*)\}", src, re.S)
        self.assertIsNotNone(rule, "clip guard rule missing from stylesheet")
        body = re.sub(r"\s+", " ", rule.group(1))
        self.assertIn("overflow-x: clip", body)
        self.assertNotIn("overflow-x: hidden", body)

    def test_divider_is_border_not_markdown_rule(self):
        block = _footer_blocks()[0]
        self.assertEqual(block.count(f"border-top: 1px solid {DIVIDER}"), 1)
        self.assertEqual(block.count("border-top:"), 1)
        body = _footer_source()
        # Only the executable region: the docstring explains *why* `---` was
        # removed, so a source-wide substring check would flag the explanation.
        code = body[body.index("footer_html"):]
        self.assertNotIn("---", code, "a markdown rule is back in the footer body")
        self.assertEqual(code.count("st.markdown("), 1)

    def test_in_declarations_are_only_the_dark_tokens(self):
        """Light ink, the retired surface and slate-400 never ink the band.

        `#FFFFFF` survives only as the brand mark's glyph fill on its own purple
        plate, so the assertion is scoped to text-colour declarations — exactly
        what WCAG SC 1.4.3 governs.
        """
        block = _footer_blocks()[0]
        inks = _ink_values(block)
        self.assertTrue(inks, "footer declares no ink at all")
        self.assertEqual(set(inks), {INK_PRIMARY, INK_SECONDARY})
        for banned in CONTRAST_BANNED:
            self.assertNotIn(banned, inks, f"{banned} still inked inside footer")
        self.assertNotIn(OLD_SURFACE, block)
        self.assertNotIn(STALE_HEX, block)


class TestFooterTokens(unittest.TestCase):
    """Guard 7: the markup is bound to `tokens.json::color.footer.*`."""

    def test_markup_hexes_equal_tokens(self):
        violations = token_violations(_footer_blocks()[0], load_tokens())
        self.assertEqual(violations, [])

    def test_missing_token_fails(self):
        tokens = load_tokens()
        del tokens["color"]["footer"]["divider"]
        self.assertTrue(token_violations(_footer_blocks()[0], tokens))

    def test_token_hex_drift_fails(self):
        tokens = load_tokens()
        tokens["color"]["footer"]["ink-secondary"]["$value"]["hex"] = "#334155"
        self.assertTrue(token_violations(_footer_blocks()[0], tokens))

    def test_tokens_file_is_not_decorative(self):
        """Four roles, no orphans: anchor surface, divider, two inks."""
        tokens = load_tokens()["color"]["footer"]
        self.assertEqual(set(tokens), set(REQUIRED_ROLES))
        block = _footer_blocks()[0]
        markup_hexes = set(HEX6.findall(_style_attr(block))) | set(_ink_values(block))
        self.assertEqual(
            markup_hexes,
            {tokens[role]["$value"]["hex"] for role in MARKUP_ROLES},
        )


class TestFooterContrast(unittest.TestCase):
    """Measured ratios against the token anchor surface, at the 4.8 repo floor."""

    def test_primary_ink_meets_repo_floor(self):
        self.assertGreaterEqual(round(ratio(INK_PRIMARY, ANCHOR_SURFACE), 2), TEXT_FLOOR)

    def test_secondary_ink_meets_repo_floor(self):
        self.assertGreaterEqual(round(ratio(INK_SECONDARY, ANCHOR_SURFACE), 2), TEXT_FLOOR)

    def test_contrast_bans_measure_below_repo_floor(self):
        """Teeth: every footer contrast ban is measurably under the floor."""
        for banned in CONTRAST_BANNED:
            with self.subTest(hex=banned):
                self.assertLess(
                    ratio(banned, ANCHOR_SURFACE), TEXT_FLOOR,
                    f"{banned} is banned for contrast but measures "
                    f">= {TEXT_FLOOR}:1 on {ANCHOR_SURFACE}",
                )

    def test_slate_500_banned_despite_passing_aa(self):
        """`#64748B` clears AA (4.55) and still fails the 4.8 repo floor."""
        got = round(ratio(SLATE_500, ANCHOR_SURFACE), 2)
        self.assertGreaterEqual(got, 4.5)
        self.assertLess(got, TEXT_FLOOR)

    def test_anchor_surface_token_matches_measured_surface(self):
        """The contrast reference is a token, not a constant invented here."""
        tokens = load_tokens()["color"]["footer"]
        self.assertEqual(tokens["anchor-surface"]["$value"]["hex"], ANCHOR_SURFACE)
        self.assertEqual(tokens["divider"]["$value"]["hex"], DIVIDER)


if __name__ == "__main__":
    unittest.main()
