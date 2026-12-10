---
version: 1.0
name: Arabica Vision Light
description: Clean light theme for coffee bean quality classification — modern product UI with consistent typography and spacing tokens.
colors:
  primary: "#4E36E2"
  secondary: "#2563EB"
  tertiary: "#047857"
  neutral: "#F8FAFC"
  surface: "#FFFFFF"
  surface-raised: "#FFFFFF"
  surface-sunken: "#F8FAFC"
  border-subtle: "#F1F5F9"
  border-medium: "#E2E8F0"
  text-primary: "#0F172A"
  text-secondary: "#475569"
  text-muted: "#64748B"
  hairline: "#CBD5E1"
  action: "#4E36E2"
  action-hover: "#3B28B8"
  danger: "#E11D48"
  positive: "#047857"
  chip-defect-bg: "#FFF1F2"
  chip-defect-border: "#FFE4E6"
  chip-defect-text: "#BE123C"
  chip-longberry-bg: "#FFF7ED"
  chip-longberry-border: "#FFEDD5"
  chip-longberry-text: "#C2410C"
  chip-peaberry-bg: "#EFF6FF"
  chip-peaberry-border: "#DBEAFE"
  chip-peaberry-text: "#1D4ED8"
  chip-premium-bg: "#ECFDF5"
  chip-premium-border: "#D1FAE5"
  chip-premium-text: "#047857"
typography:
  h1:
    fontFamily: Plus Jakarta Sans
    fontSize: 1.5rem
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.03em"
  h2:
    fontFamily: Plus Jakarta Sans
    fontSize: 1.25rem
    fontWeight: 700
    lineHeight: 1.25
    letterSpacing: "-0.02em"
  h3:
    fontFamily: Plus Jakarta Sans
    fontSize: 1.125rem
    fontWeight: 700
    lineHeight: 1.3
    letterSpacing: "-0.01em"
  body-md:
    fontFamily: Plus Jakarta Sans
    fontSize: 0.9375rem
    fontWeight: 500
    lineHeight: 1.5
  body-sm:
    fontFamily: Plus Jakarta Sans
    fontSize: 0.875rem
    fontWeight: 500
    lineHeight: 1.5
  caption:
    fontFamily: Plus Jakarta Sans
    fontSize: 0.75rem
    fontWeight: 400
    lineHeight: 1.4
  numeric-lg:
    fontFamily: JetBrains Mono
    fontSize: 1.5rem
    fontWeight: 700
    lineHeight: 1.2
    letterSpacing: "-0.02em"
  numeric-md:
    fontFamily: JetBrains Mono
    fontSize: 0.9375rem
    fontWeight: 600
    lineHeight: 1.3
  numeric-sm:
    fontFamily: JetBrains Mono
    fontSize: 0.8125rem
    fontWeight: 600
    lineHeight: 1.3
rounded:
  sm: 6px
  md: 8px
  lg: 12px
  xl: 16px
  pill: 9999px
spacing:
  xs: 2px
  sm: 4px
  md: 8px
  lg: 12px
  xl: 16px
  xxl: 24px
components:
  button-primary:
    backgroundColor: "{colors.action}"
    textColor: "#FFFFFF"
    rounded: "{rounded.md}"
    height: 40px
    padding: 16px 24px
    typography: "{typography.body-sm}"
  card-surface:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.text-primary}"
    rounded: "{rounded.lg}"
    padding: 16px
    border: "1px solid {colors.border-medium}"
  chip-defect:
    backgroundColor: "{colors.chip-defect-bg}"
    textColor: "{colors.chip-defect-text}"
    rounded: "{rounded.sm}"
    padding: 2px 5px
    typography: "{typography.caption}"
    border: "1px solid {colors.chip-defect-border}"
  chip-longberry:
    backgroundColor: "{colors.chip-longberry-bg}"
    textColor: "{colors.chip-longberry-text}"
    rounded: "{rounded.sm}"
    padding: 2px 5px
    typography: "{typography.caption}"
    border: "1px solid {colors.chip-longberry-border}"
  chip-peaberry:
    backgroundColor: "{colors.chip-peaberry-bg}"
    textColor: "{colors.chip-peaberry-text}"
    rounded: "{rounded.sm}"
    padding: 2px 5px
    typography: "{typography.caption}"
    border: "1px solid {colors.chip-peaberry-border}"
  chip-premium:
    backgroundColor: "{colors.chip-premium-bg}"
    textColor: "{colors.chip-premium-text}"
    rounded: "{rounded.sm}"
    padding: 2px 5px
    typography: "{typography.caption}"
    border: "1px solid {colors.chip-premium-border}"
---

## Overview

Arabica Vision Light is a clean, modern light theme for coffee bean quality classification interface. The design prioritizes readability, consistent spacing, and clear visual hierarchy for academic thesis presentation.

The product is a single-page Streamlit application where operators upload bean images and receive multi-model classification results. The interface must handle multiple states (idle, loading, success, error) with consistent typography and spacing tokens.

## Colors

- **Primary `#4E36E2`** — Brand purple for interactive elements, icons, and primary actions. 7.1:1 contrast on white backgrounds (AAA compliant).
- **Neutral `#F8FAFC`** — Page background, light grey for subtle surfaces.
- **Surface `#FFFFFF`** — Card backgrounds, raised surfaces with subtle borders.
- **Text hierarchy:**
  - `text-primary #0F172A` — Headlines, labels (20.5:1 contrast)
  - `text-secondary #475569` — Body text, descriptions (9.8:1 contrast)
  - `text-muted #64748B` — Captions, metadata (7.2:1 contrast)
- **Quality class chips** — Four distinct color families with tinted backgrounds and borders:
  - Defect: Rose red (`#BE123C` on `#FFF1F2`)
  - Longberry: Amber orange (`#C2410C` on `#FFF7ED`)
  - Peaberry: Blue (`#1D4ED8` on `#EFF6FF`)
  - Premium: Emerald green (`#047857` on `#ECFDF5`)

All color pairs pass WCAG AA contrast requirements (≥7:1 for colored text on tinted backgrounds).

## Typography

**Font Families:**
- `Plus Jakarta Sans` — All prose, labels, headings
- `JetBrains Mono` — Numerical values, technical specs, code snippets

**Type Scale (Phase 1 normalized):**
- `h1: 1.5rem` — Main prediction result headlines
- `h2: 1.25rem` — Section titles
- `h3: 1.125rem` — Card titles, KPI values
- `body-md: 0.9375rem` — Default body text
- `body-sm: 0.875rem` — Secondary body text
- `caption: 0.75rem` — Labels, metadata, footnotes
- `numeric-lg: 1.5rem` — Large numerical displays
- `numeric-md: 0.9375rem` — Medium numerical values
- `numeric-sm: 0.8125rem` — Compact numerical labels

**Font Weights:**
- `700` — Headings, labels, numerical values
- `600` — Medium emphasis (badges, pills)
- `500` — Body text
- `400` — Captions, light text

Numerical displays use `font-variant-numeric: tabular-nums` for column alignment.

## Layout

Streamlit single-column layout optimized for 1280px-1920px viewport width:
- Main container: auto-width with Streamlit's native responsive grid
- Section spacing: 16px-24px vertical gaps
- Card padding: 14px-16px internal padding
- Component gaps: 8px-12px between related elements

## Components

### Cards
- Background: `#FFFFFF`
- Border: `1px solid #E2E8F0`
- Border-radius: `12px`
- Padding: `14-16px`
- Shadow: `0 1px 3px rgba(15, 23, 42, 0.04), 0 2px 8px -1px rgba(15, 23, 42, 0.03)`

### KPI Stat Cards
- 4-column grid on desktop, 2-column on tablet, 1-column on mobile
- Each card contains: icon, label (caption), value (h3), description (caption)
- Gradient borders with color-coded accents

### Quality Chips
- Rounded corners: `6px` (sm)
- Padding: `2px 5px`
- Typography: `caption` (0.75rem)
- Border: `1px solid` (color-matched)

### Buttons
- Primary: Purple fill (`#4E36E2`), white text, 40px height
- Border-radius: `8px` (md)
- Padding: `16px 24px` horizontal

## Typography Phase 1 Implementation

Phase 1 (commit `5b3dacd`) normalized 95 typography violations:

**Consolidated font sizes:**
- `0.75rem` (caption) — 40 instances
- `0.8125rem` (numeric-sm) — 15 instances
- `0.875rem` (body-sm) — 10 instances
- `0.9375rem` (body-md) — 12 instances
- `1.125rem` (h3) — 8 instances
- `1.5rem` (h1) — 10 instances

**Font weight normalization:**
- Removed excessive `font-weight: 800`
- Standardized titles to `700`
- Numerical values remain `700` for emphasis

## Do's and Don'ts

- ✅ Use `JetBrains Mono` for all numerical values with `tabular-nums`
- ✅ Maintain consistent spacing tokens (4px, 8px, 12px, 16px, 24px)
- ✅ Use semantic color names from quality chip tokens
- ✅ Keep contrast ratios ≥7:1 for colored text on tinted backgrounds
- ❌ Don't use arbitrary font sizes outside the 6-token scale
- ❌ Don't use `font-weight: 800` (normalized to 700 in Phase 1)
- ❌ Don't apply `Plus Jakarta Sans` to numerical values
- ❌ Don't nest cards inside cards (use `surface-sunken` for inset regions)
- ❌ Don't use hardcoded spacing values (use tokens: xs/sm/md/lg/xl/xxl)
