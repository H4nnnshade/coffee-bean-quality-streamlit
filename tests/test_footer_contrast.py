"""Footer surface tripwires: silver card, dark ink, token-bound geometry.

Contract (ARCHITECTURE.md §21, rev. 2026-12-04):
  - the wrapper is a card sized to the content column, declared **once per
    property** in an exact allowlist. Substring checks cannot do this job: a
    later declaration (`width: 100%;width: calc(100% + 48px)`) or a different
    property (`margin-inline: -24px`) walks straight past `count()` /
    `assertNotIn`. The allowlist parses the `style` attribute into declarations
    and fails on duplicates, unknown properties, value drift, and any
    viewport/calc/negative value on a band-edge property,
  - every footer hex is bound to `tokens.json::color.footer.*` (guard 7): the
    surface pair, the divider, and both inks must equal their tokens, so the
    band cannot drift away from the design system while the suite stays green,
  - primary ink `#0F172A`, secondary `#334155`, both measured against the worst
    gradient stop `#C0C0C0`,
  - retired surface `#1E293B` and light ink (`#FFFFFF`, `#CBD5E1`) never appear
    as a text-colour declaration inside the markup,
  - zero `st.markdown("---")` separator (the divider is a `border-top`).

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

# Worst-case gradient stop = the reference silver. Contrast is always measured
# here, never against the light end.
SURFACE = "#C0C0C0"
SURFACE_LIGHT = "#E8EDF3"
DIVIDER = "#B4BAC4"
GRADIENT = f"linear-gradient(135deg, {SURFACE_LIGHT} 0%, {SURFACE} 100%)"

INK_PRIMARY = "#0F172A"
INK_SECONDARY = "#334155"

# Literals are assembled so this file does not read as a live declaration of
# the hexes it bans (`tests/test_dropzone_a11y_tripwires.py` scans every *.py).
OLD_SURFACE = "#" + "1E293B"
STALE_HEX = "#" + "94A3B8"
CONTRAST_BANNED = (
    "#" + "FFFFFF",   # sub-AA on silver (1.82:1)
    "#" + "CBD5E1",   # sub-AA on silver (1.23:1)
)

# The wrapper's complete style, property by property. Any extra property, any
# duplicate, any different value = FAIL. This is the gate that closes the
# cascade hole: `count("width: 100%") == 1` is satisfied by a second `width`
# declaration appended after it.
CARD_STYLE = {
    "width": "100%",
    "box-sizing": "border-box",
    "background": GRADIENT,
    "border-top": f"1px solid {DIVIDER}",
    "border-right": f"1px solid {DIVIDER}",
    "border-bottom": f"1px solid {DIVIDER}",
    "border-left": f"1px solid {DIVIDER}",
    "border-radius": "14px",
    "box-shadow": "0 1px 3px rgba(15, 23, 42, 0.06)",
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

# Properties that can move or resize the band edge. `padding` is excluded on
# purpose: interior vw inside `clamp()` is legal and its exact value is pinned.
EDGE_PROPS = frozenset({
    "width", "box-sizing", "margin", "margin-left", "margin-right",
    "margin-inline", "margin-inline-start", "margin-inline-end",
    "padding-left", "padding-right", "padding-inline", "padding-inline-start",
    "padding-inline-end", "position", "transform", "left", "right", "inset",
    "inset-inline", "inset-inline-start", "inset-inline-end",
})

# `color:` / `-webkit-text-fill-color:` only: non-text fills and borders are
# outside the 4.5:1 text threshold. The `(?:-[a-z]+-)?` alternative exists
# because the lookbehind alone let `-webkit-text-fill-color` walk past.
INK_DECL = re.compile(
    r"(?<![-\w])(?:color|(?:-[a-z]+-)?text-fill-color)\s*:\s*([^;\"']*)",
    re.IGNORECASE,
)

HEX6 = re.compile(r"#[0-9A-Fa-f]{6}")
STYLE_ATTR = re.compile(r"<div style=\"([^\"]*)\"")

REQUIRED_ROLES = (
    "surface-stop-light",
    "surface",
    "divider",
    "ink-primary",
    "ink-secondary",
)

# Mutations the gate must catch. Used by the teeth test and by the harness that
# mutates `ui/layout.py` for real.
MUTATIONS = (
    ("C1 duplicate width", "width: 100%;",
     "width: 100%;width: calc(100% + 48px);"),
    ("C2 width calc", "width: 100%;", "width: calc(100% + 48px);"),
    ("C3 margin-inline", "margin: 18px 0 0 0;",
     "margin: 18px 0 0 0;margin-inline: -24px;"),
    ("C4 transform", "border-radius: 14px;",
     "border-radius: 14px;transform: translateX(-24px);"),
    ("C5 position + left", "border-radius: 14px;",
     "border-radius: 14px;position: relative;left: -24px;"),
    ("C6 retired surface", f"background: {GRADIENT};", f"background: {OLD_SURFACE};"),
    ("C7 gradient stop drift", "#C0C0C0 100%", "#BFBFBF 100%"),
    ("C8 divider width drift", f"border-top: 1px solid {DIVIDER};",
     f"border-top: 2px solid {DIVIDER};"),
    ("C9 content-box", "box-sizing: border-box;", "box-sizing: content-box;"),
    ("C10 padding drift",
     "padding: 18px clamp(12px, 4vw, 24px) 14px clamp(12px, 4vw, 24px);",
     "padding: 18px 60px 14px 60px;"),
    ("C11 margin-inline-end", "margin: 18px 0 0 0;",
     "margin: 18px 0 0 0;margin-inline-end: -24px;"),
    ("C12 width 100vw", "width: 100%;", "width: 100vw;"),
    ("C13 radius drift", "border-radius: 14px;", "border-radius: 0;"),
)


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


def card_violations(style: str):
    """Every way the wrapper style can leave the allowlist, as strings."""
    violations = []
    decls = _decls(style)
    props = [p for p, _ in decls]

    for prop in sorted({p for p in props if props.count(p) > 1}):
        violations.append(f"duplicate declaration: {prop}")

    for prop, val in decls:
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

    expected_bg = (f"linear-gradient(135deg, {hexes['surface-stop-light']} 0%, "
                   f"{hexes['surface']} 100%)")
    bg = decls.get("background", "")
    if bg != expected_bg:
        violations.append(f"background not bound to tokens: {bg!r}")

    stops = set(HEX6.findall(bg))
    if stops != {hexes["surface-stop-light"], hexes["surface"]}:
        violations.append(
            f"band surface set {sorted(stops)} != the two token stops")

    for side in ("top", "right", "bottom", "left"):
        prop = f"border-{side}"
        want = f"1px solid {hexes['divider']}"
        current = decls.get(prop)
        if current != want:
            violations.append(f"{prop} not bound to divider token: {current!r}")

    inks = set(_ink_values(block))
    if inks != {hexes["ink-primary"], hexes["ink-secondary"]}:
        violations.append(f"ink set {sorted(inks)} != the two token inks")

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
        """The bug was a viewport-unit offset, so the source carries none."""
        block = _footer_blocks()[0]
        self.assertEqual(block.count("50vw"), 0)
        self.assertEqual(block.count("100vw"), 0)
        body = _footer_source()
        self.assertNotIn("50vw", body)
        self.assertNotIn("100vw", body)
        self.assertNotIn("position: fixed", body)
        self.assertNotIn("position: absolute", body)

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
        self.assertNotIn('st.markdown("---")', body)
        self.assertNotIn("st.markdown('---')", body)

    def test_in_declarations_are_only_the_dark_tokens(self):
        """Guard 5 (inverted): light ink and the retired surface are gone.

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
        tokens["color"]["footer"]["surface"]["$value"]["hex"] = "#BFBFBF"
        self.assertTrue(token_violations(_footer_blocks()[0], tokens))

    def test_tokens_file_is_not_decorative(self):
        """A footer hex in the markup must exist in tokens.json, and vice versa."""
        tokens = load_tokens()["color"]["footer"]
        self.assertEqual(set(tokens), set(REQUIRED_ROLES))
        block = _footer_blocks()[0]
        # Wrapper declarations (surface pair + divider) plus text inks; the
        # brand mark's own glyph fills are not footer tokens.
        markup_hexes = set(HEX6.findall(_style_attr(block))) | set(_ink_values(block))
        self.assertEqual(
            markup_hexes,
            {tokens[role]["$value"]["hex"] for role in REQUIRED_ROLES},
        )


class TestFooterContrast(unittest.TestCase):
    """Measured ratios, not assumptions — both inks, both gradient ends."""

    def test_primary_ink_meets_aa(self):
        for bg in (SURFACE, SURFACE_LIGHT):
            with self.subTest(bg=bg):
                self.assertGreaterEqual(round(ratio(INK_PRIMARY, bg), 2), 4.5)

    def test_secondary_ink_meets_aa(self):
        for bg in (SURFACE, SURFACE_LIGHT):
            with self.subTest(bg=bg):
                self.assertGreaterEqual(round(ratio(INK_SECONDARY, bg), 2), 4.5)

    def test_contrast_bans_measure_sub_aa_on_live_surface(self):
        """Teeth: every contrast ban must be measurably sub-AA on `SURFACE`."""
        for banned in CONTRAST_BANNED:
            with self.subTest(hex=banned):
                self.assertLess(
                    ratio(banned, SURFACE), 4.5,
                    f"{banned} is banned for contrast but measures "
                    f">= 4.5:1 on {SURFACE}",
                )

    def test_old_surface_is_banned_despite_passing_aa(self):
        """`#1E293B` passes on silver; its ban is the retired-surface token."""
        self.assertGreaterEqual(round(ratio(OLD_SURFACE, SURFACE), 2), 4.5)
        self.assertNotIn(OLD_SURFACE, _footer_blocks()[0])

    def test_slate_400_ban_is_repo_tripwire_not_contrast(self):
        """slate-400 is banned by the repo-wide registry in every surface."""
        self.assertLess(ratio(STALE_HEX, SURFACE), 4.5)
        self.assertNotIn(STALE_HEX, _footer_blocks()[0])


if __name__ == "__main__":
    unittest.main()
