"""Streamlit UI layout, modern product design system, and compact shell structure."""

import streamlit as st


def _clean_html(raw: str) -> str:
    """Strip leading/trailing whitespace from each line to prevent Markdown code-block interpretation."""
    return "".join(line.strip() for line in raw.splitlines())


# Vector SVG Icons (Lucide / Feather Standard Specifications, 14-20px)
SVG_ICONS = {
    "logo": """<svg width="100%" height="100%" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg">
        <rect width="32" height="32" rx="8" fill="url(#coffee_brand_grad)" />
        <path d="M16 6C10.477 6 6 10.477 6 16C6 21.523 10.477 26 16 26C21.523 26 26 21.523 26 16C26 10.477 21.523 6 16 6Z" fill="#FFFFFF" fill-opacity="0.28"/>
        <path d="M16 8C13 12 13 20 16 24C19 20 19 12 16 8Z" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round"/>
        <circle cx="11.5" cy="13.5" r="1.5" fill="#FFFFFF"/>
        <circle cx="20.5" cy="18.5" r="1.5" fill="#DDD6FE"/>
        <defs>
            <linearGradient id="coffee_brand_grad" x1="0" y1="0" x2="32" y2="32" gradientUnits="userSpaceOnUse">
                <stop stop-color="#4E36E2" />
                <stop offset="1" stop-color="#7047EB" />
            </linearGradient>
        </defs>
    </svg>""",
    "cpu": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>""",
    "database": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>""",
    "zap": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>""",
    "target": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>""",
    "shield_check": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/></svg>""",
    "sparkle": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>""",
    "coffee": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 8h1a4 4 0 0 1 0 8h-1"/><path d="M2 8h16v9a4 4 0 0 1-4 4H6a4 4 0 0 1-4-4V8z"/><line x1="6" y1="1" x2="6" y2="4"/><line x1="10" y1="1" x2="10" y2="4"/><line x1="14" y1="1" x2="14" y2="4"/></svg>""",
    "activity": """<svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>""",
}


def setup_page_config() -> None:
    """Set global Streamlit page configuration and inject modern luxury product design tokens."""
    st.set_page_config(
        page_title="Arabica Vision AI | Multi-Model CNN-SVM Studio",
        page_icon="☕",
        layout="wide",
        initial_sidebar_state="collapsed",
    )

    # Ultra-refined design system CSS (Linear, Stripe, Apple HIG, Vercel inspired)
    css = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:ital,wght@0,400;0,500;0,600;0,700;0,800;1,400&family=JetBrains+Mono:wght@400;500;600;700&display=swap');

    :root {
        --font-sans: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        --font-mono: 'JetBrains Mono', ui-monospace, Menlo, Monaco, monospace;
        --bg-main: #F8FAFC;
        --bg-surface: #FFFFFF;
        --border-subtle: #E2E8F0;
        --border-medium: #CBD5E1;
        --text-primary: #0F172A;
        --text-secondary: #475569;
        --text-tertiary: #475569;
        --brand-violet: #4E36E2;
        --brand-violet-dark: #3730A3;
        --brand-magenta: #F53689;
        --brand-violet-subtle: rgba(112, 71, 235, 0.08);
        --brand-indigo: #2563EB;
        --brand-emerald: #059669;
    }

    html, body, [class*="css"] {
        font-family: var(--font-sans);
        color: var(--text-primary);
        background-color: var(--bg-main);
        -webkit-font-smoothing: antialiased;
        -moz-osx-font-smoothing: grayscale;
    }

    .block-container {
        padding-top: 1rem !important;
        padding-bottom: 2rem !important;
        padding-left: 1.5rem !important;
        padding-right: 1.5rem !important;
        max-width: 1320px !important;
    }

    /* Header-specific responsive rules stay beside header markup. */
    @media (max-width: 600px) {
        .brand-title { font-size: 1.125rem !important; }
        .brand-version { font-size: 0.75rem !important; padding: 4px 8px !important; }
        .brand-subtitle { font-size: 0.75rem !important; line-height: 1.2 !important; }
        .brand-copy > p:nth-of-type(2) { font-size: 0.75rem !important; }
        .brand-identity-row { gap: 5px !important; align-items: center !important; }
        .brand-identity-row .brand-version { align-self: center !important; margin-top: 0 !important; }
        .brand-copy { flex-basis: 0 !important; gap: 2px !important; }
        .brand-copy > p { margin-top: 0 !important; }
    }

    /* Streamlit App Shell Header */
    header[data-testid="stHeader"] {
        background-color: rgba(248, 250, 252, 0.85);
        backdrop-filter: blur(12px);
        -webkit-backdrop-filter: blur(12px);
        border-bottom: 1px solid rgba(226, 232, 240, 0.8);
        height: 2.75rem;
    }

    /* Streamlit Sidebar Polish */
    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%);
        border-right: 1px solid var(--border-subtle);
        box-shadow: 1px 0 10px rgba(15, 23, 42, 0.02);
    }
    section[data-testid="stSidebar"] .block-container {
        padding-top: 1.5rem !important;
        padding-left: 1rem !important;
        padding-right: 1rem !important;
    }

    /* Tabs Styling - Linear / Vercel Compact Pill Navigation */
    div[data-testid="stTabs"] {
        margin-top: 6px;
    }
    div[data-testid="stTabs"] [role="tablist"] {
        gap: 6px;
        background: #F1F5F9;
        padding: 4px;
        border-radius: 12px;
        border: 1px solid #E2E8F0;
    }
    div[data-testid="stTabs"] [data-testid="stTab"] {
        font-family: var(--font-sans);
        font-size: 0.8125rem;
        font-weight: 600;
        color: #475569;
        border-radius: 8px;
        padding: 8px 16px;
        border: none;
        background: transparent;
        transition: all 0.18s cubic-bezier(0.16, 1, 0.3, 1);
        height: auto;
    }
    div[data-testid="stTabs"] [data-testid="stTab"][aria-selected="true"] {
        background: #FFFFFF !important;
        color: #0F172A !important;
        font-weight: 700 !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08), 0 2px 6px rgba(15, 23, 42, 0.04) !important;
    }
    div[data-testid="stTabs"] [data-baseweb="tab-highlight"] {
        display: none !important;
    }

    /* Segmented Button - Material 3 Filled Segmented Button (upload mode selector)
       SCOPE: hanya kontrol upload (`st.container(key="upload_mode_seg")`).
       Radio lain (model_mode 4 opsi di layout.py, chosen_split 3 opsi di
       components.py) sengaja TIDAK kena: label panjang + nowrap + overflow:hidden
       akan terpotong keras, dan M3 segmented membatasi label pendek + maks 5 segmen.
       Segment fill is painted on the inner text div (> div:last-child), which is
       stretched to the full segment box; `font-weight` inside <label> resolves to
       400 in Streamlit's DOM, so the label must not carry typography. */
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] > div[role="radiogroup"] {
        display: flex;
        /* wrap, bukan nowrap: pill yang sama dipakai radio backbone 3 opsi
           ("MobileNetV3-Small", "ShuffleNetV2", "EfficientNet-B0") yang tidak
           muat satu baris di 390px. nowrap + ellipsis memotong nama arsitektur;
           wrap membiarkannya utuh jadi 2 baris. Upload (2 label pendek) tidak
           pernah butuh baris kedua. */
        flex-wrap: wrap;
        gap: 0 !important;
        padding: 0;
        margin: 0;
        border: 1px solid #CBD5E1;
        border-radius: 9999px;
        background: #FFFFFF;
        overflow: hidden;
        /* 44px + 2x border 1px = pill 46px: kembali ke target ketuk WCAG 2.5.5
           AAA. Riwayatnya berbalik -- 44 -> 32 -> 44. Penurunan ke 32px dulu
           dibayar dengan pelepasan AAA; setelah label dipendekkan ("Unggah" /
           "Kamera", grup 120.61px), tinggi hampir gratis: min-height tidak
           menyentuh lebar sama sekali (diukur: 132.08px sebelum dan sesudah).
           Kenaikan 120.61 -> 132.08 murni dari padding 7 -> 8px, bukan tinggi.
           Jangan diturunkan lagi tanpa keputusan produk baru. */
        min-height: 44px;
        /* Hug, bukan selebar kolom. Dengan `width: 100%`, dua label pendek
           mengisi dua segmen 209px: teks 13px di pill 209x46 menyisakan slack
           92px, dan itu yang terlihat tidak proporsional. `fit-content` membuat
           pill selebar isinya (terukur 196.6px di 1440px), `max-width: 100%`
           menjaganya tidak melewati kolom di layar sempit. */
        width: fit-content;
        max-width: 100%;
    }
    /* Rantai container tetap diregangkan (bukan `justify-content: center`)
       supaya pill duduk rata kiri seperti kontrol lain di kolom ini. Lebar
       pill sendiri ditentukan `width: fit-content` di atas, jadi stretch di
       sini tidak memaksa segmen melebar lagi: segmen kini seukuran labelnya
       (`flex: 0 1 auto`), sehingga pembagian rata yang dulu memotong "Unggah
       Berkas" (grup 250.8px -> segmen 124.4px -> kotak teks 92px) tidak
       terjadi. Scope ini berisi tepat satu elemen, yaitu radio upload
       (diverifikasi di DOM), jadi stretch aman. */
    .st-key-upload_mode_seg,
    .st-key-upload_mode_seg > div[data-testid="stElementContainer"] {
        align-items: stretch;
        align-self: stretch;
        width: 100%;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] {
        /* 0 1 auto: basis = lebar isi label, jadi "Unggah" dan "Kamera" dapat
           porsi sesuai panjangnya (terukur 65.64 / 64.44px pada 13px), bukan
           dibagi rata. `1 1 0` dilarang kembali: itu sumber pill gemuk yang
           dilaporkan user. */
        flex: 0 1 auto;
        min-width: 0;
        min-height: 44px;
        margin: 0;
        padding: 0;
        border: none;
        background: transparent;
        border-radius: 0;
        display: flex;
        align-items: stretch;
        text-align: center;
        position: relative;
        cursor: pointer;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] > div:first-child {
        display: none;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] > div:last-child {
        flex: 0 0 auto;
        min-width: 0;
        align-self: stretch;
        display: flex;
        align-items: center;
        justify-content: center;
        /* 8px horizontal, 0 vertikal: tinggi dipegang `min-height: 44px` di
           label, jadi padding vertikal hanya menambah tinggi tanpa menambah
           area ketuk. 8px = jarak tepi-ke-teks yang memberi napas pada teks
           13px (1px border grup + 8px). Kotak teks "Unggah" 13px = 49.64px,
           "Kamera" = 48.44px; grup dua label terukur 132.08px (2x8 padding +
           2px border grup ikut terhitung). Invarian: segmen - kotak teks = 16. */
        padding: 0 8px;
        margin: 0;
        font-family: var(--font-sans);
        /* 13px wajib di sini DAN di rule <p> di bawah. Rule <p> milik Streamlit
           (computed 16px) mengalahkan font-size warisan dari div ini, jadi nilai
           di baris ini saja tidak pernah sampai ke teks yang terlihat. */
        font-size: 0.8125rem;
        font-weight: 500;
        letter-spacing: 0.1px;
        line-height: 1.25;
        color: #1E293B;
        white-space: nowrap;
        border-radius: 0;
        transition: background-color 0.18s cubic-bezier(0.16, 1, 0.3, 1),
                    color 0.18s cubic-bezier(0.16, 1, 0.3, 1);
    }
    /* Degradasi label panjang: `text-overflow` di flex container TIDAK dirender
       Chromium (teks jadi anonymous flex item -> properti mati senyap). Yang
       mengellipsis adalah anak block-nya, yaitu <p> di dalam
       div[data-testid="stMarkdownContainer"]; wrapper itu butuh min-width:0
       supaya boleh menyusut lebih kecil dari kontennya. */
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] > div:last-child > div[data-testid="stMarkdownContainer"] {
        min-width: 0;
        max-width: 100%;
        overflow: hidden;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] > div:last-child p {
        margin: 0;
        max-width: 100%;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        /* Tiga properti tipografi WAJIB diulang di sini, bukan satu: `<p>`
           membawa style Streamlit sendiri (fs 16px, fw 400, family "Source
           Sans") sehingga warisan dari div induk tidak sampai ke teks yang
           terlihat. Cukup `font-size` saja menghasilkan teks 13px ber-weight
           400 ber-font Source Sans di dalam pill -- terukur di DOM.
           - `font-family: var(--font-sans)` bukan `inherit`: induk terdekat
             (`div[data-testid="stMarkdownContainer"]`) diberi Streamlit
             "Source Sans", jadi `inherit` mengembalikan font yang salah.
           - `font-weight: inherit` (bukan 500/600 literal): memberi 600 di
             segmen aktif dan 500 di pasif tanpa rule duplikat, mengikuti
             `:checked ~ div`. */
        font-family: var(--font-sans);
        font-weight: inherit;
        font-size: 0.8125rem;
        line-height: 1.25;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"]:hover > div:last-child {
        /* M3 hover: 8% on-surface overlay on the unselected segment */
        background: rgba(30, 41, 59, 0.08);
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] input[type="radio"]:checked ~ div {
        /* M3 selected: primary container fill + on-primary label */
        background: #7047EB !important;
        color: #FFFFFF !important;
        font-weight: 600;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"]:active > div:last-child {
        /* M3 pressed: 12% on-surface; selected segment keeps its !important fill */
        background: rgba(30, 41, 59, 0.12);
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] input[type="radio"] {
        /* sr-only: keep native radio in tab order (WCAG 2.1.1 Keyboard) */
        opacity: 0;
        position: absolute;
        width: 1px;
        height: 1px;
        margin: 0;
        padding: 0;
        pointer-events: none;
        border: 0;
    }
    :is(.st-key-upload_mode_seg, .st-key-backbone_seg) div[data-testid="stRadio"] label[data-baseweb="radio"] input[type="radio"]:focus-visible ~ div {
        /* focus ring on the pill; sibling combinator, no :has() dependency.
           Inset (-3px) because the container has overflow:hidden and would clip
           an outward ring. */
        /* #0F172A dipilih, bukan secondary #4E36E2: ring harus kontras di dua
           state. #0F172A: 17.85:1 di atas putih, 3.22:1 di atas primary #7047EB.
           #4E36E2 hanya 1.28:1 di atas primary -> ring tak terlihat saat segmen
           terpilih yang fokus. */
        outline: 3px solid #0F172A;
        outline-offset: -3px;
        border-radius: 0;
    }

    /* Lebar sempit: tidak ada lagi override padding. Dulu di <=360px padding
       dirapatkan ke 10px karena `width: 100%` memaksa segmen 209px dan kotak
       teks "Unggah Berkas" cuma 103px (slack 1.3px). Dengan pill hug 132.08px
       dan label "Unggah"/"Kamera" (49.64 / 48.44px), 320px (acuan WCAG 1.4.10)
       menyisakan ruang berlebih, jadi blok @media itu dihapus -- bukan
       dilonggarkan. */

    /* Metric Cards - Multi-layered Depth & Compact Density */
    div[data-testid="stMetric"] {
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 12px;
        padding: 12px 14px;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03);
        transition: transform 0.2s cubic-bezier(0.16, 1, 0.3, 1), box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1);
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-2px);
        box-shadow: 0 4px 14px -2px rgba(15, 23, 42, 0.08), 0 2px 6px -1px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetricLabel"] {
        font-family: var(--font-sans) !important;
        font-size: 0.75rem !important;
        font-weight: 700 !important;
        text-transform: uppercase;
        letter-spacing: 0.06em;
        color: #64748B !important;
        margin-bottom: 2px !important;
    }
    div[data-testid="stMetricValue"] {
        font-family: var(--font-mono) !important;
        font-size: 1.35rem !important;
        font-weight: 700 !important;
        letter-spacing: -0.02em;
        color: var(--text-primary) !important;
    }

    /* Modern Dropzone Compact */
    section[data-testid="stFileUploaderDropzone"] {
        background-color: #FFFFFF !important;
        border: 1px dashed #CBD5E1 !important;
        border-radius: 12px !important;
        padding: 16px !important;
        transition: all 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.02) !important;
    }
    section[data-testid="stFileUploaderDropzone"]:hover {
        border-color: #7047EB !important;
        background-color: #F8F7FF !important;
        box-shadow: 0 0 0 3px rgba(112, 71, 235, 0.10), 0 4px 12px rgba(112, 71, 235, 0.06) !important;
    }
    /* Glyph dropzone: Streamlit menaruh warna di span pembawa (emotion-cache),
       jadi `fill: currentColor` pada svg mewarisi dari span itu. Target `svg`;
       `section` telanjang sudah rgb(15,23,42) dan akan mengecat teks instruksi. */
    section[data-testid="stFileUploaderDropzone"] svg {
        color: #475569;
    }

    /* Image Preview Frame Polish */
    div[data-testid="stImage"] img {
        border-radius: 12px !important;
        border: 1px solid #E2E8F0 !important;
        box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03) !important;
        transition: box-shadow 0.2s cubic-bezier(0.16, 1, 0.3, 1) !important;
    }
    div[data-testid="stImage"] img:hover {
        box-shadow: 0 4px 14px -2px rgba(15, 23, 42, 0.08) !important;
    }

    /* Monospace formatting */
    code, pre {
        font-family: var(--font-mono) !important;
    }

    /* Table & Chart Container */
    .stAltairChart {
        background-color: transparent !important;
    }
    hr {
        margin: 16px 0 !important;
        border: none !important;
        border-top: 1px solid #E2E8F0 !important;
    }

    /* KPI Split Card & Popover Dropdown Badge (Matching Card Icon Badge, Bottom-Right Aligned) */
    div[data-testid="stColumn"]:nth-child(2),
    div[data-testid="column"]:nth-child(2) {
        position: relative !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"],
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] {
        position: absolute !important;
        bottom: 12px !important;
        top: auto !important;
        right: 15px !important;
        z-index: 5 !important;
        width: 24px !important;
        height: 24px !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] .stTooltipHoverTarget,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] .stTooltipHoverTarget {
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        width: 24px !important;
        height: 24px !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button {
        border: none !important;
        background: #F5F3FF !important;
        border-radius: 6px !important;
        box-shadow: 0 1px 2px rgba(112, 71, 235, 0.08) !important;
        outline: none !important;
        padding: 0px !important;
        margin: 0px !important;
        width: 24px !important;
        min-width: 24px !important;
        max-width: 24px !important;
        height: 24px !important;
        min-height: 24px !important;
        max-height: 24px !important;
        display: flex !important;
        align-items: center !important;
        justify-content: center !important;
        cursor: pointer !important;
        transition: transform 0.15s ease-in-out, background 0.15s ease-in-out !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button:hover,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button:hover {
        background: #EDE9FE !important;
        border-radius: 6px !important;
        border: none !important;
        box-shadow: 0 2px 4px rgba(112, 71, 235, 0.16) !important;
        transform: scale(1.05) !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button:active,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button:active,
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button:focus,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button:focus {
        border: none !important;
        box-shadow: 0 0 0 2px rgba(112, 71, 235, 0.25) !important;
        outline: none !important;
    }
    /* Visually-hidden (NOT display:none) so the button keeps an accessible name (WCAG 4.1.2) */
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button > div,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button > div {
        position: absolute !important;
        width: 1px !important;
        height: 1px !important;
        padding: 0 !important;
        margin: -1px !important;
        overflow: hidden !important;
        clip: rect(0 0 0 0) !important;
        clip-path: inset(50%) !important;
        white-space: nowrap !important;
        border: 0 !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button svg,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button svg {
        display: none !important;
    }
    div[data-testid="stColumn"]:nth-child(2) div[data-testid="stPopover"] button::after,
    div[data-testid="column"]:nth-child(2) div[data-testid="stPopover"] button::after {
        content: "" !important;
        display: block !important;
        flex: 0 0 15px !important;
        width: 15px !important;
        height: 15px !important;
        background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='%237047EB' stroke-width='2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpolyline points='5 7 12 14 19 7'%3E%3C/polyline%3E%3Cpolyline points='5 13 12 20 19 13'%3E%3C/polyline%3E%3C/svg%3E") !important;
        background-size: 15px 15px !important;
        background-repeat: no-repeat !important;
        background-position: center !important;
    }
    /* --- §20 KPI row spacing gate --- */
    /* Streamlit bawa margin-bottom: -16px pada stMarkdownContainer; kartu
       meluber 16px keluar kolom sehingga gap visual mobile jadi 0. Netralkan
       hanya pada baris yang memuat kartu bergradien 115deg (ARCHITECTURE.md §20.4). */
    /* CATATAN: _clean_html() membuang newline per baris tanpa spasi pengganti.
       Selektor turunan WAJIB satu baris, kalau dipecah dua baris combinator
       descendant hilang dan aturan tidak pernah cocok (bug §20.4 putaran 1). */
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stMarkdownContainer"] {
        margin-bottom: 0 !important;
    }
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stVerticalBlock"] {
        gap: 0 !important;
    }
    /* Kolom 2 punya stLayoutWrapper popover ber-tinggi 0; tanpa gap:0 kolom
       jadi 120px (104 + gap 16) sehingga jarak kartu 2 -> 3 terbaca 32px. */
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stLayoutWrapper"] {
        height: 0 !important;
        min-height: 0 !important;
        margin: 0 !important;
        padding: 0 !important;
    }
    div[style*="linear-gradient(115deg"] {
        box-sizing: border-box !important;
        height: 100% !important;
        min-height: 104px !important;
    }
    /* Dilarang white-space: nowrap pada headline kartu (§20.3) */
    /* §20.2 poin 2: tinggi seragam dalam satu baris. Di 768/820 kartu 2 wrap
       jadi 119.5px sementara kartu lain 104px. height:100% pada kartu saja tidak
       cukup: rantai stColumn > stVerticalBlock > stElementContainer >
       stMarkdown > stMarkdownContainer semuanya harus ikut, kalau tidak
       tinggi berhenti di parent auto. Dibuktikan lewat injeksi DOM (8 lebar). */
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"],
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stElementContainer"],
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stMarkdown"],
    div[data-testid="stHorizontalBlock"]:has(div[style*="linear-gradient(115deg"]) div[data-testid="stMarkdownContainer"] {
        height: 100% !important;
    }
    div[style*="linear-gradient(115deg"] div[style*="font-weight: 800"] {
        white-space: normal !important;
        overflow-wrap: anywhere !important;
    }

    /* Horizontal clip on the scroll container is a safety net only: the footer
       is a `width: 100%` card, so nothing is meant to overflow. Measured, not
       assumed: `overflow-y: auto` on the next line demotes `clip` to `hidden`
       (a `clip` axis paired with a non-`visible`/`clip` axis computes as
       `hidden`), so `stMain` IS a horizontal scroll container — no visible
       scrollbar, but scrubbable via JS, keyboard and focus (`scrollLeft = 240`
       on a 3000px probe at 1440). The role here is discard-without-visible-
       scrollbar, not "zero role". Two-axis `overflow: clip` = backlog A8. */
    section[data-testid="stMain"] {
        overflow-x: clip !important;
        overflow-y: auto !important;
    }
    </style>
    """
    st.markdown(_clean_html(css), unsafe_allow_html=True)


def render_header() -> None:
    """Render branded dashboard header with aligned identity and workspace context."""
    header_html = f"""
    <div style="background:linear-gradient(135deg,#FFFFFF 0%,#F8FAFC 100%);border:1px solid #E2E8F0;border-radius:14px;padding:20px clamp(12px,4vw,24px);margin-bottom:14px;box-shadow:0 1px 3px rgba(15,23,42,.03),0 6px 18px -8px rgba(15,23,42,.12);position:relative;overflow:hidden;box-sizing:border-box;min-width:0;">
      <div style="position:absolute;top:0;left:0;right:0;height:3px;background:linear-gradient(90deg, #00D2B4 0%, #7047EB 33%, #FF3D60 66%, #FFA048 100%);"></div>
      <div class="brand-identity-row" style="display:flex;align-items:center;gap:12px;flex-wrap:nowrap;min-width:0;">
        <div style="width:46px;height:46px;flex:0 0 46px;display:flex;align-items:center;justify-content:center;filter:drop-shadow(0 3px 8px rgba(112,71,235,.25));">
          {SVG_ICONS["logo"]}
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:nowrap;min-width:0;min-height:46px;">
          <h1 class="brand-title" style="white-space:nowrap;margin:0;font-size:1.625rem;line-height:1.2;font-weight:700;color:#0F172A;letter-spacing:-.03em;">Arabica Vision AI</h1>
          <span class="brand-version" style="white-space:nowrap;background:rgba(112, 71, 235, 0.08);color:#5B32D9;font-size:.75rem;font-weight:700;padding:3px 7px;border-radius:9999px;border:1px solid rgba(112, 71, 235, 0.25);font-family:'JetBrains Mono',monospace;">v2.5 • Studio</span>
        </div>
      </div>
      <p style="display:flex;align-items:center;gap:6px;margin:8px 0 0 58px;font-size:.75rem;line-height:1.3;color:#475569;font-weight:700;"><span aria-hidden="true" style="width:15px;height:15px;display:inline-flex;flex:0 0 15px;align-items:center;justify-content:center;color:#7047EB;">{SVG_ICONS["coffee"]}</span><span>Studio Unggah Inspeksi Citra</span></p>
      <p style="margin:4px 0 0 58px;font-size:.875rem;line-height:1.4;color:#64748B;font-weight:500;">Analisis mutu biji kopi Arabika dengan evaluasi CNN–SVM</p>
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin:16px 0 0;padding-top:13px;border-top:1px solid #F1F5F9;">
        <span style="font-size:.75rem;color:#64748B;line-height:1.5;">Alur analisis: unggah citra · periksa metadata · tinjau hasil klasifikasi</span>
      </div>
    </div>
    """
    st.markdown(_clean_html(header_html), unsafe_allow_html=True)


def render_sidebar() -> str:
    """Render sidebar with mode selection and technical references in modern inspector aesthetic."""
    with st.sidebar:
        title_html = f"""
        <div style="display: flex; align-items: center; gap: 8px; margin-bottom: 12px;">
            <div style="
                width: 28px;
                height: 28px;
                border-radius: 8px;
                background: linear-gradient(135deg, #4E36E2 0%, #7047EB 100%);
                color: #FFFFFF;
                display: flex;
                align-items: center;
                justify-content: center;
            ">
                {SVG_ICONS["sparkle"]}
            </div>
            <div>
                <h3 style="margin: 0; font-size: 0.9375rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em;">
                    Inspector Studio
                </h3>
                <span style="font-size: 0.75rem; color: #64748B; font-weight: 500;">
                    Kontrol Evaluasi Inferensi
                </span>
            </div>
        </div>
        """
        st.markdown(_clean_html(title_html), unsafe_allow_html=True)

        model_mode = st.radio(
            "Pilih Mode Evaluasi:",
            options=[
                "Perbandingan Semua Model (3 Model)",
                "MobileNetV3-Small (Cepat & Ringan)",
                "ShuffleNetV2 (Optimal Mobile)",
                "EfficientNet-B0 (Representasi Tinggi)",
            ],
            index=0,
            help="Mode perbandingan mengeksekusi 3 model secara serentak untuk mengukur konsensus prediksi dan latensi.",
        )

        st.markdown("---")
        spec_badge = f"""
        <div style="
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            padding: 12px;
            border-radius: 12px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.02);
        ">
            <span style="font-size: 0.75rem; color: #64748B; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; display: flex; align-items: center; gap: 5px; margin-bottom: 6px;">
                {SVG_ICONS["database"]} Dataset USK-Coffee
            </span>
            <div style="font-size: 0.8125rem; font-weight: 700; color: #0F172A; margin-bottom: 2px;">
                Arabika Gayo & Aceh
            </div>
            <div style="font-size: 0.75rem; color: #64748B; line-height: 1.35;">
                Defect • Longberry • Peaberry • Premium
            </div>
        </div>
        """
        st.markdown(_clean_html(spec_badge), unsafe_allow_html=True)

    return model_mode


def render_footer() -> None:
    """Render the product footer as a plain band sized to the content column.

    No surface (ARCHITECTURE.md §21b): the wrapper paints no `background`, no
    `box-shadow`, no `border-radius` and no side borders. The ancestor chain up
    to `HTML` is transparent, so ink lands on `#F8FAFC` — the page surface,
    recorded as the `color.footer.anchor-surface` token instead of being guessed
    inside the test.

    Geometry: the band is `width: 100%` inside the centered `.block-container`,
    with no viewport-unit offset at all, so nothing can miss the container when
    the sidebar opens, the page zooms, or a classic scrollbar appears. The
    `overflow-x: clip` rule on `stMain` stays as a safety net, not as the thing
    holding the band together.

    Ink is measured against `#F8FAFC`, not assumed: `#0F172A` primary 17.06:1,
    `#475569` secondary 7.24:1 — both clear the repo floor of 4.8 (§19.3).
    `#64748B` is banned even though it passes AA (4.55:1, margin 0.05); it drops
    to 4.34:1 the moment the surface tints to `#F1F5F9`. The divider is a single
    `border-top` on the wrapper, never a markdown rule: `st.markdown("---")`
    renders as its own container, which is how a grey line escaped the band.
    """
    footer_html = f"""
    <div style="width: 100%;box-sizing: border-box;border-top: 1px solid #E2E8F0;margin: 16px 0 0 0;padding: 16px clamp(12px, 4vw, 24px) 16px clamp(12px, 4vw, 24px);text-align: center;color: #475569;font-size: 0.8125rem;display: flex;flex-direction: column;gap: 6px;align-items: center;">
        <div style="display: flex;align-items: center;justify-content: center;flex-wrap: wrap;gap: 8px;font-weight: 700;color: #0F172A;">
            <div style="width: 20px;height: 20px;flex-shrink: 0;display: inline-flex;align-items: center;justify-content: center;">{SVG_ICONS["logo"]}</div>
            <span style="color: #0F172A;">Arabica Vision AI Studio</span>
            <span style="color: #475569;">•</span>
            <span style="font-weight: 500;color: #475569;">Multi-Backbone Transfer Learning Engine</span>
        </div>
        <span style="font-size: 0.75rem;color: #475569;font-family: 'JetBrains Mono', monospace;">PyTorch 2.0 • Scikit-Learn • Streamlit • Altair Graphics • Zero Memory Leak</span>
    </div>
    """
    st.markdown(_clean_html(footer_html), unsafe_allow_html=True)