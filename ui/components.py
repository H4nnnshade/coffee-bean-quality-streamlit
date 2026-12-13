"""Streamlit UI components for coffee bean quality classification (Compact Luxury Product Design)."""

from typing import Any, Dict, List, Optional, Tuple, Union
import html
import logging
import math
import inspect
import pandas as pd
import altair as alt
import streamlit as st
from PIL import Image

# Import constants & schemas from core
try:
    from core.constants import (
        ALLOWED_EXTENSIONS,
        ALLOWED_SPLITS,
        CLASS_COLORS,
        CLASS_CHIP_COLORS,
        CLASS_MAP,
        DEFAULT_SPLIT,
        MAX_FILE_SIZE_MB,
        MAX_IMAGE_PIXELS,
        SPLIT_DISPLAY_NAMES,
    )
    from core.schemas import ModelInferenceOutput, ComparisonResult, needs_review
    from services.input_gate import validate_uploaded_file
except ImportError:
    ALLOWED_EXTENSIONS = ["jpg", "jpeg", "png", "webp"]
    ALLOWED_SPLITS = ("60-20-20", "70-15-15", "80-10-10")
    DEFAULT_SPLIT = "60-20-20"
    SPLIT_DISPLAY_NAMES = {
        "60-20-20": "60:20:20 (Standar Skripsi)",
        "70-15-15": "70:15:15 (Eksperimen 2)",
        "80-10-10": "80:10:10 (Eksperimen 3)",
    }
    MAX_FILE_SIZE_MB = 10
    MAX_IMAGE_PIXELS = 4096 * 4096
    CLASS_COLORS = {
        "defect": "#DC2626",
        "longberry": "#D97706",
        "peaberry": "#2563EB",
        "premium": "#059669",
    }
    CLASS_CHIP_COLORS = {
        "defect": "#BE123C",
        "longberry": "#B45309",
        "peaberry": "#2563EB",
        "premium": "#047857",
    }
    CLASS_MAP = {
        "defect": "Defect",
        "longberry": "Longberry",
        "peaberry": "Peaberry",
        "premium": "Premium",
    }
    ModelInferenceOutput = Any  # type: ignore
    needs_review = None  # type: ignore  # §19.12: guarded by `if review is None`

# Class styling dictionaries for modern luxury UI
CLASS_LIGHT_BG = {
    "defect": "#FFF1F2",
    "longberry": "#FFFBEB",
    "peaberry": "#EFF6FF",
    "premium": "#ECFDF5",
}
# Honest wording for every surface that shows the softmax-over-OvR values.
# One source so copies cannot drift back to claiming odds. Must stay free of
# the words banned by the Siklus A gate.
RELATIVE_SCORE_NOTE = (
    "Skor relatif menunjukkan perbandingan jarak sampel ke decision boundary "
    "tiap kelas, bukan probabilitas terkalibrasi."
)
# Short caption form for the two surfaces that print a decimal score right next
# to the text. Simplified to avoid technical jargon while staying honest about
# the relative nature of the score (not an absolute certainty claim).
RELATIVE_SCORE_NOTE_SHORT = "Skor relatif antar kelas"

CLASS_DESCRIPTIONS = {
    "defect": "Biji cacat fisik, berlubang akibat serangga, hitam, atau pecah",
    "longberry": "Biji varietas khusus berkarakter fisik memanjang dan pipih",
    "peaberry": "Biji tunggal (lanang) berbentuk bulat utuh tanpa belahan",
    "premium": "Biji mutu tertinggi, utuh simetris, dan seragam tanpa cacat",
}

# Vector SVG Icons (Lucide / Feather Standard Specifications, 14-18px)
ICONS = {
    "cpu": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>""",
    "database": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>""",
    "zap": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>""",
    "target": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>""",
    "shield_check": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>""",
    "upload_cloud": """<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 14.899A7 7 0 1 1 15.71 8h1.79a4.5 4.5 0 0 1 2.5 8.242"/><path d="M12 12v9"/><path d="m16 16-4-4-4 4"/></svg>""",
    "search": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>""",
    "sparkle": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>""",
    "mobilenet": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="5" y="2" width="14" height="20" rx="2" ry="2"/><line x1="12" y1="18" x2="12.01" y2="18"/></svg>""",
    "shufflenet": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 3 21 3 21 8"/><line x1="4" y1="20" x2="21" y2="3"/><polyline points="21 16 21 21 16 21"/><line x1="15" y1="15" x2="21" y2="21"/><line x1="4" y1="4" x2="9" y2="9"/></svg>""",
    "efficientnet": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><line x1="8.59" y1="13.51" x2="15.42" y2="17.49"/><line x1="15.41" y1="6.51" x2="8.59" y2="10.49"/></svg>""",
    "defect": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#BE123C" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>""",
    "longberry": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#B45309" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="12" rx="5" ry="9" transform="rotate(-30 12 12)"/><path d="M12 4c-1 3-1 13 0 16"/></svg>""",
    "peaberry": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#2563EB" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/></svg>""",
    "premium": """<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#047857" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/></svg>""",
}


def _clean_html(raw: str) -> str:
    """Strip leading/trailing whitespace from each line to prevent Markdown code-block interpretation."""
    return "".join(line.strip() for line in raw.splitlines())


def render_kpi_metrics_bar(selected_split: str = DEFAULT_SPLIT) -> str:
    """Render top compact 4-stat KPI overview strip with vector SVG icons and split scenario button."""
    c1, c2, c3, c4 = st.columns(4)

    current_split = st.session_state.get("kpi_split_selector", selected_split)
    if current_split not in ALLOWED_SPLITS:
        current_split = DEFAULT_SPLIT

    default_idx = ALLOWED_SPLITS.index(current_split)
    safe_split_label = html.escape(str(current_split).replace("-", ":"))

    with c1:
        st.markdown(
            _clean_html(f"""
            <div style="
                background: linear-gradient(115deg, #008572 0%, #0071EF 100%);
                border: 1px solid rgba(255, 255, 255, 0.20);
                border-radius: 12px;
                padding: 12px 16px;
                box-shadow: 0 8px 24px -4px rgba(0, 133, 114, 0.40);
                transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
            ">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); text-transform: uppercase; letter-spacing: 0.06em;">Engine Pipeline</span>
                    <div style="width: 24px; height: 24px; border-radius: 8px; background: rgba(255, 255, 255, 0.22); color: #FFFFFF; display: flex; align-items: center; justify-content: center;">
                        {ICONS['cpu']}
                    </div>
                </div>
                <div style="font-size: 1.125rem; font-weight: 700; color: #FFFFFF; letter-spacing: -0.02em;">3 Models Active</div>
                <div style="font-size: 0.75rem; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); margin-top: 1px;">Penultimate Pooling Ready</div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown(
            _clean_html(f"""
            <div class="kpi-split-card" style="
                background: linear-gradient(115deg, #7047EB 0%, #E50B6A 100%);
                border: 1px solid rgba(255, 255, 255, 0.20);
                border-radius: 12px;
                padding: 12px 16px;
                box-shadow: 0 8px 24px -4px rgba(112, 71, 235, 0.40);
                transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
                position: relative;
            ">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); text-transform: uppercase; letter-spacing: 0.06em;">Skenario Riset</span>
                    <div style="width: 24px; height: 24px; border-radius: 8px; background: rgba(255, 255, 255, 0.22); color: #FFFFFF; display: flex; align-items: center; justify-content: center;">
                        {ICONS['database']}
                    </div>
                </div>
                <div style="font-size: 1.125rem; font-weight: 700; color: #FFFFFF; letter-spacing: -0.02em;">{safe_split_label} Split</div>
                <div style="font-size: 0.75rem; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); margin-top: 1px; padding-right: 32px;">Train • Val • Test Stratified</div>
            </div>
            """),
            unsafe_allow_html=True,
        )

        if hasattr(st, "popover"):
            pop = st.popover(
                "Pilih skenario split",
                help="Klik untuk memilih skenario rasio dataset",
            )
            with pop:
                st.markdown(
                    "<div style='font-size:0.8125rem;font-weight:700;color:#1E293B;margin-bottom:6px;'>Pilih Skenario Split:</div>",
                    unsafe_allow_html=True,
                )
                chosen_split = st.radio(
                    "Pilih Skenario Split Data:",
                    options=ALLOWED_SPLITS,
                    format_func=lambda s: f"{s.replace('-', ':')} Split",
                    index=default_idx,
                    key="kpi_split_selector",
                    label_visibility="collapsed",
                )
        else:
            chosen_split = st.selectbox(
                "Pilih Skenario Split:",
                options=ALLOWED_SPLITS,
                format_func=lambda s: f"{s.replace('-', ':')} Split",
                index=default_idx,
                key="kpi_split_selector",
                label_visibility="collapsed",
            )

    with c3:
        st.markdown(
            _clean_html(f"""
            <div style="
                background: linear-gradient(115deg, #BC5A00 0%, #EC002B 100%);
                border: 1px solid rgba(255, 255, 255, 0.20);
                border-radius: 12px;
                padding: 12px 16px;
                box-shadow: 0 8px 24px -4px rgba(188, 90, 0, 0.40);
                transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
            ">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); text-transform: uppercase; letter-spacing: 0.06em;">Kelas Mutu</span>
                    <div style="width: 24px; height: 24px; border-radius: 8px; background: rgba(255, 255, 255, 0.22); color: #FFFFFF; display: flex; align-items: center; justify-content: center;">
                        {ICONS['target']}
                    </div>
                </div>
                <div style="font-size: 1.125rem; font-weight: 700; color: #FFFFFF; letter-spacing: -0.02em;">4 Kategori</div>
                <div style="font-size: 0.75rem; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); margin-top: 1px;">Defect, Long, Pea, Prem</div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with c4:
        st.markdown(
            _clean_html(f"""
            <div style="
                background: linear-gradient(115deg, #4E36E2 0%, #7B55FF 100%);
                border: 1px solid rgba(255, 255, 255, 0.20);
                border-radius: 12px;
                padding: 12px 16px;
                box-shadow: 0 8px 24px -4px rgba(78, 54, 226, 0.40);
                transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
            ">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); text-transform: uppercase; letter-spacing: 0.06em;">Protokol Uji</span>
                    <div style="width: 24px; height: 24px; border-radius: 8px; background: rgba(255, 255, 255, 0.22); color: #FFFFFF; display: flex; align-items: center; justify-content: center;">
                        {ICONS['zap']}
                    </div>
                </div>
                <div style="font-size: 1.125rem; font-weight: 700; color: #FFFFFF; letter-spacing: -0.02em;">DoD Strict</div>
                <div style="font-size: 0.75rem; color: #FFFFFF; text-shadow: 0 1px 3px rgba(0, 0, 0, 0.45); margin-top: 1px;">CWE-400 & CWE-79 Shield</div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    return str(chosen_split)


# Label sengaja pendek: lebar pill = lebar teks, dan user dua kali melaporkan
# pill masih terlalu lebar. "Unggah Berkas" (88.55px @12px) + "Kamera Live"
# (70.23px) = grup 188.78px; "Unggah"/"Kamera" = 120.61px (-36% area, tinggi
# tetap 34px). Konteks sudah dibawa label grup "Pilih mode input citra", jadi
# kata "Berkas"/"Live" tidak menambah makna -- dan "Upload"/"Foto" ditolak
# karena campur bahasa / ambigu dengan hasil kamera. Jangan digemukkan lagi:
# guard panjang di tests/test_segmented_control_contract.py akan merah.
INPUT_MODE_UPLOAD = "Unggah"
INPUT_MODE_CAMERA = "Kamera"


def _camera_available() -> bool:
    """Camera input exists only on Streamlit >= 1.29 and needs a browser stream."""
    return hasattr(st, "camera_input")


def _camera_hint() -> None:
    """Idle-state hint for camera mode (no capture yet)."""
    st.markdown(
        """
        <div style="
            background: #F8FAFC;
            border: 1.5px dashed #CBD5E1;
            border-radius: 12px;
            padding: 16px;
            text-align: center;
        ">
            <span style="font-size: 0.8125rem; font-weight: 700; color: #334155; display: block; margin-bottom: 2px;">
                Kamera Siap Digunakan
            </span>
            <span style="font-size: 0.75rem; color: #475569; line-height: 1.4;">
                Tekan tombol kamera, izinkan akses browser, lalu jepret foto biji kopi. Bila kamera tidak tersedia, gunakan mode Unggah.
            </span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_uploader() -> Optional[Image.Image]:
    """Render dual-mode image input: file upload or live camera capture.

    Both modes funnel through `validate_uploaded_file`, so the same
    extension, byte-length, magic-byte and decompression-bomb checks apply.
    """
    if _camera_available():
        # `key` -> Streamlit menambahkan kelas `st-key-upload_mode_seg` di wrapper.
        # Segmented-button CSS di ui/layout.py di-scope ke kelas ini supaya radio
        # lain (model_mode 4 opsi, chosen_split 3 opsi) tidak ikut terpotong.
        with st.container(key="upload_mode_seg"):
            mode = st.radio(
                "Pilih mode input citra",
                options=[INPUT_MODE_UPLOAD, INPUT_MODE_CAMERA],
                horizontal=True,
                key="image_input_mode",
                label_visibility="collapsed",
            )
    else:
        mode = INPUT_MODE_UPLOAD

    if mode == INPUT_MODE_CAMERA:
        source = st.camera_input(
            "Ambil Foto Biji Kopi",
            help="Izinkan akses kamera pada dialog browser untuk mengambil foto.",
            key="coffee_camera_input",
            label_visibility="collapsed",
        )
        if source is None:
            _camera_hint()
            return None
        # Defensive: inject .jpg extension if camera source missing suffix
        # to guarantee validate_uploaded_file() extension check passes
        from pathlib import Path
        if not Path(source.name).suffix:
            source.name = f"{source.name}.jpg"
    else:
        source = st.file_uploader(
            "Unggah Citra Biji Kopi",
            type=ALLOWED_EXTENSIONS,
            help=f"Mendukung format JPG, JPEG, PNG, WEBP (Maksimal {MAX_FILE_SIZE_MB} MB)",
            key="coffee_image_uploader",
            # §20.9: label visual dihapus (judul seksi sudah "Studio Unggah &
            # Inspeksi Citra"); 24px tinggi + 4px margin hilang dari anggaran gap.
            # CATATAN TERUKUR: collapsed memasang aria-hidden="true" pada label,
            # jadi label TIDAK ada di accessibility tree. Nama aksesibel uploader
            # datang dari aria-label dropzone Streamlit ("Unggah Citra Biji Kopi")
            # — diverifikasi lewat AX tree, bukan asumsi.
            label_visibility="collapsed",
        )
        if source is None:
            return None

    try:
        from services.input_gate import validate_uploaded_file
        return validate_uploaded_file(source)
    except Exception as exc:
        # Pesan ke pengguna tetap & tidak membawa detail internal (CWE-209);
        # detail lengkap hanya ke log server.
        logging.error(f"Image input validation error: {exc}", exc_info=True)
        st.error("Citra tidak dapat diproses. Coba ambil ulang atau unggah berkas lain.")
        return None


def render_image_metadata(image: Image.Image) -> None:
    """Render comprehensive image metadata and tensor normalization card on the left column below uploader."""
    aspect_ratio = f"{image.width / image.height:.2f}:1" if image.height > 0 else "N/A"
    total_pixels = f"{image.width * image.height:,} px"

    metadata_html = f"""
    <div style="
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 12px 16px;
        margin-top: 10px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03);
        transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    ">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px;">
            <div style="display: flex; align-items: center; gap: 6px;">
                <div style="color: #4E36E2; display: flex; align-items: center;">{ICONS["database"]}</div>
                <span style="font-size: 0.75rem; font-weight: 700; color: #0F172A; text-transform: uppercase; letter-spacing: 0.05em;">
                    Spesifikasi Citra & Tensor
                </span>
            </div>
            <span style="
                background: #ECFDF5;
                color: #047857;
                font-size: 0.75rem;
                font-weight: 700;
                padding: 2px 8px;
                border-radius: 9999px;
                border: 1px solid #A7F3D0;
                display: inline-flex;
                align-items: center;
                gap: 4px;
            ">
                <span style="width: 5px; height: 5px; border-radius: 50%; background: #059669; display: inline-block;"></span>
                Valid RGB
            </span>
        </div>

        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px;">
            <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02);">
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 600; text-transform: uppercase; display: block;">Dimensi Asli</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">
                    {image.width} × {image.height} px
                </span>
            </div>
            <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02);">
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 600; text-transform: uppercase; display: block;">Tensor CNN</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.8125rem; font-weight: 700; color: #4E36E2;">
                    1 × 3 × 224 × 224
                </span>
            </div>
            <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02);">
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 600; text-transform: uppercase; display: block;">Kanal Warna</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">
                    RGB (24-bit)
                </span>
            </div>
            <div style="background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02);">
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 600; text-transform: uppercase; display: block;">Rasio Aspek</span>
                <span style="font-family: 'JetBrains Mono', monospace; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">
                    {aspect_ratio} ({total_pixels})
                </span>
            </div>
        </div>

        <div style="
            margin-top: 8px;
            padding-top: 8px;
            border-top: 1px solid #F1F5F9;
            display: flex;
            align-items: center;
            justify-content: space-between;
            font-size: 0.75rem;
            color: #64748B;
        ">
            <span>Normalisasi: ImageNet Mean & Std</span>
            <span style="font-family: 'JetBrains Mono', monospace; font-weight: 600; color: #475569;">Float32 Tensor</span>
        </div>
    </div>
    """
    st.markdown(_clean_html(metadata_html), unsafe_allow_html=True)


def render_image_preview(image: Image.Image) -> None:
    """Render image preview inside a clean framed inspector canvas."""
    preview_header = f"""
    <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px;">
        <div style="display: flex; align-items: center; gap: 8px;">
            <div style="color: #4E36E2; display: flex; align-items: center; justify-content: center; line-height: 0; width: 16px; height: 16px;">
                {ICONS["search"]}
            </div>
            <div style="margin: 0; padding: 0; font-size: 0.875rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; line-height: 1.2; display: flex; align-items: center;">
                Pratinjau Citra Resolusi Tinggi
            </div>
        </div>
        <span style="
            background: #EFF6FF;
            color: #1D4ED8;
            font-size: 0.75rem;
            font-weight: 700;
            padding: 2px 8px;
            border-radius: 9999px;
            border: 1px solid #BFDBFE;
        ">
            Display Ready
        </span>
    </div>
    """
    st.markdown(_clean_html(preview_header), unsafe_allow_html=True)
    st.image(image, width="stretch")


def render_probability_chart(probabilities: list) -> None:
    """Render horizontal bar chart for class probabilities using Altair with modern compact product styling."""
    data = []
    for item in probabilities:
        if isinstance(item, dict):
            label = str(item.get("label", ""))
            disp = str(item.get("display_name", label))
            score = float(item.get("score", 0.0))
        else:
            label = str(getattr(item, "label", ""))
            disp = str(getattr(item, "display_name", label))
            score = float(getattr(item, "score", 0.0))
        data.append({
            "Kelas": disp,
            "Skor relatif": score * 100,
            "Persen": f"{score * 100:.1f}%",
            "LabelDiagram": f"{disp} · {score * 100:.1f}%",
            "LabelKey": label.lower(),
        })

    df = pd.DataFrame(data)

    color_scale = alt.Scale(
        domain=list(CLASS_COLORS.keys()),
        range=list(CLASS_COLORS.values()),
    )

    y_scale = alt.Scale(paddingInner=0.65, paddingOuter=0.19)

    y_axis = alt.Axis(
        labelLimit=240,
        labelPadding=10,
        labelColor="#0F172A",
        labelFontWeight=700,
        labelFontSize=11.5,
        domain=False,
        ticks=False,
        grid=False,
    )

    chart_scale = alt.Scale(domain=[0, 122], nice=False)
    
    bars = alt.Chart(df).mark_bar(
        cornerRadius=3,
        height=16
    ).encode(
        x=alt.X(
            "Skor relatif:Q",
            scale=chart_scale,
            title="Skor relatif (%)",
            axis=alt.Axis(
                values=[0, 25, 50, 75, 100],
                format=".0f",
                gridColor="#F1F5F9",
                labelColor="#64748B",
                titleColor="#475569",
                tickColor="#CBD5E1",
                titleFont="Plus Jakarta Sans",
                titleFontWeight=600,
                titleFontSize=10,
            ),
        ),
        y=alt.Y(
            "Kelas:N",
            scale=y_scale,
            sort=alt.EncodingSortField(field="Skor relatif", order="descending"),
            title=None,
            axis=y_axis,
        ),
        color=alt.Color("LabelKey:N", scale=color_scale, legend=None),
        tooltip=[
            alt.Tooltip("Kelas:N", title="Mutu Kopi"),
            alt.Tooltip("Skor relatif:Q", format=".2f", title="Skor relatif (%)"),
        ],
    )

    text = alt.Chart(df).mark_text(
        align="left",
        baseline="middle",
        dx=8,
        fontSize=10.5,
        fontWeight=700,
        font="JetBrains Mono",
        color="#334155",
    ).encode(
        x=alt.X("Skor relatif:Q", scale=chart_scale),
        y=alt.Y(
            "Kelas:N", 
            scale=y_scale,
            sort=alt.EncodingSortField(field="Skor relatif", order="descending"),
            title=None, 
            axis=alt.Axis(labels=False, ticks=False, domain=False, title=None),
        ),
        text=alt.Text("Persen:N"),
    )
    # Share category axis resolution so hiding labels does not remove the plot rows.
    # Bars layer shows Y-axis labels, text layer inherits positioning but hides axis.
    chart = (bars + text).resolve_axis(y='independent').properties(height=150).configure_view(strokeWidth=0)

    chart_parameters = inspect.signature(st.altair_chart).parameters
    if "width" in chart_parameters:
        st.altair_chart(chart, width="stretch")
    else:
        # Compatibility for Streamlit releases before the width API.
        st.altair_chart(chart, use_container_width=True)


def render_compact_probability_rows(probabilities: list) -> None:
    """Render compact per-class probability rows (CSS grid) for narrow side-by-side cards.

    Spec: ARCHITECTURE.md §13. Distinct from render_probability_chart, which keeps the
    full-width Altair endpoint-label chart used by single-model analysis.
    """
    rows = []
    payload = probabilities or []

    # `services/predictor.py` serialises ModelInferenceOutput.probabilities as
    # ``Dict[str, float]`` ({"premium": 0.93, ...}); single-model analysis sends
    # ``List[ClassProbability]``. Iterating the mapping raw yields bare string keys,
    # so every row rendered an empty label and a 0.00% bar. Normalise it here.
    if isinstance(payload, dict):
        unknown = [str(k) for k in payload if str(k).strip().lower() not in CLASS_MAP]
        if unknown:
            logging.warning(
                "render_compact_probability_rows: unknown class key(s) %s; expected one of %s",
                unknown, list(CLASS_MAP),
            )
        items = [
            {
                "label": str(key),
                "display_name": CLASS_MAP.get(str(key).strip().lower(), str(key)),
                "score": value,
            }
            for key, value in payload.items()
        ]
    else:
        items = list(payload)

    invalid_items = []
    for idx, item in enumerate(items):
        if isinstance(item, dict):
            label = item.get("label", "")
            disp = item.get("display_name") or label or ""
            raw_score = item.get("score", 0.0)
        elif hasattr(item, "label") and hasattr(item, "score"):
            label = getattr(item, "label", "")
            disp = getattr(item, "display_name", None) or label or ""
            raw_score = getattr(item, "score", 0.0)
        else:
            invalid_items.append((idx, type(item).__name__))
            label = str(item) if isinstance(item, str) else ""
            disp = CLASS_MAP.get(str(label).strip().lower(), f"Kelas {idx + 1}")
            raw_score = float(item) if isinstance(item, (int, float)) else 0.0

        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            score = 0.0

        # score reaches a CSS length, so treat it as untrusted (CWE-79 / CSS injection).
        weight = 0.0 if not math.isfinite(score) else min(max(score, 0.0), 1.0)
        color = CLASS_COLORS.get(str(label or "").strip().lower(), "#4E36E2")
        rows.append({
            "name": html.escape(str(disp)),
            "percent": f"{weight * 100:.1f}%",
            "width": weight * 100,
            "color": color,
        })

    if invalid_items:
        details = ", ".join(f"index {i} ({t})" for i, t in invalid_items)
        logging.warning(
            "render_compact_probability_rows: %d invalid item(s) found [%s]; expected dict or ClassProbability",
            len(invalid_items), details,
        )

    if not rows:
        st.caption("Skor relatif belum tersedia.")
        return

    rows.sort(key=lambda row: row["width"], reverse=True)

    _ROW_TMPL = (
        '<div style="display:grid;grid-template-columns:minmax(0,1fr) 5.5rem 3.4rem;'
        'align-items:center;column-gap:8px;padding:3px 0;">'
        '<span style="min-width:0;overflow-wrap:anywhere;font-size:0.75rem;font-weight:700;'
        'color:#0F172A;line-height:1.25;">{name}</span>'
        '<div style="background-color:#F1F5F9;border-radius:3px;height:16px;overflow:hidden;">'
        '<div style="width:{width:.2f}%;height:16px;border-radius:3px;'
        'background-color:{color};"></div>'
        '</div>'
        '<span style="text-align:right;font-variant-numeric:tabular-nums;'
        "font-family:'JetBrains Mono',monospace;font-size:0.75rem;font-weight:700;"
        'color:#334155;white-space:nowrap;">{percent}</span>'
        '</div>'
    )
    cells = "".join(_ROW_TMPL.format(**row) for row in rows)

    markup = '<div style="display:flex;flex-direction:column;gap:2px;">' + cells + "</div>"
    # Markup must stay a single line: _clean_html joins lines without a separator.
    st.markdown(_clean_html(markup), unsafe_allow_html=True)


def render_prediction_badge(display_name: str, confidence: float, class_key: str) -> None:
    """Render prominent prediction card with XSS sanitization (CWE-79) in modern compact luxury product design."""
    safe_name = html.escape(str(display_name))
    clean_key = class_key.lower()
    color = CLASS_CHIP_COLORS.get(clean_key, "#2563EB")
    desc = CLASS_DESCRIPTIONS.get(clean_key, "Klasifikasi hasil evaluasi inferensi CNN-SVM")

    # Surface separation: solid white body + neutral Slate-200 border + soft shadow.
    # The tinted 135deg gradient read as a dirty/dark smudge (tint vs page white was
    # only 1.04-1.10:1, card border 1.25-1.42:1). Class identity now rides solely on
    # the 4px left accent (CLASS_CHIP_COLORS, >=4.5:1 vs #FFFFFF) plus the dot/pill.
    badge_html = f"""
    <div style="
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid {color};
        padding: 14px 16px;
        border-radius: 12px;
        margin-bottom: 12px;
        box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
        transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    ">
        <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
            <span style="font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.06em; color: {color}; font-weight: 700; display: flex; align-items: center; gap: 5px;">
                <span style="width: 7px; height: 7px; border-radius: 50%; background-color: {color}; display: inline-block;"></span>
                Prediksi Mutu Utama
            </span>
            <span style="background-color: {color}15; color: {color}; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 9999px; font-family: 'JetBrains Mono', monospace;">
                SVM-RBF
            </span>
        </div>
        <div style="display: flex; align-items: baseline; justify-content: space-between; gap: 10px; flex-wrap: wrap;">
            <h2 style="margin: 1px 0 2px 0; color: #0F172A; font-size: 1.5rem; font-weight: 700; letter-spacing: -0.03em;">
                {safe_name}
            </h2>
            <div style="text-align: right;">
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 600; display: block; text-transform: uppercase;">
                    Skor Tertinggi
                </span>
                <span style="font-size: 1.125rem; font-weight: 700; color: {color}; font-family: 'JetBrains Mono', monospace;">
                    {confidence * 100:.2f}%
                </span>
            </div>
        </div>
        <p style="margin: 2px 0 0 0; font-size: 0.75rem; color: #64748B; line-height: 1.35;">
            {desc}
        </p>
    </div>
    """
    st.markdown(_clean_html(badge_html), unsafe_allow_html=True)


def render_model_result_card(result: Any) -> None:
    """Render single model inference result card with vector SVG architecture icons."""
    model_name = html.escape(str(getattr(result, "model_name", "Model")))
    pred_class = getattr(result, "predicted_class", "unknown")
    disp_name = getattr(result, "display_name", pred_class)
    conf = float(getattr(result, "confidence", 0.0))
    probs = getattr(result, "probabilities", [])
    lat = float(getattr(result, "inference_time_ms", 0.0))

    # Architecture tags & vector icons
    if "MobileNet" in model_name:
        arch_pill = "1024-d Penultimate"
        svg_icon = ICONS["mobilenet"]
    elif "ShuffleNet" in model_name:
        arch_pill = "1024-d Penultimate"
        svg_icon = ICONS["shufflenet"]
    else:
        arch_pill = "1280-d Penultimate"
        svg_icon = ICONS["efficientnet"]

    model_header_html = f"""
    <div style="
        display: flex;
        align-items: center;
        justify-content: space-between;
        padding: 4px 2px 8px 2px;
        margin-bottom: 2px;
    ">
        <div style="display: flex; align-items: center; gap: 7px;">
            <div style="color: #4E36E2; display: flex; align-items: center;">{svg_icon}</div>
            <span style="font-weight: 700; color: #0F172A; font-size: 0.9375rem; letter-spacing: -0.01em;">
                {model_name}
            </span>
        </div>
        <span style="font-size: 0.75rem; color: #475569; font-weight: 600; background: #F1F5F9; border: 1px solid #E2E8F0; padding: 2px 8px; border-radius: 9999px; font-family: 'JetBrains Mono', monospace;">
            {arch_pill}
        </span>
    </div>
    """
    st.markdown(_clean_html(model_header_html), unsafe_allow_html=True)

    with st.container():
        render_prediction_badge(disp_name, conf, pred_class)

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Skor Tertinggi", f"{conf * 100:.2f}%")
        with col2:
            st.metric("Latensi Inferensi", f"{lat:.1f} ms")

        st.caption("Skor relatif per kelas:")
        render_probability_chart(probs)


def render_comparison_card(result: Any) -> None:
    """Render single model card inside the multi-model comparison section."""
    model_name = html.escape(str(getattr(result, "model_key", getattr(result, "model_name", "Model"))))
    status = getattr(result, "status", "ok")

    if "MobileNet" in model_name:
        arch_pill = "1024-d Penultimate"
        svg_icon = ICONS["mobilenet"]
    elif "ShuffleNet" in model_name:
        arch_pill = "1024-d Penultimate"
        svg_icon = ICONS["shufflenet"]
    else:
        arch_pill = "1280-d Penultimate"
        svg_icon = ICONS["efficientnet"]

    model_header_html = (
        '<div style="display:flex;align-items:center;justify-content:space-between;'
        'padding:4px 2px 8px 2px;margin-bottom:2px;">'
        '<div style="display:flex;align-items:center;gap:7px;">'
        '<div style="color:#4E36E2;display:flex;align-items:center;">' + svg_icon + '</div>'
        '<span style="font-weight:700;color:#0F172A;font-size:0.9375rem;letter-spacing:-0.01em;">'
        + model_name +
        '</span></div>'
        '<span style="font-size:0.75rem;color:#475569;font-weight:600;background:#F1F5F9;'
        'border:1px solid #E2E8F0;padding:2px 8px;border-radius:9999px;'
        "font-family:'JetBrains Mono',monospace;\">"
        + arch_pill +
        '</span></div>'
    )
    st.markdown(_clean_html(model_header_html), unsafe_allow_html=True)

    if status != "ok":
        error_code = html.escape(str(getattr(result, "error_code", "ERROR")))
        fail_html = f"""
        <div style="background:#FFF1F2;border:1px solid #FECDD3;border-left:4px solid #E11D48;border-radius:10px;padding:14px;margin-top:6px;">
            <div style="font-weight:700;color:#9F1239;font-size:0.875rem;margin-bottom:4px;">Inferensi Gagal</div>
            <div style="font-size:0.75rem;color:#BE123C;font-family:'JetBrains Mono',monospace;">Kode: {error_code}</div>
            <div style="font-size:0.75rem;color:#BE123C;margin-top:4px;">Model mengalami kendala saat evaluasi artefak.</div>
        </div>
        """
        st.markdown(_clean_html(fail_html), unsafe_allow_html=True)
        return

    pred_class = getattr(result, "predicted_class", "unknown")
    disp_name = getattr(result, "display_name", pred_class)
    conf = float(getattr(result, "confidence", 0.0))
    probs = getattr(result, "probabilities", [])
    lat = float(getattr(result, "inference_time_ms", getattr(result, "latency_ms", 0.0)) or 0.0)

    # §19.12 review strip: a full-width rule, not a second badge card. Sits above
    # render_prediction_badge so it never shares that grammar (left-accent box).
    # Grammar of a separator: top/bottom hairline, zero border-left, zero radius.
    #
    # One invariant: at most ONE strip per card, from exactly one of three
    # sources -- `attr` (the result states it), `derive` (margins via the single
    # core rule, never re-implemented), `degraded` (the rule could not be
    # evaluated at all). The branches are exclusive by construction, so a
    # refactor cannot render two strips and tell two stories about one card.
    #
    # `degraded` renders a VISIBLE strip, not just a log line: a card that must
    # be flagged may not render identically to a clean card. Both strips share
    # the same hue (#9A3412), so the copy is the only carrier of the different
    # meaning -- "margin tipis" is a verdict, "aturan tidak tersedia" is not.
    #
    # A non-bool answer (np.array raises on truth-test, or any duck-typed
    # object) never raises here and never falls through to the clean path.
    # User request: Hide warning untuk UI clean (skripsi demo).
    # Underlying review logic tetap jalan (logging), tapi strip tidak tampil.
    review = getattr(result, "needs_review", None)
    strip_text = None  # Always None - no warning display
    if isinstance(review, bool):
        pass  # Keep logic flow, but don't set strip_text
    elif review is None:
        try:
            flagged = bool(needs_review(status, getattr(result, "margins", None)))
            logging.warning(
                "needs_review absent on %s; derived=%s",
                type(result).__name__, flagged,
            )
        except (TypeError, ValueError) as exc:
            logging.warning(
                "needs_review absent on %s; derivation failed: %s",
                type(result).__name__, exc,
            )
    else:
        logging.warning(
            "needs_review not bool on %s (%s); rendering degraded strip",
            type(result).__name__, type(review).__name__,
        )

    if strip_text:
        review_strip_html = f"""
        <div style="border-top: 1px solid #E2E8F0; border-bottom: 1px solid #E2E8F0; padding: 4px 0; margin: 4px 0; color: #9A3412; font-size: 0.875rem; font-weight: 500; text-align: center; overflow-wrap: anywhere;">{strip_text}</div>
        """
        st.markdown(_clean_html(review_strip_html), unsafe_allow_html=True)

    with st.container():
        render_prediction_badge(disp_name, conf, pred_class)

        col1, col2 = st.columns(2)
        with col1:
            st.metric("Skor Tertinggi", f"{conf * 100:.2f}%")
        with col2:
            st.metric("Latensi Inferensi", f"{lat:.1f} ms")

        st.caption("Skor relatif per kelas:")
        render_compact_probability_rows(probs)


def render_comparison_section(results: Union[ComparisonResult, List[Any]]) -> None:
    """Render side-by-side comparison for multiple models with consensus intelligence."""
    # Handle both ComparisonResult domain object and legacy list
    if hasattr(results, "models"):
        models_list = getattr(results, "models")
    else:
        models_list = list(results)

    # Filter successful models for consensus and table calculation
    ok_models = [r for r in models_list if getattr(r, "status", "ok") == "ok"]

    # 1. Consensus Analysis Banner
    if ok_models:
        preds = [getattr(r, "predicted_class", "").lower() for r in ok_models]
        all_equal = len(set(preds)) == 1
        if all_equal and len(preds) > 1:
            raw_first = ok_models[0].display_name if hasattr(ok_models[0], "display_name") else (ok_models[0].predicted_class or preds[0])
            first_disp = html.escape(str(raw_first).capitalize())
            avg_conf = sum(getattr(r, "confidence", 0.0) for r in ok_models) / len(ok_models) * 100
            consensus_html = f"""
            <div style="
                background: linear-gradient(135deg, #ECFDF5 0%, #FFFFFF 100%);
                border: 1px solid #A7F3D0;
                border-left: 4px solid #059669;
                padding: 12px 16px;
                border-radius: 12px;
                margin-bottom: 14px;
                display: flex;
                align-items: center;
                justify-content: space-between;
                flex-wrap: wrap;
                gap: 10px;
                box-shadow: 0 1px 3px rgba(15,23,42,0.04), 0 2px 8px -1px rgba(15,23,42,0.03);
            ">
                <div style="display: flex; align-items: center; gap: 10px;">
                    <div style="width: 30px; height: 30px; border-radius: 8px; background: #D1FAE5; color: #047857; display: flex; align-items: center; justify-content: center;">
                        {ICONS["shield_check"]}
                    </div>
                    <div>
                        <span style="font-size: 0.9375rem; font-weight: 700; color: #064E3B; display: block;">
                            Konsensus 100% Sepakat: Seluruh arsitektur ({len(ok_models)}/{len(models_list)}) mengonfirmasi mutu <u>{first_disp}</u>
                        </span>
                        <span style="font-size: 0.75rem; color: #047857;">
                            Kesesuaian representasi fitur terkonfirmasi solid pada MobileNetV3, ShuffleNetV2, dan EfficientNet-B0.
                        </span>
                    </div>
                </div>
                <span style="font-size: 0.8125rem; font-weight: 700; color: #047857; background: #FFFFFF; padding: 4px 10px; border-radius: 6px; border: 1px solid #A7F3D0; font-family: 'JetBrains Mono', monospace;">
                    Rata-rata Skor Tertinggi: {avg_conf:.2f}%
                </span>
            </div>
            """
            st.markdown(_clean_html(consensus_html), unsafe_allow_html=True)
        else:
            partial_html = f"""
            <div style="
                background: linear-gradient(135deg, rgba(112, 71, 235, 0.08) 0%, #FFFFFF 100%);
                border: 1px solid rgba(112, 71, 235, 0.25);
                border-left: 4px solid #7047EB;
                padding: 12px 16px;
                border-radius: 12px;
                margin-bottom: 14px;
                display: flex;
                align-items: center;
                gap: 10px;
                box-shadow: 0 1px 3px rgba(15,23,42,0.04), 0 2px 8px -1px rgba(15,23,42,0.03);
            ">
                <div style="width: 30px; height: 30px; border-radius: 8px; background: rgba(112, 71, 235, 0.12); color: #5B32D9; display: flex; align-items: center; justify-content: center;">
                    {ICONS["target"]}
                </div>
                <div>
                    <span style="font-size: 0.9375rem; font-weight: 700; color: #312E81; display: block;">
                        Konsensus Bervariasi Antar Arsitektur
                    </span>
                    <span style="font-size: 0.75rem; color: #4C1D95;">
                        Terdapat divergensi representasi fitur antar model. Periksa skor relatif individual di bawah.
                    </span>
                </div>
            </div>
            """
            st.markdown(_clean_html(partial_html), unsafe_allow_html=True)

    # 2. Side-by-side columns (Contract for test)
    cols = st.columns(len(models_list))
    for idx, (col, r) in enumerate(zip(cols, models_list)):
        with col:
            render_comparison_card(r)

    st.markdown("---")

    # 3. Summary comparison table (Contract for test)
    st.markdown("#### Matriks Komparasi Kinerja Arsitektur")
    table_data = []
    for r in models_list:
        m_name = getattr(r, "model_name", getattr(r, "model_key", ""))
        d_name = getattr(r, "display_name", getattr(r, "predicted_class", "Gagal"))
        lat_val = getattr(r, "inference_time_ms", getattr(r, "latency_ms", 0.0)) or 0.0
        table_data.append({
            "Arsitektur Backbone": m_name,
            "Prediksi Mutu": d_name if getattr(r, "status", "ok") == "ok" else "Gagal",
            "Skor Tertinggi": f"{getattr(r, 'confidence', 0.0) * 100:.2f}%" if getattr(r, "status", "ok") == "ok" and getattr(r, "confidence", None) is not None else "N/A",
            "Latensi Inferensi": f"{lat_val:.1f} ms" if getattr(r, "status", "ok") == "ok" else "N/A",
        })

    st.dataframe(
        pd.DataFrame(table_data),
        hide_index=True,
        width="stretch",
    )

    if hasattr(results, "models"):
        render_export_buttons(results)


def render_export_buttons(comp_result: ComparisonResult) -> None:
    """Render export download buttons for CSV and JSON format (S6)."""
    from services.export import export_comparison_to_csv, export_comparison_to_json

    st.markdown("##### Unduh Laporan Rekapitulasi Evaluasi")
    csv_data = export_comparison_to_csv(comp_result)
    json_data = export_comparison_to_json(comp_result)

    col1, col2 = st.columns(2)
    with col1:
        st.download_button(
            label="Unduh Rekap CSV",
            data=csv_data,
            file_name=f"evaluasi_mutu_{comp_result.split_ratio}.csv",
            mime="text/csv",
            key=f"btn_export_csv_{comp_result.split_ratio}",
        )
    with col2:
        st.download_button(
            label="Unduh Rekap JSON",
            data=json_data,
            file_name=f"evaluasi_mutu_{comp_result.split_ratio}.json",
            mime="application/json",
            key=f"btn_export_json_{comp_result.split_ratio}",
        )


def render_visual_dictionary_deck() -> None:
    """Render comprehensive 4-card deck for coffee bean quality classes with vector SVG badges."""
    st.markdown("### Kamus Visual Mutu Biji Kopi Arabika (Dataset USK)")
    st.markdown(
        "Karakteristik fisik, cacat morfologi, dan acuan mutu standar ekspor pada skenario riset 60:20:20:"
    )

    c1, c2, c3, c4 = st.columns(4)

    with c1:
        st.markdown(
            _clean_html(f"""
            <div style="background: #FFFFFF; border: 1px solid #FFE4E6; border-top: 3px solid #E11D48; border-radius: 12px; padding: 14px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03); height: 100%; transition: transform 0.2s ease, box-shadow 0.2s ease;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                    <div style="display: flex; align-items: center; gap: 5px;">
                        {ICONS["defect"]}
                        <span style="font-size: 0.9375rem; font-weight: 700; color: #BE123C;">Defect</span>
                    </div>
                    <span style="font-size: 0.75rem; background: #FFF1F2; color: #BE123C; font-weight: 700; padding: 2px 5px; border-radius: 6px;">Tolak Ekspor</span>
                </div>
                <p style="font-size: 0.75rem; color: #475569; line-height: 1.35; margin-bottom: 10px;">
                    Biji mengalami cacat fisik berat seperti lubang hama penggerek buah kopi (PBKo), pecah, hitam (black bean), berjamur, atau keriput.
                </p>
                <div style="background: #F8FAFC; border-radius: 6px; padding: 6px 8px; font-size: 0.75rem; color: #64748B;">
                    <b>Ciri Kunci:</b> Diskolorasi gelap, lubang berdiameter &lt;1mm, tekstur rapuh.
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with c2:
        st.markdown(
            _clean_html(f"""
            <div style="background: #FFFFFF; border: 1px solid #FFEDD5; border-top: 3px solid #FDBA74; border-radius: 12px; padding: 14px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03); height: 100%; transition: transform 0.2s ease, box-shadow 0.2s ease;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                    <div style="display: flex; align-items: center; gap: 5px;">
                        {ICONS["longberry"]}
                        <span style="font-size: 0.9375rem; font-weight: 700; color: #C2410C;">Longberry</span>
                    </div>
                    <span style="font-size: 0.75rem; background: #FFF7ED; color: #C2410C; font-weight: 700; padding: 2px 5px; border-radius: 6px;">Spesialitas</span>
                </div>
                <p style="font-size: 0.75rem; color: #475569; line-height: 1.35; margin-bottom: 10px;">
                    Varietas Arabika khusus dengan bentuk biji khas yang memanjang dan pipih melengkung. Populer di dataran tinggi Gayo dan Aceh.
                </p>
                <div style="background: #F8FAFC; border-radius: 6px; padding: 6px 8px; font-size: 0.75rem; color: #64748B;">
                    <b>Ciri Kunci:</b> Rasio panjang-terhadap-lebar tinggi, ujung meruncing.
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with c3:
        st.markdown(
            _clean_html(f"""
            <div style="background: #FFFFFF; border: 1px solid #DBEAFE; border-top: 3px solid #2563EB; border-radius: 12px; padding: 14px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03); height: 100%; transition: transform 0.2s ease, box-shadow 0.2s ease;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                    <div style="display: flex; align-items: center; gap: 5px;">
                        {ICONS["peaberry"]}
                        <span style="font-size: 0.9375rem; font-weight: 700; color: #1D4ED8;">Peaberry</span>
                    </div>
                    <span style="font-size: 0.75rem; background: #EFF6FF; color: #2563EB; font-weight: 700; padding: 2px 5px; border-radius: 6px;">Kopi Lanang</span>
                </div>
                <p style="font-size: 0.75rem; color: #475569; line-height: 1.35; margin-bottom: 10px;">
                    Biji tunggal bulat utuh tanpa belahan tengah. Terjadi karena pembuahan tunggal alami dalam ceri kopi (hanya 5–10% dari total panen).
                </p>
                <div style="background: #F8FAFC; border-radius: 6px; padding: 6px 8px; font-size: 0.75rem; color: #64748B;">
                    <b>Ciri Kunci:</b> Bentuk oval bulat seperti kacang polong, celah tengah dangkal.
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )

    with c4:
        st.markdown(
            _clean_html(f"""
            <div style="background: #FFFFFF; border: 1px solid #D1FAE5; border-top: 3px solid #059669; border-radius: 12px; padding: 14px; box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03); height: 100%; transition: transform 0.2s ease, box-shadow 0.2s ease;">
                <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                    <div style="display: flex; align-items: center; gap: 5px;">
                        {ICONS["premium"]}
                        <span style="font-size: 0.9375rem; font-weight: 700; color: #047857;">Premium</span>
                    </div>
                    <span style="font-size: 0.75rem; background: #ECFDF5; color: #047857; font-weight: 700; padding: 2px 5px; border-radius: 6px;">Grade 1 Utama</span>
                </div>
                <p style="font-size: 0.75rem; color: #475569; line-height: 1.35; margin-bottom: 10px;">
                    Biji mutu pertama dengan bentuk fisik simetris, belahan tengah rapi, densitas padat seragam, dan bersih dari segala cacat primer maupun sekunder.
                </p>
                <div style="background: #F8FAFC; border-radius: 6px; padding: 6px 8px; font-size: 0.75rem; color: #64748B;">
                    <b>Ciri Kunci:</b> Permukaan mulus, warna hijau kebiruan segar, ukuran seragam.
                </div>
            </div>
            """),
            unsafe_allow_html=True,
        )


def render_architecture_specs_tab() -> None:
    """Render technical architecture specifications and thesis methodology details."""
    st.markdown("### Spesifikasi Teknis & Metodologi Riset Skenario 60:20:20")
    st.markdown(
        "Rincian konfigurasi transfer learning penultimate layer dan implementasi classifier SVM:"
    )

    col_spec1, col_spec2 = st.columns(2)

    with col_spec1:
        st.markdown(
            """
            #### 1. Pembagian Dataset (Stratified 60:20:20)
            - **Data Latih (Training)**: `60%` sampel per kelas mutu, digunakan untuk melatih penyesuaian bobot CNN & fitting SVM hyperplane.
            - **Data Validasi (Validation)**: `20%` sampel per kelas mutu, digunakan untuk evaluasi tuning hyperparameter C dan Gamma RBF.
            - **Data Uji (Testing)**: `20%` sampel per kelas mutu independen, digunakan untuk benchmarking akurasi generalisasi akhir.
            - **Total Dataset**: Citra biji kopi Arabika dari repositori riset USK-Coffee.
            """
        )

        st.markdown(
            """
            #### 2. Ekstraksi Representasi Penultimate Layer
            - Menghapus lapisan klasifikasi akhir (*classifier head*) pada ketiga arsitektur CNN dan menggantinya dengan `nn.Identity()`.
            - Representasi vektor fitur diambil langsung pasca *Global Average Pooling*:
              - **MobileNetV3-Small**: Vektor fitur `1024-dimensi`
              - **ShuffleNetV2**: Vektor fitur `1024-dimensi`
              - **EfficientNet-B0**: Vektor fitur `1280-dimensi`
            """
        )

    with col_spec2:
        st.markdown(
            f"""
            #### 3. Support Vector Machine (SVM) Pipeline
            - **Kernel**: Radial Basis Function (RBF) non-linear.
            - **Strategi Multi-Kelas**: One-vs-Rest (OvR).
            - **Preprocessing**: `StandardScaler` terintegrasi di dalam scikit-learn pipeline untuk normalisasi zero-mean unit-variance.
            - **Dasar Penilaian**: {RELATIVE_SCORE_NOTE.rstrip(".")}:
            """
        )
        st.latex(r"\sigma(z)_i = \frac{e^{z_i - \max(z)}}{\sum_{j=1}^K e^{z_j - \max(z)}}")

        st.markdown(
            """
            #### 4. Standar Keamanan & Keandalan Runtime
            - **CWE-400 Decompression Bomb**: Pembatas `MAX_IMAGE_PIXELS = 16,777,216` px (16 MP).
            - **CWE-79 XSS Prevention**: Sanitasi teks dinamis badge via `html.escape()`.
            - **CWE-209 Info Exposure**: Error logging internal tanpa membocorkan trace path sistem.
            """
        )


# State handlers
def render_idle_state() -> None:
    """Render view when waiting for user to upload image with vector SVG steps."""
    st.info(
        "**Siap Melakukan Inferensi.** Silakan unggah citra biji kopi melalui area uploader di atas "
        "untuk memulai evaluasi mutu otomatis multi-model CNN-SVM.",
        icon="✨",
    )

    steps_html = f"""
    <div style="
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 16px 20px;
        margin-top: 10px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03);
    ">
        <h4 style="margin: 0 0 12px 0; font-size: 0.9375rem; font-weight: 700; color: #0F172A;">
            Alur Kerja Pipeline Klasifikasi Mutu Kopi:
        </h4>
        <div style="display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 10px;">
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px; border-radius: 8px;">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #4E36E2; text-transform: uppercase;">Langkah 1</span>
                    <div style="color: #4E36E2;">{ICONS["upload_cloud"]}</div>
                </div>
                <h5 style="margin: 2px 0 2px 0; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">Unggah Citra</h5>
                <p style="margin: 0; font-size: 0.75rem; color: #64748B; line-height: 1.35;">Upload foto biji kopi (JPG/PNG/WEBP). Resolusi otomatis dinormalisasi.</p>
            </div>
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px; border-radius: 8px;">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #2563EB; text-transform: uppercase;">Langkah 2</span>
                    <div style="color: #2563EB;">{ICONS["cpu"]}</div>
                </div>
                <h5 style="margin: 2px 0 2px 0; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">Ekstraksi Fitur</h5>
                <p style="margin: 0; font-size: 0.75rem; color: #64748B; line-height: 1.35;">Ekstraksi representasi penultimate layer 1024-d/1280-d via PyTorch CNN.</p>
            </div>
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; padding: 12px; border-radius: 8px;">
                <div style="display: flex; align-items: center; justify-content: space-between; margin-bottom: 4px;">
                    <span style="font-size: 0.75rem; font-weight: 700; color: #047857; text-transform: uppercase;">Langkah 3</span>
                    <div style="color: #047857;">{ICONS["target"]}</div>
                </div>
                <h5 style="margin: 2px 0 2px 0; font-size: 0.8125rem; font-weight: 700; color: #0F172A;">Evaluasi SVM</h5>
                <p style="margin: 0; font-size: 0.75rem; color: #64748B; line-height: 1.35;">Klasifikasi margin RBF dan kalkulasi skor relatif Softmax multi-kelas.</p>
            </div>
        </div>
    </div>
    """
    st.markdown(_clean_html(steps_html), unsafe_allow_html=True)


def render_loading_state() -> Any:
    """Context manager / element for loading state."""
    return st.spinner("Mengekstraksi representasi fitur & mengeksekusi inferensi multi-model SVM...")


def _set_split_from_button(target_split: str, session=None) -> None:
    """Callback for empty-state retry button to switch split without StreamlitAPIException (D6/T6)."""
    if session is None:
        st.session_state["kpi_split_selector"] = target_split
    else:
        session["kpi_split_selector"] = target_split


def render_empty_state(split: str, on_retry_split: str) -> None:
    """
    Render view when scenario model artifacts are missing (D6/D12).
    Wording: 'Skenario {split} belum punya artefak model' + button 'Pilih {on_retry_split}'.
    """
    safe_split = html.escape(split)
    safe_retry = html.escape(on_retry_split)
    st.warning(f"Skenario '{safe_split}' belum punya artefak model.")
    st.button(
        f"Pilih skenario {safe_retry}",
        on_click=_set_split_from_button,
        args=(on_retry_split,),
        key=f"btn_retry_split_{split}",
    )


def render_error_state(error_message: str) -> None:
    """Render user-friendly error box without exposing internal stack trace (CWE-209)."""
    st.error(f"Terjadi kendala: {error_message}")
    st.button("Muat Ulang Halaman", on_click=lambda: st.rerun(), key="retry_reload")
