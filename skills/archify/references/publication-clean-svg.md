# Publication-Grade Clean SVG Export (Typst / LaTeX / Word)

This workflow converts finalized Archify v3.3+ standalone HTML diagrams into self-contained, static, publication-grade `.clean.svg` assets suitable for Typst (`resvg`), LaTeX, Inkscape, and Word.

## 1. Architecture (v3.3+ Zero-Browser Pipeline)

Unlike legacy v2.18 post-processing (which launched headless Chrome and applied brittle coordinate/font overrides that could break complex layouts), `scripts/export-clean-svg.mjs` builds directly on upstream `renderers/shared/svg-bake.mjs`:

1. **Extract & Bake**: Calls `extractCanonicalSvg()` and `bakeSvg()` to extract the canonical diagram SVG, embed `JetBrains Mono` font faces, expand every CSS custom property (`var(--...)`) and `color-mix()` expression into static values, hide classic background dots, and preserve `<metadata id="archify-software-notices">`.
2. **Adaptive Print-Typography Scaling (Default On; `--raw-sizes` to Opt Out)**:
   - On wide canvases (`viewBox width > 520px`, smoothly reaching full scale at `>= 1000px`), automatically boosts typography for A4 print legibility without distorting narrow diagrams (`<= 520px`):
     - Node titles up to `17.5px` (`700`), sublabels up to `13.5px` (`600`), bottom tags up to `12.0px` (`650`);
     - Boundary / segment headers up to `16.5px` / `14.5px` (`800` / `750`) with inline-styled warm/blue frosted translucent badges;
     - Workflow phase chips / lane titles up to `13.0px` / `15.0px`;
     - Edge relationship pills up to `13.5px` (`9.5px` on tight workflow edges) with viewBox clamping and inline-styled translucent semantic pills;
     - Legend heading up to `15.5px` and legend items up to `12.5px` with automatic per-row collision-free horizontal reflow.
   - **Width-budgeted & sigil-safe**: Every line's font size is strictly capped by `availableCardWidth / measuredTextEmWidth` and vertical card height so text never overflows card borders; top-left `.semantic-sigil` icons are selectively stripped only on cards where widened titles would touch the icon.
3. **Non-Destructive Cleanup**:
   - Prioritizes CJK fonts (`PingFang SC`, `Noto Sans CJK SC`, `Hiragino Sans GB`, `Microsoft YaHei`) directly after `JetBrains Mono`.
   - Removes the unused trailing `svg[data-theme="..."] { --... }` block for strict `resvg`/Inkscape/Word compatibility.
   - Strips viewer-only interaction attributes (`tabindex`, `role="button"`, `aria-pressed`) and optionally drops the canvas background `<rect>` with `--transparent-bg`.

## 2. CLI Usage

```bash
# Single file (defaults to <input>.clean.svg, light theme, adaptive print typography)
node <skill-dir>/scripts/export-clean-svg.mjs diagram.html diagram.clean.svg light

# Transparent background for white Typst/Word A4 pages
node <skill-dir>/scripts/export-clean-svg.mjs diagram.html diagram.clean.svg light --transparent-bg

# Keep original viewer font sizes without adaptive print boost
node <skill-dir>/scripts/export-clean-svg.mjs diagram.html diagram-raw.clean.svg light --raw-sizes

# Explicit preset override (classic | signal-flow | blueprint | editorial)
node <skill-dir>/scripts/export-clean-svg.mjs diagram.html diagram.clean.svg light --preset classic

# Batch export all docs/figures/*.html in current working directory
node <skill-dir>/scripts/export-clean-svg.mjs
```

## 3. Typst Integration

```typst
#figure(
  image("figures/arch_overview.clean.svg", width: 100%),
  caption: [系统总体架构与核心数据流向图],
) <fig-arch-overview>
```

For wide diagrams (such as multi-column sequences or dense architectures), target `1.4:1–1.8:1` aspect ratio with `width <= 1240px` so text stays comfortably legible at A4 print scale.
