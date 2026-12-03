"""Unit tests for UI components, state handling, and security sanitization."""

import html
import pathlib
import re
import unittest
from typing import Optional
from unittest.mock import MagicMock, patch
import pandas as pd
from PIL import Image

from ui.components import (
    render_prediction_badge,
    render_probability_chart,
    render_compact_probability_rows,
    render_comparison_card,
    render_model_result_card,
    render_comparison_section,
    render_image_metadata,
    render_image_preview,
    render_idle_state,
    render_loading_state,
    render_empty_state,
    render_error_state,
    render_kpi_metrics_bar,
    render_export_buttons,
    _set_split_from_button,
    CLASS_COLORS,
    CLASS_CHIP_COLORS,
    CLASS_LIGHT_BG,
    CLASS_MAP,
    RELATIVE_SCORE_NOTE,
    RELATIVE_SCORE_NOTE_SHORT,
)
from core.schemas import ComparisonResult, PerModelResult
from ui.layout import render_header


class DummyProbability:
    def __init__(self, label: str, display_name: str, score: float):
        self.label = label
        self.display_name = display_name
        self.score = score


class DummyInferenceResult:
    def __init__(
        self,
        model_name: str,
        predicted_class: str,
        display_name: str,
        confidence: float,
        probabilities: list,
        inference_time_ms: float,
        margins: Optional[tuple] = None,
        needs_review: bool = False,
    ):
        self.model_name = model_name
        self.predicted_class = predicted_class
        self.display_name = display_name
        self.confidence = confidence
        self.probabilities = probabilities
        self.inference_time_ms = inference_time_ms
        # §19.12: set explicitly so the review flag never depends on getattr falling
        # back to a default. An absent attribute makes a negative assertion vacuous.
        self.margins = margins
        self.needs_review = needs_review


class TestUIComponents(unittest.TestCase):
    def setUp(self):
        self.dummy_probs = [
            DummyProbability("defect", "Defect", 0.05),
            DummyProbability("longberry", "Longberry", 0.10),
            DummyProbability("peaberry", "Peaberry", 0.80),
            DummyProbability("premium", "Premium", 0.05),
        ]
        self.dummy_result = DummyInferenceResult(
            model_name="MobileNetV3-Small",
            predicted_class="peaberry",
            display_name="Peaberry",
            confidence=0.80,
            probabilities=self.dummy_probs,
            inference_time_ms=42.5,
        )

    @patch("streamlit.markdown")
    def test_render_prediction_badge(self, mock_markdown):
        render_prediction_badge("Peaberry", 0.80, "peaberry")
        mock_markdown.assert_called_once()
        call_arg = mock_markdown.call_args[0][0]
        self.assertIn("Peaberry", call_arg)
        self.assertIn("80.00%", call_arg)

    @patch("streamlit.markdown")
    def test_render_prediction_badge_xss_sanitization(self, mock_markdown):
        """Verify HTML injection payload is escaped (CWE-79)."""
        malicious_input = "<script>alert('xss')</script>"
        render_prediction_badge(malicious_input, 0.50, "defect")
        call_arg = mock_markdown.call_args[0][0]
        self.assertNotIn("<script>", call_arg)
        self.assertIn("&lt;script&gt;", call_arg)

    @patch("streamlit.markdown")
    def test_render_prediction_badge_surface_is_white_with_neutral_border(self, mock_markdown):
        """Kartu prediksi: body putih solid + border netral + shadow (spec @dara).

        Regresi yang dijaga: gradient tint 135deg (yang terbaca sebagai noda gelap)
        tidak boleh kembali, dan aksen kelas hanya boleh lewat border kiri.
        """
        render_prediction_badge("Premium", 0.91, "premium")
        rendered = mock_markdown.call_args[0][0]

        self.assertNotIn("linear-gradient", rendered)
        self.assertIn("background: #FFFFFF;", rendered)
        self.assertIn("border: 1px solid #E2E8F0;", rendered)
        self.assertIn("border-left: 4px solid " + CLASS_CHIP_COLORS["premium"], rendered)
        self.assertIn("box-shadow:", rendered)
        self.assertNotIn("box-shadow: none", rendered)
        # Tint lama tidak boleh jadi latar kartu lagi — baik bentuk gradient
        # (``#ECFDF5 0%``) maupun flat ``background: #ECFDF5``.
        for tint in CLASS_LIGHT_BG.values():
            self.assertNotIn(tint, rendered)

    @patch("streamlit.markdown")
    def test_render_prediction_badge_left_accent_meets_text_contrast(self, mock_markdown):
        """Border kiri 4px wajib pakai token chip yang lolos >= 4.5:1 vs putih."""
        for key, hexv in CLASS_CHIP_COLORS.items():
            with self.subTest(cls=key):
                render_prediction_badge("X", 0.5, key)
                rendered = "".join(str(c[0][0]) for c in mock_markdown.call_args_list)
                self.assertIn("border-left: 4px solid " + hexv, rendered)
                self.assertNotIn("border-left: 4px solid #DC2626", rendered)
                self.assertNotIn("border-left: 4px solid #D97706", rendered)
                self.assertNotIn("border-left: 4px solid #059669", rendered)
                mock_markdown.reset_mock()

    @patch("streamlit.dataframe")
    @patch("streamlit.columns")
    @patch("streamlit.markdown")
    def test_render_comparison_section_xss_sanitization(
        self, mock_markdown, mock_cols, mock_dataframe
    ):
        """Verify consensus banner escapes injected display_name."""
        mock_cols.side_effect = lambda spec, **kwargs: [
            MagicMock() for _ in range(len(spec) if isinstance(spec, (list, tuple)) else spec)
        ]
        malicious_name = "<img src=x onerror=alert(1)>"
        results = [
            DummyInferenceResult("MobileNet", "peaberry", malicious_name, 0.9, self.dummy_probs, 20.0),
            DummyInferenceResult("ShuffleNet", "peaberry", malicious_name, 0.9, self.dummy_probs, 20.0),
        ]
        render_comparison_section(results)
        html_calls = [c[0][0] for c in mock_markdown.call_args_list if c[0]]
        full_rendered = " ".join(str(h) for h in html_calls)
        self.assertNotIn("<img src=x", full_rendered)
        self.assertIn("&lt;img src=x", full_rendered)

    @patch("streamlit.altair_chart")
    def test_render_probability_chart(self, mock_altair_chart):
        render_probability_chart(self.dummy_probs)
        mock_altair_chart.assert_called_once()

        chart = mock_altair_chart.call_args.args[0]
        spec = chart.to_dict()
        self.assertEqual(spec["layer"][0]["encoding"]["x"]["scale"]["domain"], [0, 122])
        self.assertEqual(spec["layer"][1]["encoding"]["text"]["field"], "LabelDiagram")
        self.assertEqual(spec["layer"][1]["encoding"]["text"]["type"], "nominal")
        self.assertFalse(spec["layer"][0]["encoding"]["y"]["axis"]["labels"])
        self.assertFalse(spec["layer"][1]["encoding"]["y"]["axis"]["labels"])
        self.assertEqual(spec["layer"][1]["mark"]["dx"], 8)
        self.assertEqual(spec["layer"][1]["encoding"]["x"]["scale"]["domain"], [0, 122])
        self.assertEqual(spec["layer"][0]["encoding"]["x"]["title"], "Skor relatif (%)")

        # Siklus A: nama field Vega wajib ikut berganti 8/8 dalam satu fungsi.
        # Tanpa assert ini, grep == 0 bisa hijau sementara spec resolve gagal
        # (chart blank), bukan cuma label salah.
        spec_json = chart.to_json()
        # Field name must survive JSON serialisation (to_json emits
        # {"field": "Skor relatif"}, not the "Skor relatif:Q" shorthand),
        # so assert on the field value, not the shorthand form.
        self.assertNotIn("Probabilitas", spec_json)
        # 4 dataset rows + tooltip + x + text-x + 2 sort = 9 occurrences.
        self.assertEqual(spec_json.count('"Skor relatif"'), 9)
        self.assertEqual(spec["layer"][0]["encoding"]["x"]["axis"]["values"], [0, 25, 50, 75, 100])
        self.assertEqual(spec["layer"][0]["encoding"]["x"]["axis"]["gridColor"], "#F1F5F9")
        self.assertEqual(spec["layer"][0]["encoding"]["x"]["axis"]["format"], ".0f")

        source = spec["datasets"][next(iter(spec["datasets"]))]
        percentages = [row["Persen"] for row in source]
        self.assertEqual(percentages, ["5.0%", "10.0%", "80.0%", "5.0%"])
        labels = [row["LabelDiagram"] for row in source]
        self.assertEqual(labels, [
            "Defect · 5.0%", "Longberry · 10.0%", "Peaberry · 80.0%", "Premium · 5.0%",
        ])
        self.assertEqual(spec["layer"][1]["encoding"]["y"], spec["layer"][0]["encoding"]["y"])

    @patch("streamlit.altair_chart")
    def test_render_probability_chart_uses_legacy_width_api_when_needed(self, mock_chart):
        render_probability_chart(self.dummy_probs)
        mock_chart.assert_called_once()
        self.assertEqual(mock_chart.call_args.kwargs, {"use_container_width": True})

    @patch("streamlit.altair_chart")
    def test_render_probability_chart_uses_stretch_width_when_supported(self, mock_chart):
        supported_signature = MagicMock(parameters={"width": object()})
        with patch("ui.components.inspect.signature", return_value=supported_signature):
            render_probability_chart(self.dummy_probs)
        self.assertEqual(mock_chart.call_args.kwargs, {"width": "stretch"})

    @patch("streamlit.metric")
    @patch("streamlit.markdown")
    @patch("streamlit.caption")
    @patch("ui.components.render_probability_chart")
    def test_render_model_result_card(
        self, mock_chart, mock_caption, mock_markdown, mock_metric
    ):
        render_model_result_card(self.dummy_result)
        self.assertTrue(mock_metric.called)
        self.assertTrue(mock_chart.called)

    @patch("streamlit.dataframe")
    @patch("streamlit.columns")
    @patch("streamlit.markdown")
    def test_render_comparison_section(
        self, mock_markdown, mock_cols, mock_dataframe
    ):
        mock_cols.side_effect = lambda spec, **kwargs: [
            MagicMock() for _ in range(len(spec) if isinstance(spec, (list, tuple)) else spec)
        ]
        results = [
            self.dummy_result,
            DummyInferenceResult("ShuffleNetV2", "peaberry", "Peaberry", 0.78, self.dummy_probs, 38.2),
            DummyInferenceResult("EfficientNet-B0", "peaberry", "Peaberry", 0.85, self.dummy_probs, 55.1),
        ]
        render_comparison_section(results)
        self.assertTrue(mock_dataframe.called)

    @patch("streamlit.info")
    @patch("streamlit.expander")
    def test_render_idle_state(self, mock_expander, mock_info):
        render_idle_state()
        mock_info.assert_called_once()

    @patch("streamlit.spinner")
    def test_render_loading_state(self, mock_spinner):
        render_loading_state()
        mock_spinner.assert_called_once()

    @patch("streamlit.button")
    @patch("streamlit.warning")
    def test_render_empty_state(self, mock_warning, mock_button):
        render_empty_state("60-20-20", "70-15-15")
        mock_warning.assert_called_once()
        self.assertIn("60-20-20", mock_warning.call_args[0][0])
        mock_button.assert_called_once()
        self.assertIn("70-15-15", mock_button.call_args[0][0])
        self.assertEqual(mock_button.call_args[1].get("on_click"), _set_split_from_button)
        self.assertEqual(mock_button.call_args[1].get("args"), ("70-15-15",))

    def test_empty_state_button_changes_split(self):
        """Verify callback setter changes split without StreamlitAPIException (D6/T6)."""
        mock_session = {}
        _set_split_from_button("70-15-15", mock_session)
        self.assertEqual(mock_session["kpi_split_selector"], "70-15-15")

    @patch("streamlit.download_button")
    @patch("streamlit.columns")
    @patch("streamlit.markdown")
    def test_render_export_buttons(self, mock_markdown, mock_cols, mock_download):
        """Verify export buttons render CSV and JSON download buttons."""
        mock_cols.return_value = [MagicMock(), MagicMock()]
        comp = ComparisonResult(
            split_ratio="60-20-20",
            models=[],
            degraded=False,
            failed_count=0,
            total_time_ms=10.0,
        )
        render_export_buttons(comp)
        self.assertEqual(mock_download.call_count, 2)

    @patch("streamlit.markdown")
    def test_render_image_metadata(self, mock_markdown):
        """Verify image metadata card displays dimension, channel, and tensor information."""
        img = Image.new("RGB", (320, 240))
        render_image_metadata(img)
        mock_markdown.assert_called_once()
        html_arg = mock_markdown.call_args[0][0]
        self.assertIn("320 × 240 px", html_arg)
        self.assertIn("1 × 3 × 224 × 224", html_arg)
        self.assertIn("RGB (24-bit)", html_arg)

    @patch("streamlit.image")
    @patch("streamlit.markdown")
    def test_render_image_preview(self, mock_markdown, mock_image):
        """Verify image preview header and display call."""
        img = Image.new("RGB", (320, 240))
        render_image_preview(img)
        mock_markdown.assert_called_once()
        mock_image.assert_called_once_with(img, width="stretch")

    @patch("streamlit.error")
    @patch("streamlit.button")
    def test_render_error_state(self, mock_button, mock_error):
        render_error_state("Failed inference message")
        mock_error.assert_called_once()
        self.assertIn("Failed inference message", mock_error.call_args[0][0])

    @patch("streamlit.markdown")
    def test_render_header_has_single_logo_and_dashboard_hierarchy(self, mock_markdown):
        """Assert header identity, alignment, responsive wrapping, and truthful content."""
        render_header()
        mock_markdown.assert_called_once()
        html_arg = mock_markdown.call_args[0][0]
        self.assertEqual(html_arg.count("<svg "), 2)
        self.assertEqual(html_arg.count("Arabica Vision AI"), 1)
        self.assertIn("align-items:center;gap:6px;", html_arg)
        self.assertEqual(html_arg.count("<div "), html_arg.count("</div>"))
        self.assertIn("<h1 class=\"brand-title\" style=\"white-space:nowrap;margin:0", html_arg)
        self.assertIn("justify-content:center;", html_arg)
        self.assertEqual(html_arg.count("Studio Unggah Inspeksi"), 1)
        self.assertEqual(html_arg.count("coffee_brand_grad"), 2)
        self.assertIn("v2.5 • Studio", html_arg)
        self.assertIn("Alur analisis: unggah citra · periksa metadata · tinjau hasil klasifikasi", html_arg)
        self.assertIn("display:flex;align-items:center;gap:12px;flex-wrap:nowrap;", html_arg)
        self.assertNotIn("align-self:flex-start", html_arg)
        self.assertIn("width:46px;height:46px;flex:0 0 46px", html_arg)
        identity_row = html_arg.split("class=\"brand-identity-row\"", 1)[1]
        self.assertIn("<h1 class=\"brand-title\"", identity_row)
        self.assertIn("class=\"brand-version\"", identity_row)
        self.assertIn("width:46px;height:46px;flex:0 0 46px", identity_row)
        self.assertIn("gap:12px;flex-wrap:nowrap;min-width:0;", identity_row)
        self.assertIn("gap:8px;flex-wrap:nowrap;min-width:0;min-height:46px;", identity_row)
        self.assertIn("Studio Unggah Inspeksi Citra", html_arg)
        self.assertIn("Analisis mutu biji kopi Arabika", html_arg)
        self.assertIn("margin:8px 0 0 58px", html_arg)
        self.assertIn("margin:4px 0 0 58px", html_arg)
        self.assertIn("class=\"brand-identity-row\"", html_arg)
        self.assertIn("white-space:nowrap", html_arg)
        title_line = html_arg.split("<h1", 1)[1].split("</h1>", 1)[0]
        self.assertIn("margin:0", title_line)
        self.assertNotIn("transform:", title_line)
        self.assertNotIn("translateY", title_line)
        self.assertNotIn("padding-top", title_line)
        self.assertNotIn("margin-top", title_line)
        self.assertIn("line-height:1.2", title_line)
        self.assertIn("min-width:0;", identity_row)
        self.assertIn("align-items:center", html_arg)
        self.assertIn("flex-wrap:wrap", html_arg)
        self.assertNotIn("transform:", html_arg)
        self.assertNotIn("translateY", html_arg)
        self.assertNotIn("padding-top", html_arg.split("<h1", 1)[1].split("</h1>", 1)[0])
        self.assertNotIn("Studio Unggah & Inspeksi Citra", html_arg)
        self.assertNotIn("3 arsitektur model", html_arg)
        self.assertNotIn("arsitektur model", html_arg)
        self.assertNotIn("Split 60:20:20", html_arg)
        self.assertNotIn("ready", html_arg.lower())
        self.assertNotIn("online", html_arg.lower())

    @patch("streamlit.markdown")
    def test_render_header_has_aligned_identity_and_context_icons(self, mock_markdown):
        render_header()
        html_arg = mock_markdown.call_args[0][0]
        self.assertEqual(html_arg.count("<svg "), 2)
        self.assertEqual(html_arg.count("coffee_brand_grad"), 2)
        self.assertIn("Studio Unggah Inspeksi Citra", html_arg)
        self.assertIn("align-items:center;gap:6px;", html_arg)

    @patch("streamlit.radio")
    @patch("streamlit.popover")
    @patch("streamlit.columns")
    @patch("streamlit.markdown")
    def test_render_kpi_metrics_bar_dynamic_split(self, mock_markdown, mock_cols, mock_popover, mock_radio):
        mock_cols.return_value = [MagicMock(), MagicMock(), MagicMock(), MagicMock()]
        mock_popover.return_value.__enter__.return_value = MagicMock()
        mock_radio.side_effect = lambda *args, **kwargs: kwargs.get("options", ["60-20-20"])[kwargs.get("index", 0)]

        # Test default split
        chosen = render_kpi_metrics_bar()
        self.assertEqual(chosen, "60-20-20")
        # WCAG 4.1.2: popover trigger must carry a non-empty accessible name
        mock_popover.assert_called_with(
            "Pilih skenario split", help="Klik untuk memilih skenario rasio dataset"
        )
        self.assertEqual(mock_radio.call_args[1]["index"], 0)

        # Check card content rendered exact title, icon, and split text
        calls = [c[0][0] for c in mock_markdown.call_args_list if c[0]]
        full_text = " ".join(str(c) for c in calls)
        self.assertIn("Skenario Riset", full_text)
        self.assertIn("60:20:20 Split", full_text)
        self.assertIn("Train • Val • Test Stratified", full_text)

        # Test custom split
        mock_popover.reset_mock()
        mock_radio.reset_mock()
        mock_markdown.reset_mock()
        chosen = render_kpi_metrics_bar(selected_split="70-15-15")
        self.assertEqual(chosen, "70-15-15")
        self.assertEqual(mock_radio.call_args[1]["index"], 1)

        calls = [c[0][0] for c in mock_markdown.call_args_list if c[0]]
        full_text = " ".join(str(c) for c in calls)
        self.assertIn("70:15:15 Split", full_text)

        # Verify format_func renders cleanly
        format_func = mock_radio.call_args[1]["format_func"]
        self.assertEqual(format_func("70-15-15"), "70:15:15 Split")
        self.assertEqual(format_func("80-10-10"), "80:10:10 Split")

    @patch("streamlit.radio")
    @patch("streamlit.popover")
    @patch("streamlit.columns")
    @patch("streamlit.markdown")
    def test_render_kpi_metrics_bar_themed_colors(self, mock_markdown, mock_cols, mock_popover, mock_radio):
        """Verify the 4 KPI cards use the high-dynamic-range crypto gradients (ARCHITECTURE.md §19)."""
        mock_cols.return_value = [MagicMock(), MagicMock(), MagicMock(), MagicMock()]
        mock_popover.return_value.__enter__.return_value = MagicMock()
        render_kpi_metrics_bar()

        calls = [c[0][0] for c in mock_markdown.call_args_list if c[0]]
        full_text = " ".join(str(c) for c in calls)

        # Keempat kartu memakai arah 115deg sesuai §19.
        self.assertNotIn("linear-gradient(135deg, #", full_text)

        # §19.11: palet §19.2 dipulihkan (pekat, ink putih). Empat gradient beku.
        self.assertIn("linear-gradient(115deg, #008572 0%, #0071EF 100%)", full_text)
        self.assertIn("linear-gradient(115deg, #7047EB 0%, #E50B6A 100%)", full_text)
        self.assertIn("linear-gradient(115deg, #BC5A00 0%, #EC002B 100%)", full_text)
        self.assertIn("linear-gradient(115deg, #4E36E2 0%, #7B55FF 100%)", full_text)

        # Chrome putih-alpha: di atas fill pekat, border solid slate tak terlihat.
        # §19.11: hitung PER-CALL, bukan assertIn hadir-saja. Empat kartu KPI =
        # empat pemanggilan st.markdown terpisah, jadi hitung global saja bisa
        # dipusatkan di satu kartu (mutasi (8,0,0,0) hijau di bentuk global).
        blocks = [str(c) for c in calls]
        cards = [b for b in blocks if "linear-gradient(115deg" in b]
        self.assertEqual(len(cards), 4)          # kartu hilang/duplikat/ketuker

        # Glow wajib berwarna stop1 KARTU ITU, bukan sekadar "keempat warna ada".
        # Tanpa pairing, tukar glow Engine <-> Kelas tetap hijau di hitung global.
        GLOW_OF_STOP1 = {
            "#008572": "rgba(0, 133, 114, 0.40)",
            "#7047EB": "rgba(112, 71, 235, 0.40)",
            "#BC5A00": "rgba(188, 90, 0, 0.40)",
            "#4E36E2": "rgba(78, 54, 226, 0.40)",
        }
        seen_stop1 = []
        for b in cards:
            stop1_match = re.search(r"linear-gradient\(115deg, (#[0-9A-F]{6})", b)
            self.assertIsNotNone(stop1_match, "kartu KPI tanpa stop1 terbaca")
            stop1 = stop1_match.group(1)
            seen_stop1.append(stop1)
            self.assertIn(stop1, GLOW_OF_STOP1)
            self.assertEqual(b.count("border: 1px solid rgba(255, 255, 255, 0.20)"), 1)
            self.assertEqual(b.count("background: rgba(255, 255, 255, 0.22)"), 1)
            self.assertEqual(b.count("text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45)"), 2)
            self.assertEqual(b.count("box-shadow: 0 8px 24px -4px rgba("), 1)
            self.assertEqual(b.count("color: #FFFFFF"), 4)
            # Pairing: glow satu-satunya di kartu ini wajib warna stop1-nya sendiri.
            self.assertEqual(
                b.count(f"box-shadow: 0 8px 24px -4px {GLOW_OF_STOP1[stop1]}"), 1
            )
        self.assertEqual(sorted(seen_stop1), sorted(GLOW_OF_STOP1))

        # Lapis kedua: hitung global. Tidak menutup konsentrasi, tapi mengunci total.
        self.assertEqual(full_text.count("border: 1px solid rgba(255, 255, 255, 0.20)"), 4)
        self.assertEqual(full_text.count("background: rgba(255, 255, 255, 0.22)"), 4)
        self.assertEqual(full_text.count("text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45)"), 8)
        self.assertEqual(full_text.count("box-shadow: 0 8px 24px -4px rgba("), 4)

        # Ink #FFFFFF wajib: #0F172A gagal di Protokol (2.51:1) & Skenario (3.22:1).
        # Count lock: satu saja diturunkan ke rgba(...,0.88) tanpa ini lolos.
        self.assertEqual(full_text.count("color: #FFFFFF"), 16)
        self.assertNotIn("color: #0F172A", full_text)
        # Anti-alpha-ink: teks putih wajib solid (ARCHITECTURE.md §19.1 butir 4).
        self.assertNotIn("; color: rgba(255, 255, 255", full_text)
        self.assertNotIn(" color: rgba(255, 255, 255", full_text)

        # Gigi penambahan deklarasi: count == 16 hanya menangkap substitusi.
        # Pakai regex yang SUDAH ada di file ini (TestNoStaleHexTextColor) supaya
        # tidak ada dua sumber kebenaran berbeda untuk deklarasi warna teks.
        vals = [v.strip() for v in TestNoStaleHexTextColor._TEXT_COLOR_DECL.findall(full_text)]
        self.assertEqual(len(vals), 17)                              # anti-penambahan
        self.assertEqual(sorted(set(vals)), ["#1E293B", "#FFFFFF"])  # nilai terbatas
        self.assertEqual(vals.count("#FFFFFF"), 16)                  # jumlah ink

        # Glow & text-shadow sudah dihitung per-call di atas (§19.11);
        # assertIn hadir-saja dihapus karena itulah lubang yang ditutup.

        # Varian pastel (SUPERSEDED oleh §19.11) tidak boleh kembali.
        for pastel in ("#CFF9F0", "#EDE4FF", "#FFEBD6", "#E4E1FF"):
            self.assertNotIn(pastel, full_text)


class TestRenderComparisonCard(unittest.TestCase):
    """Unit tests for render_comparison_card (ARCHITECTURE.md §13 Opsi A)."""

    def setUp(self):
        self.dummy_probs = [
            DummyProbability("defect", "Defect", 0.05),
            DummyProbability("peaberry", "Peaberry", 0.80),
            DummyProbability("premium", "Premium", 0.15),
        ]
        self.dummy_result = DummyInferenceResult(
            model_name="MobileNetV3-Small",
            predicted_class="peaberry",
            display_name="Peaberry",
            confidence=0.80,
            probabilities=self.dummy_probs,
            inference_time_ms=42.5,
        )

    @patch("streamlit.metric")
    @patch("streamlit.markdown")
    @patch("streamlit.caption")
    @patch("ui.components.render_compact_probability_rows")
    @patch("ui.components.render_probability_chart")
    def test_comparison_card_uses_compact_not_altair(
        self, mock_altair, mock_compact, mock_caption, mock_markdown, mock_metric
    ):
        """render_comparison_card must call render_compact_probability_rows, not render_probability_chart."""
        render_comparison_card(self.dummy_result)
        self.assertTrue(mock_compact.called, "render_compact_probability_rows must be called")
        self.assertFalse(mock_altair.called, "render_probability_chart must NOT be called")

    @patch("streamlit.metric")
    @patch("streamlit.markdown")
    @patch("streamlit.caption")
    @patch("ui.components.render_compact_probability_rows")
    def test_comparison_card_calls_metric(
        self, mock_compact, mock_caption, mock_markdown, mock_metric
    ):
        """render_comparison_card must render confidence and latency metrics."""
        render_comparison_card(self.dummy_result)
        self.assertTrue(mock_metric.called)


class TestComparisonCardReviewStrip(unittest.TestCase):
    """B2a review strip in render_comparison_card (ARCHITECTURE.md §19.12).

    Guard shape is a *relation*, never an absolute block count: how many
    st.markdown calls a card emits depends on which inner renderers the test
    mocks (tests:514 mocks render_compact_probability_rows), so `len(blocks) == 4`
    would go red on correct code. Predicate is whitespace-tolerant because
    _clean_html preserves interior spacing verbatim.
    """

    STRIP_RE = re.compile(
        r"border-top:\s*1px solid #E2E8F0.*border-bottom:\s*1px solid #E2E8F0", re.S
    )
    # §19.12 / ARCHITECTURE.md:712 — no brown-orange chrome may enter the strip.
    BANNED_HEXES = ("#B45309", "#78350F", "#451A03", "#92400E")

    def _render_blocks(self, result):
        """Render one comparison card with only Streamlit primitives mocked.

        Inner renderers stay real on purpose so the block list reflects the
        shipped card rather than the fixture's mock surface.
        """
        with patch("streamlit.markdown") as mock_markdown, \
                patch("streamlit.metric"), \
                patch("streamlit.caption"), \
                patch("streamlit.container"), \
                patch("streamlit.columns",
                      side_effect=lambda spec: [MagicMock() for _ in range(
                          spec if isinstance(spec, int) else len(spec))]):
            render_comparison_card(result)
        return [call[0][0] for call in mock_markdown.call_args_list]

    def _strips(self, blocks):
        return [block for block in blocks if self.STRIP_RE.search(block)]

    # §19.12 / ARCHITECTURE.md:786 — modes that kill wrapping must never enter
    # the strip style. Presence of `overflow-wrap` alone stays green while the
    # property is dead: `white-space:nowrap` + `overflow-wrap:anywhere` measured
    # 83px overflow in a 260px cell. Deny-list is what makes the assert bite.
    #
    # Six tokens, stored already normalized: `white-space`, `text-overflow`,
    # `overflow:hidden`, `overflow-x:hidden`, `overflow-y:hidden`, `max-height`.
    # `max-height` clips the second line (measured 18px vClip at 260px CSS);
    # `overflow-y:hidden` is banned for its side effect, not for clipping --
    # it forces computed `overflow-x` to `auto`, turning the strip into a
    # horizontal scroll container, the class `overflow-x:hidden` already covers
    # on the other axis. A spaced token (`"overflow: hidden"`) would let the
    # minified form walk: the stylesheet itself writes `overflow-wrap:anywhere`.
    WRAP_KILLERS = (
        "white-space",
        "text-overflow",
        "overflow:hidden",
        "overflow-x:hidden",
        "overflow-y:hidden",
        "max-height",
    )

    # Every mutation class the source gate must catch. The minified, uppercase,
    # and tab-separated forms are the ones a spaced deny-list let through.
    WRAP_MUTATIONS = (
        ("M1 drop overflow-wrap", ""),
        ("M2 white-space:nowrap", "overflow-wrap: anywhere;white-space:nowrap;"),
        ("M3 overflow-x:hidden minified", "overflow-wrap: anywhere;overflow-x:hidden;"),
        ("M4 text-overflow", "overflow-wrap: anywhere;text-overflow:ellipsis;"),
        ("M5 overflow:hidden minified", "overflow-wrap: anywhere;overflow:hidden;"),
        ("M6 OVERFLOW: HIDDEN", "overflow-wrap: anywhere;OVERFLOW: HIDDEN;"),
        ("M7 overflow:\\thidden", "overflow-wrap: anywhere;overflow:\thidden;"),
        ("M8' max-height:32px", "overflow-wrap: anywhere;max-height:32px;"),
        ("M9 overflow-y:hidden", "overflow-wrap: anywhere;overflow-y:hidden;"),
    )

    @staticmethod
    def _norm(css):
        """Normalize for deny-list matching: collapse `\\s+`, lowercase.

        Widening only -- normalization can never redden a legitimate strip; it
        only makes minified (`overflow:hidden`) and uppercase (`OVERFLOW:
        HIDDEN`) forms visible. Presence is normalized by the same rule, so the
        strip's own `overflow-wrap: anywhere` (spaced in source) matches the
        normalized needle and a legit tree never false-fails.

        BOUNDARY, stated so this is never read as complete: `overflow:/*x*/hidden`
        and `white\\2d space` survive normalization -- comment-split and
        CSS-escaped declarations need a tokenizer, not a regex. Those are
        carried by A6 DOM geometry (`strip.scrollWidth == strip.clientWidth`,
        `stMain.scrollWidth == clientWidth`), outside this repo.
        """
        return re.sub(r"\s+", "", css).lower()

    def _assert_wrap_contract(self, strip):
        """Wrap contract, source layer: presence + six-token deny-list.

        Layer 2 (DOM geometry: `strip.scrollWidth == strip.clientWidth` and
        `stMain.scrollWidth == clientWidth` with unbreakable token content) lives
        in A6 outside the repo -- there is no browser dep in `tests/`. Stated
        explicitly so this assert is never read as geometry proof.
        """
        norm = self._norm(strip)
        self.assertIn("overflow-wrap:anywhere", norm)
        for killer in self.WRAP_KILLERS:
            self.assertNotIn(killer, norm, killer)

    def test_known_mutations_are_caught(self):
        """Nine source mutations, nine FAILs -- minified/uppercase/tab included."""
        strip = self._strips(self._render_blocks(self._flagged()))[0]
        self._assert_wrap_contract(strip)
        needle = "overflow-wrap: anywhere;"
        self.assertEqual(strip.count(needle), 1)
        for label, replacement in self.WRAP_MUTATIONS:
            with self.subTest(mutation=label):
                mutated = strip.replace(needle, replacement, 1)
                self.assertNotEqual(mutated, strip, label)
                with self.assertRaises(AssertionError, msg=label):
                    self._assert_wrap_contract(mutated)

    def _flagged(self, **overrides):
        kwargs = dict(
            model_name="ShuffleNetV2",
            predicted_class="peaberry",
            display_name="Peaberry",
            confidence=0.71,
            probabilities=[],
            inference_time_ms=31.0,
            margins=(0.35, -1.48, -0.27, -0.62),   # gap 0.62 -> review
            needs_review=True,
        )
        kwargs.update(overrides)
        return DummyInferenceResult(**kwargs)

    def test_review_strip_rendered_when_flagged(self):
        """Flag True -> exactly one strip block, separator grammar, zero banned hex."""
        strips = self._strips(self._render_blocks(self._flagged()))
        self.assertEqual(len(strips), 1)
        strip = strips[0]
        self.assertGreater(len(strip), 0)
        self._assert_wrap_contract(strip)
        self.assertNotIn("\n", strip)
        self.assertNotIn("border-left", strip)
        self.assertNotIn("border-radius", strip)
        self.assertIn("Perlu review manual", strip)
        self.assertNotIn("%", strip)
        self.assertNotIn("#0F172A", strip)
        for banned in self.BANNED_HEXES:
            self.assertEqual(strip.count(banned), 0)

    def test_review_strip_absent_when_flag_false(self):
        """Flag False explicit (attribute present) -> strip never renders."""
        result = self._flagged(margins=(2.0, -0.5, -0.5, -0.5), needs_review=False)
        self.assertEqual(self._strips(self._render_blocks(result)), [])

    def test_review_strip_absent_on_failed_status(self):
        """Failed branch returns before the strip: no strip even with flag True."""
        result = self._flagged()
        result.status = "error"
        result.error_code = "ARTIFACT_MISSING"
        self.assertEqual(self._strips(self._render_blocks(result)), [])

    def test_review_strip_sits_above_prediction_badge(self):
        """Strip precedes the prediction badge; badge survives (not replaced)."""
        blocks = self._render_blocks(self._flagged())
        strips = [i for i, b in enumerate(blocks) if self.STRIP_RE.search(b)]
        # Consensus banner also carries a 4px left accent, so exclude it by its text.
        badges = [i for i, b in enumerate(blocks)
                  if "border-left: 4px solid" in b and "konsensus" not in b.lower()]
        self.assertEqual(len(strips), 1)
        self.assertEqual(len(badges), 1)
        self.assertLess(strips[0], badges[0])

    def test_review_strip_delegates_to_permodelresult_property(self):
        """Real PerModelResult: strip follows the computed property, not a fallback."""
        tight = PerModelResult(
            model_key="***", status="ok", predicted_class="peaberry",
            confidence=0.71, probabilities={}, error_code=None, latency_ms=31.0,
            margins=(0.35, -1.48, -0.27, -0.62),
        )
        wide = PerModelResult(
            model_key="***", status="ok", predicted_class="premium",
            confidence=0.80, probabilities={}, error_code=None, latency_ms=28.0,
            margins=(2.0, -0.5, -0.5, -0.5),
        )
        self.assertTrue(tight.needs_review)
        self.assertFalse(wide.needs_review)
        self.assertEqual(len(self._strips(self._render_blocks(tight))), 1)
        self.assertEqual(self._strips(self._render_blocks(wide)), [])

    # --- §19.12 fail-closed derive branch (object without needs_review) ---

    class _NoReviewAttr:
        """Duck-typed result with no `needs_review` attribute at all.

        Deliberately *not* a DummyInferenceResult: that fixture always sets the
        attribute now, so it can never exercise the derive path.
        """

        def __init__(self, margins):
            self.model_key = "ShuffleNetV2"
            self.status = "ok"
            self.predicted_class = "peaberry"
            self.display_name = "Peaberry"
            self.confidence = 0.71
            self.probabilities = []
            self.inference_time_ms = 31.0
            self.margins = margins

    def test_review_strip_derives_from_margins_when_attr_absent(self):
        """No attribute + tight margins -> derived rule flags it (fail-CLOSED)."""
        result = self._NoReviewAttr((0.35, -1.48, -0.27, -0.62))   # gap 0.62
        self.assertFalse(hasattr(result, "needs_review"))
        with self.assertLogs(level="WARNING"):
            strips = self._strips(self._render_blocks(result))
        self.assertEqual(len(strips), 1)
        self.assertIn("Perlu review manual", strips[0])

    def test_review_strip_derives_no_flag_when_margins_wide(self):
        """No attribute + wide margins -> derivation returns False, zero strip."""
        result = self._NoReviewAttr((2.0, -0.5, -0.5, -0.5))       # gap 2.50
        with self.assertLogs(level="WARNING"):
            strips = self._strips(self._render_blocks(result))
        self.assertEqual(strips, [])

    def test_review_strip_survives_bad_margin_shape(self):
        """Wrong-length margins -> degraded strip, not a silent clean card.

        The rule could not be evaluated, so the card must say so in pixels:
        one strip, copy "review tidak tersedia", one warning line.
        """
        result = self._NoReviewAttr((1.0, 2.0))                    # shape error
        with self.assertLogs(level="WARNING") as logs:
            strips = self._strips(self._render_blocks(result))
        self.assertEqual(len(strips), 1)
        self.assertIn("review tidak tersedia", strips[0])
        self._assert_wrap_contract(strips[0])
        joined = "\n".join(logs.output)
        self.assertIn("derivation failed", joined)

    def test_review_derive_degrades_loudly_when_rule_symbol_missing(self):
        """ImportError fallback (`needs_review = None`) degrades VISIBLY.

        Locks the audited property: the fallback may not be a falsy stub that
        returns False and looks like a clean answer, and it may not drop the
        warning into the log while the card renders clean. The degraded strip
        is the user-facing carrier; one log line names both facts.
        """
        import ui.components as components

        result = self._NoReviewAttr((0.35, -1.48, -0.27, -0.62))
        with patch.object(components, "needs_review", None):
            with self.assertLogs(level="WARNING") as logs:
                strips = self._strips(self._render_blocks(result))
        self.assertEqual(len(strips), 1)
        self.assertIn("review tidak tersedia", strips[0])
        self._assert_wrap_contract(strips[0])
        joined = "\n".join(logs.output)
        self.assertIn("needs_review absent", joined)
        self.assertIn("derivation failed", joined)

    def test_review_strip_renders_at_most_once_on_every_source(self):
        """One invariant across the three sources: attr, derive, degraded."""
        import numpy as np

        attr_flagged = self._flagged()                     # attr source
        derived = self._NoReviewAttr((0.35, -1.48, -0.27, -0.62))   # derive source
        non_scalar = self._flagged()                       # degraded source
        non_scalar.needs_review = np.array([True, False])

        self.assertEqual(len(self._strips(self._render_blocks(attr_flagged))), 1)
        for label, result in (("derive", derived), ("degraded", non_scalar)):
            with self.subTest(source=label):
                with self.assertLogs(level="WARNING"):
                    strips = self._strips(self._render_blocks(result))
                self.assertEqual(len(strips), 1, f"{label}: expected exactly one strip")

    def test_non_scalar_needs_review_never_raises_and_never_looks_clean(self):
        """F4b: `np.array` raises on truth-test; the renderer must not leak it."""
        import numpy as np

        result = self._flagged()
        result.needs_review = np.array([True, False])
        with self.assertLogs(level="WARNING") as logs:
            strips = self._strips(self._render_blocks(result))
        self.assertEqual(len(strips), 1)
        self.assertIn("review tidak tersedia", strips[0])
        self.assertIn("not bool", "\n".join(logs.output))

    def test_import_fallback_keeps_rule_symbol_none(self):
        """Source tripwire: the ImportError fallback must stay `needs_review = None`.

        Nothing can reach that branch from a test run (core.schemas imports
        fine), so a runtime assert is impossible. The audited property is still
        checkable at the source: if the fallback ever becomes a falsy stub
        (`False`, `lambda ...: False`), the derive path stops announcing itself
        and a missing warning starts looking like a clean answer.
        """
        src = (pathlib.Path(__file__).resolve().parents[1] / "ui" / "components.py").read_text(
            encoding="utf-8"
        )
        block = src.split("except ImportError:")[1].split("# Class styling")[0]
        self.assertIn("needs_review = None", block)
        for stub in ("needs_review = False", "needs_review = lambda", "needs_review = (lambda"):
            self.assertEqual(block.count(stub), 0, stub)


class TestRenderCompactProbabilityRows(unittest.TestCase):
    """Unit tests for render_compact_probability_rows (ARCHITECTURE.md §13.6)."""

    def setUp(self):
        self.dummy_probs = [
            {"label": "defect", "display_name": "Defect", "score": 0.05},
            {"label": "longberry", "display_name": "Longberry", "score": 0.10},
            {"label": "peaberry", "display_name": "Peaberry", "score": 0.80},
            {"label": "premium", "display_name": "Premium", "score": 0.05},
        ]

    @patch("streamlit.markdown")
    def test_sort_descending(self, mock_markdown):
        """Rows sorted descending by score (Peaberry 80% first)."""
        render_compact_probability_rows(self.dummy_probs)
        rendered = mock_markdown.call_args[0][0]
        idx_pea = rendered.index("Peaberry")
        idx_long = rendered.index("Longberry")
        idx_def = rendered.index("Defect")
        self.assertLess(idx_pea, idx_long)
        self.assertLess(idx_long, idx_def)

    @patch("streamlit.markdown")
    def test_display_name_xss_escaped(self, mock_markdown):
        """HTML injection in display_name must be escaped (CWE-79)."""
        probs = [{"label": "defect", "display_name": "<script>alert(1)</script>", "score": 0.5}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertNotIn("<script>", rendered)
        self.assertIn("&lt;script&gt;", rendered)

    @patch("streamlit.markdown")
    def test_display_name_none_falls_back_to_label(self, mock_markdown):
        """display_name=None must not render 'None'; fall back to label."""
        probs = [{"label": "peaberry", "display_name": None, "score": 0.9}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertNotIn(">None<", rendered)
        self.assertIn("peaberry", rendered)

    @patch("streamlit.markdown")
    def test_unknown_class_uses_fallback_color(self, mock_markdown):
        """Unrecognised class label must fall back to the brand violet, not KeyError."""
        probs = [{"label": "exotic_new_class", "display_name": "Exotic", "score": 0.7}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertIn("#4E36E2", rendered)

    @patch("streamlit.markdown")
    def test_score_nan_renders_zero_width(self, mock_markdown):
        """NaN score must clamp to 0% bar width, not crash or inject 'nan%'."""
        import math
        probs = [{"label": "defect", "display_name": "Defect", "score": math.nan}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertIn("width:0.00%", rendered)
        self.assertNotIn("nan", rendered.lower())

    @patch("streamlit.markdown")
    def test_score_above_one_clamps_to_100_percent(self, mock_markdown):
        """score=1.5 must clamp to 100% bar width, not 150%."""
        probs = [{"label": "premium", "display_name": "Premium", "score": 1.5}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertIn("width:100.00%", rendered)
        self.assertNotIn("150", rendered)

    @patch("streamlit.markdown")
    def test_dict_payload_renders_nonzero_bars(self, mock_markdown):
        """services/predictor.py sends Dict[str,float]; every bar must be visible."""
        payload = {"defect": 0.05, "longberry": 0.10, "peaberry": 0.80, "premium": 0.05}
        render_compact_probability_rows(payload)
        rendered = mock_markdown.call_args[0][0]
        # Track div juga memakai background-color:#F1F5F9, jadi hitung lebar bar
        # (satu width per baris) alih-alih literal background-color.
        widths = [float(w) for w in re.findall(r"width:([0-9.]+)%", rendered)]
        self.assertEqual(len(widths), 4)
        self.assertTrue(all(w > 0.0 for w in widths), f"bar nol lebar: {widths}")
        for key in payload:
            self.assertIn(CLASS_MAP[key], rendered)
        self.assertNotIn("width:0.00%", rendered)

    @patch("streamlit.markdown")
    def test_dict_payload_widths_match_scores(self, mock_markdown):
        """Dict shape must reproduce score->width mapping and descending order."""
        payload = {"defect": 0.05, "longberry": 0.10, "peaberry": 0.80, "premium": 0.05}
        render_compact_probability_rows(payload)
        rendered = mock_markdown.call_args[0][0]
        self.assertLess(rendered.index("Peaberry"), rendered.index("Defect"))
        widths = [float(w) for w in re.findall(r"width:([0-9.]+)%", rendered)]
        self.assertEqual(len(widths), 4)
        self.assertAlmostEqual(sum(widths) / 100.0, sum(payload.values()), places=2)

    @patch("ui.components.logging.warning")
    @patch("streamlit.markdown")
    def test_dict_payload_unknown_key_warns_loudly(self, mock_markdown, mock_warning):
        """Unknown class key must log a warning, not degrade silently to 0%."""
        render_compact_probability_rows({"exotic": 1.0})
        self.assertTrue(mock_warning.called)
        rendered = mock_markdown.call_args[0][0]
        self.assertIn("#4E36E2", rendered)
        self.assertIn("exotic", rendered)

    @patch("ui.components.logging.warning")
    @patch("streamlit.markdown")
    def test_invalid_list_items_warn_once_and_fallback(self, mock_markdown, mock_warning):
        """List of raw floats/strings must warn ONCE with count and render fallback labels."""
        payload = [0.9, "defect"]
        render_compact_probability_rows(payload)

        # Satu call warning per batch render
        self.assertEqual(mock_warning.call_count, 1)
        args = mock_warning.call_args[0]
        warn_msg = (args[0] % tuple(args[1:])) if len(args) > 1 else args[0]
        self.assertIn("2 invalid item(s)", warn_msg)
        self.assertIn("float", warn_msg)
        self.assertIn("str", warn_msg)

        rendered = mock_markdown.call_args[0][0]
        # Label fallback Kelas 1 dan CLASS_MAP['defect'] -> Defect
        self.assertIn("Kelas 1", rendered)
        self.assertIn("Defect", rendered)
        # Bar float 0.9 harus rendered width 90.00%
        self.assertIn("width:90.00%", rendered)

    @patch("streamlit.markdown")
    def test_label_key_absent_from_markup(self, mock_markdown):
        """label_key (raw label string) must not appear as HTML attr or class."""
        probs = [{"label": "peaberry", "display_name": "Peaberry", "score": 0.9}]
        render_compact_probability_rows(probs)
        rendered = mock_markdown.call_args[0][0]
        self.assertNotIn('class="row-peaberry"', rendered)
        self.assertNotIn('data-key="peaberry"', rendered)


class TestClassChipContrast(unittest.TestCase):
    """Regresi kontras chip kelas (ARCHITECTURE.md §19.4, WCAG AA SC 1.4.3)."""

    def _ratio(self, fg: str, bg: str) -> float:
        def _lin(c):
            c = c / 255.0
            return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4

        def _rgb(h):
            h = h.lstrip("#")
            return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

        def _lum(h):
            r, g, b = _rgb(h)
            return 0.2126 * _lin(r) + 0.7152 * _lin(g) + 0.0722 * _lin(b)

        hi, lo = sorted((_lum(fg), _lum(bg)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    def test_all_class_chips_meet_wcag_aa(self):
        """Setiap pasangan CLASS_CHIP_COLORS vs CLASS_LIGHT_BG wajib >= 4.5:1."""
        for key, fg in CLASS_CHIP_COLORS.items():
            bg = CLASS_LIGHT_BG[key]
            with self.subTest(cls=key):
                self.assertGreaterEqual(
                    self._ratio(fg, bg), 4.5,
                    f"{key}: {fg} on {bg} gagal WCAG AA",
                )

    def test_class_chip_tokens_are_locked(self):
        """Token §19.4 dikunci: regresi ke hex kontras-rendah harus gagal."""
        self.assertEqual(CLASS_CHIP_COLORS["defect"], "#BE123C")
        self.assertEqual(CLASS_CHIP_COLORS["longberry"], "#B45309")
        self.assertEqual(CLASS_CHIP_COLORS["premium"], "#047857")
        self.assertEqual(CLASS_CHIP_COLORS["peaberry"], "#2563EB")
        # Hex lama yang gagal AA tidak boleh kembali sebagai warna teks chip.
        for stale in ("#E11D48", "#D97706", "#059669"):
            self.assertNotIn(stale, CLASS_CHIP_COLORS.values())

    def test_class_bar_fill_tokens_are_locked(self):
        """Bar fill dipisah dari chip: hue-600 cerah dikunci (permintaan user)."""
        self.assertEqual(CLASS_COLORS["defect"], "#DC2626")
        self.assertEqual(CLASS_COLORS["longberry"], "#D97706")
        self.assertEqual(CLASS_COLORS["premium"], "#059669")
        self.assertEqual(CLASS_COLORS["peaberry"], "#2563EB")
        # Token chip 700 tidak boleh merembes ke fill bar.
        for chip_only in ("#BE123C", "#B45309", "#047857"):
            self.assertNotIn(chip_only, CLASS_COLORS.values())



class TestNoStaleHexTextColor(unittest.TestCase):
    """Tripwire sumber: hex kontras-rendah tidak boleh dipakai sebagai `color:`
    (ARCHITECTURE.md 19.4 / 19.6, WCAG AA SC 1.4.3)."""

    SOURCE = pathlib.Path(__file__).resolve().parents[1] / "ui" / "components.py"

    # Hanya deklarasi `color:` atau `(webkit-)?text-fill-color:` yang diperiksa.
    # Deklarasi non-text (background-color, border-color, fill, stroke) dan literal
    # dict token dibuang sebelum assert.
    _TEXT_COLOR_DECL = re.compile(
        r"(?<![-\w])(?:color|(?:-[a-z]+-)?text-fill-color)\s*:\s*([^;\"']*)",
        re.IGNORECASE,
    )

    def _text_only(self, src: str) -> str:
        return " ".join(self._TEXT_COLOR_DECL.findall(src))

    def test_no_stale_hex_as_text_color(self):
        """Nol sisa #E11D48 / #059669 / #DC2626 / #D97706 sebagai `color:` teks."""
        text_only = self._text_only(self.SOURCE.read_text(encoding="utf-8"))
        for stale in ("#E11D48", "#059669", "#DC2626", "#D97706"):
            self.assertNotIn(stale, text_only, f"{stale} masih dipakai sebagai warna teks")

    def test_tripwire_has_teeth(self):
        """Injeksi palsu `color: #059669` wajib tertangkap; non-text wajib lolos."""
        poisoned = self._text_only('<div style="font-size:0.66rem;color: #059669;">x</div>')
        self.assertIn("#059669", poisoned)

        # Case-insensitivity & webkit text fill variants MUST be caught.
        upper_poisoned = self._text_only('<div style="font-size:0.66rem;COLOR: #059669;">x</div>')
        self.assertIn("#059669", upper_poisoned)

        webkit_poisoned = self._text_only('<div style="-webkit-text-fill-color: #059669;">x</div>')
        self.assertIn("#059669", webkit_poisoned)

        allowed = self._text_only('<div style="border-left: 4px solid #059669; background:#ECFDF5;"></div>')
        self.assertNotIn("#059669", allowed)

        # background-color / border-color / webkit-background-clip tidak boleh terbaca sebagai warna teks.
        bg_only = self._text_only('<div style="background-color:#059669;"></div>')
        self.assertNotIn("#059669", bg_only)

        clip_only = self._text_only('<div style="-webkit-background-clip:#059669;"></div>')
        self.assertNotIn("#059669", clip_only)


class TestSlate500OnSlate100Pill(unittest.TestCase):
    """Teks di atas `#F1F5F9` wajib `#475569` (ARCHITECTURE.md §19.8, §19.4).

    `#64748B` di atas `#F1F5F9` hanya 4.34:1 -> FAIL WCAG AA SC 1.4.3.
    Cakupan wajib tiga berkas: `ui/components.py`, `ui/layout.py`, `app.py`.
    Tripwire file-scoped = hijau palsu; dua situs nyata (tab bar + pill header)
    tinggal di berkas yang tidak pernah dibaca test lama.
    """

    ROOT = pathlib.Path(__file__).resolve().parents[1]
    SOURCES = ("ui/components.py", "ui/layout.py", "app.py")
    TAG = re.compile(r"<span[^>]*>")
    RULE = re.compile(r"([^{}]*)\{([^{}]*)\}")

    def _slate100_tags(self, src: str):
        """Tag `<span>` yang mengecat dirinya sendiri dengan `#F1F5F9`."""
        out = []
        for m in self.TAG.finditer(src):
            tag = m.group(0)
            if re.search(r"background\s*:\s*#F1F5F9", tag, re.IGNORECASE):
                out.append(tag)
        return out

    def test_no_slate500_on_slate100_pill(self):
        """Semua berkas: tag `#F1F5F9` tidak boleh ber-`color: #64748B`."""
        checked_by_file = {}
        for rel in self.SOURCES:
            src = (self.ROOT / rel).read_text(encoding="utf-8")
            hits = self._slate100_tags(src)
            checked_by_file[rel] = len(hits)
            for tag in hits:
                self.assertNotIn(
                    "#64748B", tag,
                    f"{rel}: teks di atas #F1F5F9 wajib #475569 (6.92:1), bukan #64748B (4.34:1)",
                )
        # Guard per berkas: markup berubah -> tripwire tidak boleh hijau diam-diam.
        self.assertGreaterEqual(checked_by_file["ui/components.py"], 2,
                                "tripwire kehilangan target pill di ui/components.py")
        self.assertGreaterEqual(checked_by_file["app.py"], 1,
                                "tripwire kehilangan target pill di app.py")

    def test_tabbar_slate100_uses_slate700(self):
        """Tab bar: tablist `#F1F5F9` -> tab tidak terpilih wajib `#475569`."""
        src = (self.ROOT / "ui" / "layout.py").read_text(encoding="utf-8")
        rules = [(sel, body) for sel, body in self.RULE.findall(src)]
        tablist = [(s, b) for s, b in rules if 'role="tablist"' in s]
        self.assertEqual(len(tablist), 1, "tripwire kehilangan target [role=tablist]")
        self.assertIn("#F1F5F9", tablist[0][1].upper(),
                      "tablist wajib tetap #F1F5F9 (background tidak dipatch)")
        tabs = [(s, b) for s, b in rules if 'data-testid="stTab"' in s]
        self.assertTrue(tabs, "tripwire kehilangan target [data-testid=stTab]")
        checked = 0
        for sel, body in tabs:
            m = re.search(r"color\s*:\s*(#[0-9A-Fa-f]{6})", body)
            if m:
                checked += 1
                self.assertNotEqual(
                    m.group(1).upper(), "#64748B",
                    "label tab di atas #F1F5F9 wajib #475569 (6.92:1), bukan #64748B (4.34:1)",
                )
        self.assertGreaterEqual(checked, 1, "tripwire kehilangan deklarasi color tab")

    def test_tripwire_has_teeth(self):
        """Tag pill palsu ber-`#64748B` wajib tertangkap oleh pola yang dipakai."""
        poisoned = '<span style="font-size:0.68rem;color:#64748B;background:#F1F5F9;">x</span>'
        tags = self._slate100_tags(poisoned)
        self.assertEqual(len(tags), 1)
        self.assertIn("#64748B", tags[0])


ESC = re.compile(r"\\([0-9a-fA-F]{1,6})\s?")


def _decode_escape(match: "re.Match") -> str:
    """Petakan escape heksadesimal CSS ke karakter (ARCHITECTURE.md 20.11.2).

    `pos\\69 tion:absolute` adalah deklarasi SAH di browser, jadi kanon wajib
    mendekode escape sebelum mencocokkan. Setiap pemetaan WAJIB punya cabang
    tolak eksplisit: `\\0`, codepoint di luar `U+10FFFF`, dan surrogate
    `U+D800..U+DFFF` dipetakan ke `U+FFFD` -- browser juga menolak escape itu,
    jadi tidak ada yang perlu ditangkap, dan `chr()` tidak boleh sampai raise
    (ValueError = test ERROR, bukan FAIL: tripwire mati total).
    """
    cp = int(match.group(1), 16)
    if cp == 0 or cp > 0x10FFFF or 0xD800 <= cp <= 0xDFFF:
        return "\ufffd"
    return chr(cp)


def _canon(css: str) -> str:
    """Kanonikalisasi CSS untuk tripwire (ARCHITECTURE.md 20.11.1 / 20.11.2 / 20.12.1).

    CSS tidak peduli huruf, whitespace, komentar, atau escape: `position/**/:/**/absolute`,
    `position : ABSOLUTE`, `pos\\69 tion:absolute`, dan `padding:14px ! important`
    semuanya deklarasi sah di browser. Tripwire yang mencocokkan bentuk penulisan
    akan hijau sementara cacatnya hidup -- kelas cacat yang sama dengan
    `"position:"` substring (20.11) dan `checked >= N` (19). Jadi buang komentar,
    dekode escape, rapatkan whitespace, lower-case, baru cocokkan. Satu kanon
    dipakai dua tripwire. Batas: normalisasi source-level perlu, tidak cukup;
    ARCHITECTURE.md 20.13 yang otoritatif.
    """
    stripped = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    decoded = ESC.sub(_decode_escape, stripped)
    return re.sub(r"\s+", " ", decoded).lower()


class TestUploaderHeaderNoChrome(unittest.TestCase):
    """Tripwire inline-style: `.upload-studio-header` dilarang punya chrome.

    ARCHITECTURE.md 20.11 (dikunci, bentuk final). Scope = atribut `style`
    milik `<div class="upload-studio-header">` di `app.py` saja.
    Bentuk region-slice gugur (3 FP di span badge), substring `"position:"`
    gugur (mem-ban `position: static` yang diwajibkan 20.9 poin 5).
    """

    ROOT = pathlib.Path(__file__).resolve().parents[1]
    BANNED = ("background", "border", "border-radius", "box-shadow")
    # 20.11.1: `position:absolute|fixed` tidak boleh dicocokkan sebagai substring.
    # CSS tidak peduli huruf, spasi, atau komentar -- `position/**/:/**/absolute`
    # dan `position : ABSOLUTE` sama-sama deklarasi sah di browser.
    POS_BANNED = re.compile(r"\bposition\s*:\s*(?:absolute|fixed)\b")
    # 20.11.4: jangkar tripwire = IDENTITAS elemen, bukan string kelas.
    # `class` bisa dipindah ke elemen lain dalam satu mutasi (class-swap); isi
    # kontrak 20.9 (judul) tidak bisa dipindah tanpa mengubah UI. Jadi elemen
    # berkelas wajib juga memuat judul, dan kelas wajib unik.
    CLS = 'class="upload-studio-header"'
    TITLE = "Studio Unggah"

    def _header_span(self, src: str) -> tuple:
        """Rentang `[start, end)` elemen pembawa `class="upload-studio-header"`.

        Ditelusuri lewat kedalaman `<div>`/`</div>`, bukan `index('">')`: satu
        `</div>` anak (ikon) muncul sebelum judul, jadi pencarian teks murni
        salah menetapkan batas elemen.
        """
        anchor = src.index(self.CLS)
        start = src.rindex("<div", 0, anchor)
        depth, i = 0, start
        while i < len(src):
            if src.startswith("<div", i):
                depth += 1
                i += 4
            elif src.startswith("</div>", i):
                depth -= 1
                i += 6
                if depth == 0:
                    return start, i
            else:
                i += 1
        raise AssertionError("elemen header tidak tertutup")

    def _audit_header(self, src: str) -> list:
        """Kembalikan daftar pelanggaran 20.9/20.11 untuk satu source `app.py`."""
        fails = []
        if src.count(self.CLS) != 1:
            fails.append(f"anchor ganda/hilang: {src.count(self.CLS)} kemunculan kelas")
        if src.count(self.TITLE) != 1:
            fails.append(f"judul {self.TITLE!r}: {src.count(self.TITLE)} kemunculan")
        if fails:
            return fails
        start, end = self._header_span(src)
        if not (start <= src.index(self.TITLE) < end):
            return ["judul di luar elemen berkelas: kelas dipindah (class-swap)"]
        block = self._style_block(src)
        fails.extend(self._chrome_fails(block))
        return fails

    def _chrome_fails(self, block: str) -> list:
        fails = []
        if len(block) >= 400:
            fails.append("slice style header terpotong")
        canon = _canon(block)
        if "<div" in block.lower():
            fails.append("slice menelan markup anak")
        if "display: flex" not in canon:
            fails.append("blok style header tidak terambil")
        for prop in self.BANNED:
            if prop in canon:
                fails.append(f".upload-studio-header dilarang {prop} (20.9 poin 2)")
        if self.POS_BANNED.search(canon):
            fails.append(".upload-studio-header dilarang position:absolute|fixed (20.9 poin 5)")
        return fails

    def _style_block(self, src: str) -> str:
        """Ambil atribut `style` header, didekode entity HTML lebih dulu.

        20.11.3: atribut `style` diparse HTML parser SEBELUM CSS parser, jadi
        `&#58;` = `:` dan `position&#58;absolute` tetap mengikat di browser.
        `html.unescape` WAJIB di sini, bukan di `_canon`: blok `<style>` adalah
        raw-text element, entity mati di sana -- unescape bersama hanya menambah
        permukaan false positive tanpa menutup apa pun. Urutan mengikat:
        unescape -> kanon (komentar -> escape CSS -> whitespace -> lower), karena
        `&#92;3a` baru menjadi `\3a` setelah unescape.
        """
        anchor = src.index('class="upload-studio-header"')
        start = src.index('style="', anchor)
        raw = src[start:src.index('">', start)]
        return html.unescape(raw)

    def test_uploader_header_has_no_chrome(self):
        src = (self.ROOT / "app.py").read_text(encoding="utf-8")
        fails = self._audit_header(src)
        self.assertEqual(fails, [], "; ".join(fails))

    def test_anchor_identity_has_teeth(self):
        """20.11.4: jangkar = identitas elemen (kelas + judul di rantai sama).

        Dua mutasi nyata yang membuat tripwire lama buta, dan browser tetap
        menerapkan chrome-nya:

        1. decoy-first -- header palsu berkelas sama ditaruh SEBELUM header asli.
           `src.index(CLS)` mengambil kemunculan pertama -> yang diperiksa decoy.
        2. class-swap -- kelas dipindah ke elemen lain, header asli ganti kelas.
           Hitungan kelas tetap 1, jadi guard jumlah saja tidak menolong.

        `class` adalah string yang bisa dipindah; judul adalah isi kontrak 20.9
        yang tidak bisa dipindah tanpa mengubah UI.
        """
        src = (self.ROOT / "app.py").read_text(encoding="utf-8")
        self.assertEqual(self._audit_header(src), [], "baseline app.py sudah melanggar")

        decoy = ('<div class="upload-studio-header" style="display: flex; gap: 4px;'
                 ' margin: 0 0 8px 0; height: 20px;"><span>x</span></div>\n    ')
        real = '<div class="upload-studio-header"'
        self.assertIn(real, src)
        decoy_first = src.replace(real, decoy + real, 1)
        self.assertEqual(decoy_first.count(self.CLS), 2)
        fails = self._audit_header(decoy_first)
        self.assertTrue(any("anchor ganda" in f for f in fails),
                        f"decoy-first tidak tertangkap: {fails}")

        # Mutasi harus mengenai header ASLI, bukan decoy: `replace(..., 1)` akan
        # menampar kemunculan pertama (decoy) dan justru membalik serangannya.
        last = decoy_first.rindex(real)
        class_swap = (decoy_first[:last] + '<div class="uploader-title-row"'
                      + decoy_first[last + len(real):])
        self.assertEqual(class_swap.count(self.CLS), 1, "class-swap: hitungan tetap 1")
        self.assertEqual(class_swap.count(self.TITLE), 1, "judul tetap satu")
        fails = self._audit_header(class_swap)
        self.assertTrue(any("class-swap" in f for f in fails),
                        f"class-swap tidak tertangkap: {fails}")

    def test_tripwire_has_teeth(self):
        """Varian huruf, spasi, dan komentar wajib tertangkap; `static` lolos."""
        src = (self.ROOT / "app.py").read_text(encoding="utf-8")
        good = self._style_block(src)
        base_canon = _canon(good)
        self.assertEqual([p for p in self.BANNED if p in base_canon], [])
        self.assertIsNone(self.POS_BANNED.search(base_canon))
        injections = (
            # huruf kecil
            "background: #FFFFFF;", "border: 1px solid #E2E8F0;",
            "border-radius: 12px;", "box-shadow: 0 1px 3px rgba(0,0,0,.1);",
            "position: absolute;", "position: fixed;",
            # varian kapital (20.11.1)
            "BACKGROUND: #FFFFFF;", "Border: 1px solid #E2E8F0;",
            "BORDER-RADIUS: 12px;", "BOX-SHADOW: 0 1px 3px rgba(0,0,0,.1);",
            "POSITION: ABSOLUTE;", "Position: Fixed;",
            # varian whitespace (20.11.1)
            "position:absolute;", "position : absolute;", "position:  fixed;",
            "POSITION:ABSOLUTE;",
            # varian komentar (20.11.1)
            "position/**/:absolute;", "position:/**/absolute;",
            "position /* x */ : absolute;", "position:/*x*/absolute;",
            "position/**/:/**/absolute;", "position: /*x*/ fixed;",
            "background/**/:#FFF;",
            # varian escape heksadesimal (20.11.2)
            r"pos\69 tion:absolute;", r"POS\69 TION:ABSOLUTE;",
            r"position:absol\75 te;", r"position\3a absolute;",
            r"background\2d color:#FFF;", r"box\2d shadow:0 0 1px #000;",
            # varian HTML character reference (20.11.3). Atribut `style` diparse
            # HTML parser lebih dulu, jadi `&#58;` = `:` dan tetap mengikat.
            "position&#58;absolute;", "position&#x3a;absolute;",
            "pos&#105;tion&#58;absolute;", "position&colon;absolute;",
            "POSITION&#58;ABSOLUTE;", "pos&#105;tion&#58;fixed;",
            "border&#45;radius&#58;12px;", "background&#45;color&#58;#FFF;",
            "box&#45;shadow&#58;0 0 1px #000;",
            # entity yang menghasilkan backslash: unescape dulu, baru escape CSS
            r"position&#92;3a absolute;",
        )
        for inject in injections:
            poisoned = good.replace("display: flex;", "display: flex;" + inject)
            self.assertNotEqual(poisoned, good)
            # 20.11.3: model persis pipeline browser -- HTML parser dulu (entity),
            # baru CSS parser. Tanpa unescape di sini, entity terlihat "tidak
            # tertangkap" padahal jalur shipped sudah mendekodenya di _style_block.
            canon = _canon(html.unescape(poisoned))
            hits = [p for p in self.BANNED if p in canon]
            self.assertTrue(hits or self.POS_BANNED.search(canon),
                            f"injeksi {inject!r} tidak tertangkap")
        for safe in ("position: static;", "POSITION: STATIC;",
                     "position:relative;", "position: sticky;"):
            static_ok = good.replace("display: flex;", "display: flex; " + safe)
            self.assertNotEqual(static_ok, good)
            canon = _canon(static_ok)
            self.assertEqual([p for p in self.BANNED if p in canon], [],
                             f"{safe} sah (20.9 poin 5)")
            self.assertIsNone(self.POS_BANNED.search(canon), f"{safe} sah")
        # 20.11.2: decoder wajib punya cabang tolak. Escape yang ditolak browser
        # (`\\0`, > U+10FFFF, surrogate) dipetakan ke U+FFFD -- kanon tidak boleh
        # raise (ValueError = test ERROR, bukan FAIL) dan tidak boleh tertangkap.
        for dead in (r"position\ffffff:absolute;", r"position\110000:absolute;",
                     r"position\d800:absolute;", r"position\0:absolute;",
                     r"position\:absolute;"):
            poisoned = good.replace("display: flex;", "display: flex;" + dead)
            canon = _canon(poisoned)
            self.assertIsInstance(canon, str, f"{dead} meledak di kanon")
            self.assertEqual([p for p in self.BANNED if p in canon], [],
                             f"{dead} ditolak browser, bukan chrome")
            self.assertIsNone(self.POS_BANNED.search(canon), f"{dead} ditolak browser")


class TestNoImportantChromeOverride(unittest.TestCase):
    """Tripwire stylesheet: rule yang menyebut `.upload-studio-header` di blok
    `<style>` dilarang me-force properti geometri/chrome dengan `!important`.

    ARCHITECTURE.md 20.12. Cakupan tiga berkas (`app.py`, `ui/layout.py`,
    `ui/components.py`) karena ketiganya memasang `unsafe_allow_html=True`.
    Ekstraksi `<style>` wajib lebih dulu: regex rule atas source Python mentah
    mencocokkan brace docstring/dict (`SEL: ...`, `BODY: selected_split`).
    Batas: perlu, tidak cukup (lihat 20.13 pintu keempat).
    """

    ROOT = pathlib.Path(__file__).resolve().parents[1]
    SOURCES = ("app.py", "ui/layout.py", "ui/components.py")
    STYLE_BLOCK = re.compile(r"<style[^>]*>(.*?)</style>", re.S)
    RULE = re.compile(r"([^{}]*upload-studio-header[^{}]*)\{([^{}]*)\}", re.S)
    GEOM_PROPS = ("padding", "margin", "background", "border", "border-radius",
                  "box-shadow")
    # 20.12.1: `!important`, nama properti, dan nilai `position` case-insensitive
    # per spec CSS. Tanpa re.I, `PADDING: 14px !IMPORTANT` lolos utuh.
    # 20.12.1: `! important` (spasi/komentar antara `!` dan `important`) sah di
    # browser, jadi pola `!important` literal hijau sementara geometri jebol.
    IMP = r"!\s*important"
    POS = re.compile(rf"\bposition\s*:\s*(?:absolute|fixed)\b[^;]*{IMP}", re.I)

    def _scan(self, src: str):
        """Kembalikan (n_blocks, n_rules, hits) untuk satu berkas."""
        hits, rules = [], 0
        blocks = self.STYLE_BLOCK.findall(src)
        for block in blocks:
            for m in self.RULE.finditer(block):
                rules += 1
                selector, body = m.group(1).strip(), m.group(2)
                # Kanon dulu: komentar + whitespace + huruf dinormalkan sebelum
                # dicocokkan, supaya `padding/**/:14px ! important` ikut terbaca.
                canon = _canon(body)
                for prop in self.GEOM_PROPS:
                    if re.search(rf"\b{prop}[^;]*{self.IMP}", canon):
                        hits.append((selector, prop))
                        break
                if self.POS.search(canon):
                    hits.append((selector, "position:absolute|fixed"))
        return len(blocks), rules, hits

    # Guard per-berkas (20.12.1): agregat `>= 1` menyembunyikan kerusakan, karena
    # `ui/layout.py` sendirian sudah memenuhi ambang saat berkas lain nol blok.
    EXPECTED_BLOCKS = {"app.py": 0, "ui/layout.py": 1, "ui/components.py": 0}

    def test_no_important_chrome_override_for_uploader_header(self):
        seen = {}
        report = []
        for path in self.SOURCES:
            src = (self.ROOT / path).read_text(encoding="utf-8")
            blocks, rules, hits = self._scan(src)
            seen[path] = blocks
            report.append(f"{path}: blocks={blocks} rules={rules} hits={len(hits)}")
            for selector, prop in hits:
                self.fail(f"{path}: {selector} dilarang me-force {prop} !important "
                          f"(20.9 poin 2/5)")
        for path, expected in self.EXPECTED_BLOCKS.items():
            self.assertEqual(
                seen[path], expected,
                f"{path}: blok <style> terbaca {seen[path]}, harusnya {expected} - "
                f"ekstraksi rusak, semua pemeriksaan berkas ini lolos buta")
        print("[20.12] " + " | ".join(report))

    def test_tripwire_has_teeth(self):
        """Injeksi rule ke blok `<style>` nyata wajib tertangkap; versi
        tanpa `!important` wajib lolos (kosmetik, nol efek geometri)."""
        src = (self.ROOT / "ui/layout.py").read_text(encoding="utf-8")
        blocks, rules, hits = self._scan(src)
        self.assertGreaterEqual(blocks, 1)
        self.assertEqual(hits, [], "baseline ui/layout.py sudah memuat chrome !important")
        inject = (".upload-studio-header { padding: 14px 18px !important; "
                  "margin-bottom: 14px !important; }")
        poisoned = src.replace("</style>", inject + "</style>", 1)
        self.assertNotEqual(poisoned, src)
        blocks2, rules2, hits2 = self._scan(poisoned)
        self.assertEqual(blocks2, blocks)
        self.assertEqual(rules2, rules + 1, "rule injeksi tidak terbaca")
        self.assertTrue(hits2, "injeksi !important tidak tertangkap")
        for upper in (".upload-studio-header { PADDING: 14px !IMPORTANT; }",
                      ".upload-studio-header { Padding: 14px !Important; }",
                      ".upload-studio-header { MARGIN-BOTTOM: 14px !IMPORTANT; }",
                      ".upload-studio-header { POSITION: FIXED !IMPORTANT; }"):
            poisoned_upper = src.replace("</style>", upper + "</style>", 1)
            self.assertNotEqual(poisoned_upper, src)
            hits_upper = self._scan(poisoned_upper)[2]
            self.assertTrue(hits_upper, f"injeksi kapital {upper!r} tidak tertangkap")
        for fmtd in (
            ".upload-studio-header { padding: 14px 18px ! important; }",
            ".upload-studio-header { padding: 14px !  IMPORTANT; }",
            ".upload-studio-header { padding: 14px !\timportant; }",
            ".upload-studio-header { padding: 14px !/**/important; }",
            ".upload-studio-header { padding/**/: 14px ! important; }",
            ".upload-studio-header { POSITION: FIXED ! IMPORTANT; }",
        ):
            poisoned_fmt = src.replace("</style>", fmtd + "</style>", 1)
            self.assertNotEqual(poisoned_fmt, src)
            self.assertTrue(self._scan(poisoned_fmt)[2],
                            f"injeksi {fmtd!r} tidak tertangkap")
        # 20.11.2: escape heksadesimal sah di browser (`padd\\69 ng` = `padding`).
        for esc in (
            ".upload-studio-header { padd\\69 ng: 14px 18px !important; }",
            ".upload-studio-header { padding: 14px !impor\\74 ant; }",
            ".upload-studio-header { margin-botto\\6d : 14px !IMPORTANT; }",
            ".upload-studio-header { pos\\69 tion: fixed !\\69 mportant; }",
        ):
            poisoned_esc = src.replace("</style>", esc + "</style>", 1)
            self.assertNotEqual(poisoned_esc, src)
            self.assertTrue(self._scan(poisoned_esc)[2],
                            f"injeksi escape {esc!r} tidak tertangkap")
        # Decoder tanpa cabang tolak melempar ValueError -> test ERROR, bukan FAIL.
        # Escape di luar rentang / surrogate ditolak browser, jadi tidak ditangkap
        # TAPI suite wajib tetap berjalan (bukan crash) walau satu deklarasi lain
        # di blok yang sama memuat `!important` yang efektif.
        for crashy in (
            '.upload-studio-header { content: "\\ffffff"; '
            "padding: 14px 18px !important; }",
            ".upload-studio-header { position\\110000: absolute; }",
            ".upload-studio-header { position\\d800: absolute; }",
        ):
            poisoned_crash = src.replace("</style>", crashy + "</style>", 1)
            self.assertNotEqual(poisoned_crash, src)
            hits_crash = self._scan(poisoned_crash)[2]   # wajib tidak raise
            if "padding" in crashy:
                self.assertTrue(hits_crash,
                                "escape out-of-range membatalkan deklarasi lain")
            else:
                self.assertEqual(hits_crash, [],
                                 "escape tak terpakai browser tidak boleh ditangkap")
        cos = src.replace("</style>", ".upload-studio-header { background: #FFF; }</style>", 1)
        self.assertEqual(self._scan(cos)[2], [], "background tanpa !important harus lolos")
        # 20.11.3 bukti negatif: `<style>` adalah raw-text element, entity HTML mati
        # di sana. Rule berentity TIDAK boleh tertangkap -- kalau tertangkap, kita
        # menukar lubang dengan false positive, dan FP mematikan tripwire untuk
        # perubahan sah. Unescape hanya sah di jalur atribut `style` (20.11).
        for inert in (
            ".upload-studio-header { padding&#58;14px 18px !important; }",
            ".upload-studio-header { position&#58;absolute !important; }",
            ".upload-studio-header { border&#45;radius&#58;12px !important; }",
            ".upload-studio-header { POSITION&#58;FIXED !IMPORTANT; }",
        ):
            inert_src = src.replace("</style>", inert + "</style>", 1)
            self.assertNotEqual(inert_src, src)
            self.assertEqual(
                self._scan(inert_src)[2], [],
                f"{inert!r}: entity mati di <style> (raw-text), unescape dilarang di 20.12")
        for safe_pos in ("position: static !important;", "POSITION: STATIC !IMPORTANT;"):
            static_important = src.replace(
                "</style>",
                f".upload-studio-header {{ {safe_pos} }}</style>", 1)
            self.assertEqual(self._scan(static_important)[2], [],
                             f"{safe_pos} sah (20.9 poin 5)")


class TestRelativeScoreNoteWiring(unittest.TestCase):
    """Siklus A: the honest-wording note is one constant used by every surface.

    Without these guards, deleting `st.caption(RELATIVE_SCORE_NOTE)` from either
    chart path leaves the suite green while one of the two render paths silently
    loses its explanation.
    """

    def setUp(self):
        self.probs = [
            {"label": "defect", "display_name": "Defect", "score": 0.05},
            {"label": "longberry", "display_name": "Longberry", "score": 0.10},
            {"label": "peaberry", "display_name": "Peaberry", "score": 0.80},
            {"label": "premium", "display_name": "Premium", "score": 0.05},
        ]

    def test_note_free_of_banned_words(self):
        """Both note constants must not reintroduce the words the gate bans.

        Two constants means two carries. Guarding only RELATIVE_SCORE_NOTE would
        leave the short caption as an open door for `probabilitas`/`confidence`/
        `keyakinan`/`peluang` to come back on the surface users actually read.
        """
        for name, note in (
            ("RELATIVE_SCORE_NOTE", RELATIVE_SCORE_NOTE),
            ("RELATIVE_SCORE_NOTE_SHORT", RELATIVE_SCORE_NOTE_SHORT),
        ):
            lowered = note.lower()
            with self.subTest(constant=name):
                for banned in ("probabilitas", "confidence", "keyakinan", "peluang"):
                    self.assertNotIn(banned, lowered)

    def test_short_note_keeps_the_calibration_clause(self):
        """The short form must still deny calibration -- that clause is the point.

        A shortened caption that drops "bukan skor terkalibrasi" is worse than no
        caption: the decimal keeps its authority and the disclaimer is gone.
        """
        self.assertIn("terkalibrasi", RELATIVE_SCORE_NOTE_SHORT.lower())

    @patch("streamlit.caption")
    @patch("streamlit.altair_chart")
    def test_probability_chart_captions_note(self, mock_chart, mock_caption):
        """render_probability_chart must caption RELATIVE_SCORE_NOTE_SHORT."""
        render_probability_chart(self.probs)
        captions = [c.args[0] for c in mock_caption.call_args_list if c.args]
        self.assertIn(RELATIVE_SCORE_NOTE_SHORT, captions)

    @patch("streamlit.caption")
    @patch("streamlit.markdown")
    def test_compact_rows_captions_note_on_nonempty(self, mock_markdown, mock_caption):
        """Non-empty compact rows must caption RELATIVE_SCORE_NOTE_SHORT."""
        render_compact_probability_rows(self.probs)
        captions = [c.args[0] for c in mock_caption.call_args_list if c.args]
        self.assertIn(RELATIVE_SCORE_NOTE_SHORT, captions)

    @patch("streamlit.caption")
    @patch("streamlit.markdown")
    def test_compact_rows_empty_uses_empty_state_caption(self, mock_markdown, mock_caption):
        """Empty payload early-returns with its own caption, NOT the note."""
        render_compact_probability_rows([])
        captions = [c.args[0] for c in mock_caption.call_args_list if c.args]
        self.assertNotIn(RELATIVE_SCORE_NOTE_SHORT, captions)
        self.assertIn("Skor relatif belum tersedia.", captions)

    def test_note_constants_not_inlined_as_literals(self):
        """One source per note: identifier counts, not literal counts.

        Guards the copy path itself, not just the wiring. Without this, either
        caption can be rewritten as a literal string (or the same caption emitted
        twice) and every render-based wiring test above stays green -- the mock
        only sees the argument of the call that happened to run.

        Identifier counts, never `count(literal_text)`: splitting the string into
        two adjacent literals is a legitimate reformat that changes no behaviour,
        so a literal count would fail on correct code (same false-fail class we
        dropped in Siklus A). `\b` boundaries matter too -- `_` is a word char, so
        a bare `count("RELATIVE_SCORE_NOTE")` returns 5 by swallowing `_SHORT`.

        Measured at 3146db5: SHORT 3 (def :78 + caption :520 + caption :617),
        caption calls 2, FULL 2 (def :69 + bullet :1065).
        """
        import ui.components as components
        source = pathlib.Path(components.__file__).read_text(encoding="utf-8")

        short_words = re.findall(r"\bRELATIVE_SCORE_NOTE_SHORT\b", source)
        self.assertEqual(len(short_words), 3,
                         f"RELATIVE_SCORE_NOTE_SHORT muncul {len(short_words)}x, harus 3 (def + 2 caption)")
        caption_calls = source.count("st.caption(RELATIVE_SCORE_NOTE_SHORT)")
        self.assertEqual(caption_calls, 2,
                         f"caption _SHORT {caption_calls}x, harus 2")
        full_words = re.findall(r"\bRELATIVE_SCORE_NOTE\b", source)
        self.assertEqual(len(full_words), 2,
                         f"RELATIVE_SCORE_NOTE muncul {len(full_words)}x, harus 2 (def + bullet)")

    def test_methodology_bullet_has_no_hardcoded_copy(self):
        """Source-level guards: the bullet must not carry its own copy of the note.

        Two asserts, deliberately separate from the render guard below:
          - stripped literal note absent -> no second hardcoded copy of the text
          - legacy marker absent         -> old guard kept; removing it needs the
                                            written reason "zero hits in ui/"

        Presence and the trailing colon are NOT asserted here. The source holds an
        f-string placeholder, so asserting the literal text in source fails on
        correct code, and asserting the placeholder spelling pins quote style
        instead of behaviour. Both are covered by the render guard.
        """
        import inspect
        import ui.components as components
        source = inspect.getsource(components.render_architecture_specs_tab)
        self.assertNotIn(components.RELATIVE_SCORE_NOTE.rstrip("."), source)
        self.assertNotIn("Normalisasi eksponensial stabil", source)

    def test_methodology_bullet_renders_note_once(self):
        """Rendered markup must carry the note exactly once, labelled, with colon.

        Assertions target what the tab actually renders, so they are independent of
        how the placeholder is spelled and blind to aliasing through helper vars:
          - len(hits) == 1        -> no duplicated bullet block (P1/P2, alias)
          - "Dasar Penilaian"     -> label did not drift off the bullet (P3)
          - hits[0].count == 1    -> no duplicate inside the same block
          - note + ":"            -> sentence still introduces the sigma(z) formula

        st.columns(2) takes an int, so the mock must be int-aware (same pattern as
        the helpers above); calling the builtin on a bare int raises TypeError and
        proves nothing.
        """
        import ui.components as components
        note = components.RELATIVE_SCORE_NOTE.rstrip(".")
        cols = lambda spec=1, **kwargs: [
            MagicMock() for _ in range(len(spec) if isinstance(spec, (list, tuple)) else spec)
        ]
        with patch("streamlit.columns", side_effect=cols), patch(
            "streamlit.markdown"
        ) as mock_md, patch("streamlit.latex"):
            components.render_architecture_specs_tab()
        blocks = [c.args[0] for c in mock_md.call_args_list if c.args]
        hits = [b for b in blocks if note in b]
        self.assertEqual(len(hits), 1, f"note rendered in {len(hits)} blocks, expected 1")
        self.assertIn("Dasar Penilaian", hits[0])
        self.assertEqual(hits[0].count(note), 1)
        self.assertIn(note + ":", hits[0])

if __name__ == "__main__":
    unittest.main()
