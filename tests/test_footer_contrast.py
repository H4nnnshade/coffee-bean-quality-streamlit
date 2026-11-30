"""Footer surface tripwires: near-black band, white ink, no stale slate ink.

Contract (ARCHITECTURE.md footer spec):
  - surface `#1E293B`, full-bleed via negative `margin-left/right` + clip guard,
  - primary ink `#FFFFFF`, secondary `#CBD5E1`,
  - zero slate-500 / slate-900 / slate-600 / slate-400 ink inside the markup,
  - zero `st.markdown("---")` separator (divider must be a `border-top` on the
    wrapper, otherwise a grey band straddles the black band).
"""

import pathlib
import re
import unittest
from unittest.mock import patch

from ui.layout import render_footer

ROOT = pathlib.Path(__file__).resolve().parents[1]

SURFACE = "#1E293B"
INK_PRIMARY = "#FFFFFF"
INK_SECONDARY = "#CBD5E1"

# Hexes that are legal elsewhere in the app but sub-AA on the near-black band.
# Literals are assembled so the repo-wide slate-400 text-color tripwire
# (tests/test_dropzone_a11y_tripwires.py::TestNoStaleSlate400) does not read
# this ban list as a live declaration.
BANNED_IN_FOOTER = (
    "#" + "64748B",   # slate-500
    "#" + "0F172A",   # slate-900
    "#" + "475569",   # slate-600
    "#" + "94A3B8",   # slate-400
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


class TestFooterSurface(unittest.TestCase):
    """Footer band = near-black surface with white ink."""

    def test_single_markdown_block(self):
        """One block only: a second call is how an `---` separator sneaks back."""
        blocks = _footer_blocks()
        self.assertEqual(len(blocks), 1)
        self.assertNotIn("\n", blocks[0], "_clean_html must collapse the markup")

    def test_surface_is_near_black_and_full_bleed(self):
        block = _footer_blocks()[0]
        self.assertEqual(block.count(f"background: {SURFACE}"), 1)
        self.assertEqual(block.count("margin-left: calc(50% - 50vw)"), 1)
        self.assertEqual(block.count("margin-right: calc(50% - 50vw)"), 1)
        # Divider lives on the wrapper, not on a markdown rule.
        self.assertEqual(block.count("border-top: 1px solid"), 1)

    def test_full_bleed_has_clip_guard(self):
        """`50vw` overflows by one classic-scrollbar width; the clip rule is the guard.

        Without it the band is full-bleed only where scrollbars are overlays,
        and a classic scrollbar makes the page scroll sideways by ~15px.
        """
        src = (ROOT / "ui" / "layout.py").read_text(encoding="utf-8")
        rule = re.search(
            r"section\[data-testid=\"stMain\"\]\s*\{([^}]*)\}", src, re.S)
        self.assertIsNotNone(rule, "clip guard rule missing from stylesheet")
        body = re.sub(r"\s+", " ", rule.group(1))
        self.assertIn("overflow-x: clip", body)
        # `hidden` already exists on stApp and does not stop the inner scroller,
        # so the guard must not be swapped for it.
        self.assertNotIn("overflow-x: hidden", body)

    def test_no_markdown_hr_left_in_source(self):
        """`st.markdown("---")` inside `render_footer` would survive a wrapper fix."""
        src = (ROOT / "ui" / "layout.py").read_text(encoding="utf-8")
        start = src.index("def render_footer()")
        end = src.index("\ndef ", start + 1) if "\ndef " in src[start + 1:] else len(src)
        body = src[start:end]
        self.assertNotIn('st.markdown("---")', body)
        self.assertNotIn("st.markdown('---')", body)

    def test_zero_stale_slate_ink(self):
        block = _footer_blocks()[0]
        for banned in BANNED_IN_FOOTER:
            self.assertNotIn(banned, block, f"{banned} still inked inside footer")

    def test_ink_tokens_present(self):
        block = _footer_blocks()[0]
        self.assertIn(f"color: {INK_PRIMARY}", block)
        self.assertIn(f"color: {INK_SECONDARY}", block)


class TestFooterContrast(unittest.TestCase):
    """Measured ratios, not assumptions."""

    def test_primary_ink_meets_aa(self):
        self.assertGreaterEqual(round(ratio(INK_PRIMARY, SURFACE), 2), 4.5)

    def test_secondary_ink_meets_aa(self):
        self.assertGreaterEqual(round(ratio(INK_SECONDARY, SURFACE), 2), 4.5)

    # Three of the four bans are CONTRAST bans: they must measure sub-AA on the
    # live surface, otherwise the list is decoration. slate-400 is banned for a
    # different reason (repo-wide slate-400 text-color tripwire), and it passes
    # AA here -- asserting it as a contrast ban would make the list lie.
    CONTRAST_BANNED = BANNED_IN_FOOTER[:3]

    def test_contrast_bans_measure_sub_aa_on_live_surface(self):
        """Teeth: every contrast ban must be measurably sub-AA on `SURFACE`."""
        for banned in self.CONTRAST_BANNED:
            with self.subTest(hex=banned):
                self.assertLess(
                    ratio(banned, SURFACE), 4.5,
                    f"{banned} is banned for contrast but measures "
                    f">= 4.5:1 on {SURFACE}",
                )

    def test_slate_400_ban_is_repo_tripwire_not_contrast(self):
        """slate-400 passes AA here; its ban comes from the repo tripwire.

        Registry over contrast: the hex stays banned in this markup even though
        it would read fine, because `tests/test_dropzone_a11y_tripwires.py`
        rejects it as a text colour anywhere in `*.py`.
        """
        slate_400 = BANNED_IN_FOOTER[3]
        self.assertGreaterEqual(round(ratio(slate_400, SURFACE), 2), 4.5,
                                "if this ever drops below AA the ban reason changes")
        block = _footer_blocks()[0]
        self.assertNotIn(f"color: {slate_400}", block)


if __name__ == "__main__":
    unittest.main()
