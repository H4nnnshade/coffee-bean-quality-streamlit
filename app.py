"""Main application entry point for Coffee Bean Quality Classification Web App."""

import logging
import streamlit as st

from core import (
    ALLOWED_SPLITS,
    DEFAULT_SPLIT,
    SPLIT_DISPLAY_NAMES,
    ModelArtifactNotFoundError,
)
from ui.layout import (
    setup_page_config,
    render_header,
    render_footer,
)
from ui.components import (
    render_kpi_metrics_bar,
    render_uploader,
    render_image_metadata,
    render_image_preview,
    render_model_result_card,
    render_comparison_section,
    render_visual_dictionary_deck,
    render_architecture_specs_tab,
    render_idle_state,
    render_loading_state,
    render_empty_state,
    render_error_state,
)
from ui.state import resolve_result_state

# Configure internal server logging (safe from exposing internal path to UI)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# 1. Page Configuration
setup_page_config()

# 2. Header
render_header()

# 3. Top Executive KPI Bar (includes interactive split dropdown selector)
selected_split = render_kpi_metrics_bar()

# 4. Input & Inspection Studio Card
# §20.9: header uploader didemosi jadi baris judul inline. Chrome (background,
# border, border-radius, box-shadow) dilarang — itulah yang menambah 28.8px +
# 14px margin sehingga jarak kartu KPI terakhir -> dropzone jadi 128.8px.
#Anchor metrik = dropzone.top, bukan header.top (ARCHITECTURE.md §20.9).
st.markdown(
    """
    <div class="upload-studio-header" style="
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 4px;
        margin: 0 0 8px 0;
        padding: 0;
        flex-wrap: wrap;
        line-height: 1.15;
    ">
        <div style="display: flex; align-items: center; gap: 8px;">
            <div style="display: flex; align-items: center; justify-content: center; color: #4E36E2; line-height: 0;">
                <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="display: block;"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>
            </div>
            <h3 style="margin: 0; padding: 0; font-size: 0.9375rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; line-height: 1.2; display: inline-flex; align-items: center;">
                Studio Unggah & Inspeksi Citra
            </h3>
        </div>
        <span style="font-size: 0.75rem; line-height: 1.2; color: #475569; font-weight: 600; background: #F1F5F9; border: 1px solid #E2E8F0; padding: 1px 6px; border-radius: 6px; font-family: 'JetBrains Mono', monospace; display: inline-flex; align-items: center;">
            Max 10 MB • Auto-Normalized 224px
        </span>
    </div>
    """,
    unsafe_allow_html=True,
)

col_input, col_meta = st.columns([1, 1], gap="medium")

with col_input:
    image = render_uploader()
    if image is not None:
        render_image_metadata(image)

with col_meta:
    if image is not None:
        render_image_preview(image)
    else:
        st.markdown(
            """
            <div style="
                background: #F8FAFC;
                border: 1.5px dashed #CBD5E1;
                border-radius: 12px;
                padding: 24px 14px;
                text-align: center;
                height: 100%;
                display: flex;
                flex-direction: column;
                justify-content: center;
                align-items: center;
            ">
                <div style="color: #475569; margin-bottom: 6px;">
                    <svg width="30" height="30" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/></svg>
                </div>
                <span style="font-size: 0.875rem; font-weight: 700; color: #334155; margin-bottom: 3px;">
                    Pratinjau Citra Belum Tersedia
                </span>
                <span style="font-size: 0.75rem; color: #475569; max-width: 280px; line-height: 1.4;">
                    Pilih atau jatuhkan berkas foto biji kopi pada zona drop di sebelah kiri untuk inspeksi dimensi dan normalisasi tensor.
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

st.markdown("</div>", unsafe_allow_html=True)

# 5. Core Analytics Workspace (Pristine Compact Tabs)
tab_multi, tab_single, tab_dictionary, tab_specs = st.tabs([
    "Studio Evaluasi Multi-Model (Side-by-Side)",
    "Analisis Model Tunggal",
    "Kamus Mutu Kopi Arabika",
    "Spesifikasi Riset & Arsitektur",
])

with tab_multi:
    if image is None:
        render_idle_state()
    else:
        try:
            with render_loading_state():
                try:
                    from services.predictor import predict_all_models
                except ImportError:
                    logging.error("Backend services missing", exc_info=True)
                    st.warning(
                        "Layanan backend inferensi sedang disiapkan oleh tim backend (@padolo). "
                        "Silakan pastikan modul `services.predictor` telah siap."
                    )
                    st.stop()

                comp_result = predict_all_models(image, split=selected_split)

            state = resolve_result_state(comp_result.models)
            if state in ("ok", "partial"):
                render_comparison_section(comp_result)
            elif state == "empty":
                on_retry_split = next((s for s in ALLOWED_SPLITS if s != selected_split), DEFAULT_SPLIT)
                render_empty_state(selected_split, on_retry_split)
            else:
                render_error_state(
                    f"Gagal memuat artefak model untuk skenario {selected_split} atau terjadi kesalahan integritas. "
                    "Silakan coba kembali atau hubungi administrator."
                )

        except ModelArtifactNotFoundError as exc:
            logging.error(f"Model artifact not found: {exc}", exc_info=True)
            on_retry_split = next((s for s in ALLOWED_SPLITS if s != selected_split), DEFAULT_SPLIT)
            render_empty_state(selected_split, on_retry_split)
        except Exception as exc:
            logging.error(f"Inference pipeline execution error: {exc}", exc_info=True)
            render_error_state("Gagal memproses klasifikasi citra. Silakan coba kembali atau periksa masukan.")

with tab_single:
    st.markdown("#### Pilih Arsitektur Backbone untuk Analisis Mendalam")
    selected_backbone = st.radio(
        "Arsitektur:",
        ["MobileNetV3-Small", "ShuffleNetV2", "EfficientNet-B0"],
        horizontal=True,
        label_visibility="collapsed",
        # `key` -> kelas `st-key-backbone_seg` di container elemen, dipakai
        # selector `:is(.st-key-upload_mode_seg, .st-key-backbone_seg)` di
        # ui/layout.py supaya tombol ini memakai pill yang sama dengan pemilih
        # mode input. Tanpa key, CSS segmented tidak match sama sekali.
        key="backbone_seg",
    )

    if image is None:
        st.info("Silakan unggah citra biji kopi di atas untuk mengevaluasi arsitektur ini secara mendalam.")
    else:
        try:
            with st.spinner(f"Menjalankan inferensi pada {selected_backbone}..."):
                from services.predictor import predict_single_model
                res = predict_single_model(image, selected_backbone, split=selected_split)
                render_model_result_card(res)
        except ModelArtifactNotFoundError as exc:
            logging.error(f"Single model artifact not found: {exc}", exc_info=True)
            render_error_state(
                f"Berkas bobot model {selected_backbone} untuk skenario {selected_split} tidak ditemukan di sistem. "
                "Silakan pilih skenario split data lainnya."
            )
        except Exception as exc:
            logging.error(f"Single model execution error: {exc}", exc_info=True)
            render_error_state("Gagal memproses model tunggal.")

with tab_dictionary:
    render_visual_dictionary_deck()

with tab_specs:
    render_architecture_specs_tab()

# 6. Minimalist Luxury Product Footer
render_footer()
