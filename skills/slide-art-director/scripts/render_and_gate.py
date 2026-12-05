#!/usr/bin/env python3
"""
HTML+SVG 视觉渲染与四重质量门禁脚本 (slide-art-director)

注意：必须使用系统 python3 执行（严禁 `uv run --with playwright`），
以确保 Playwright 与本机已缓存的 Chromium 内核版本匹配。
"""

import argparse
import asyncio
import json
import math
import re
from pathlib import Path
from playwright.async_api import async_playwright


# 不在脚本层堆砌特定项目的正则黑名单（易诱发模型绕词造词或误伤）；
# 生造缩略词、歧义与非正式语态统一由 --dump-copy 导出全册纯文本后交由主流程做语义级「人话通读」把关。
def check_copy_warnings(hanzi_count: int, warn_hanzi: int) -> list[dict]:
    warnings: list[dict] = []
    if warn_hanzi > 0 and hanzi_count > warn_hanzi:
        warnings.append(
            {
                "type": "hanzi_density",
                "term": f"{hanzi_count}字",
                "advice": f"全页汉字 {hanzi_count} > {warn_hanzi}，建议删减次要信息并下沉至讲者备注",
            }
        )
    return warnings


EVAL_SCRIPT = """([selector, minFont, minBodyFont]) => {
    const root = document.querySelector(selector);
    if (!root) {
        return { error: `Selector not found: ${selector}` };
    }
    const rect = root.getBoundingClientRect();
    const rootOx = root.scrollWidth - root.clientWidth;
    const rootOy = root.scrollHeight - root.clientHeight;
    const badOverflows = [];
    const smallFonts = [];
    const smallBodyFonts = [];

    const walker = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT);
    let node = walker.currentNode;
    while (node) {
        const st = window.getComputedStyle(node);
        if (st.display !== 'none' && st.visibility !== 'hidden') {
            const hasDirectText = Array.from(node.childNodes).some(
                c => c.nodeType === Node.TEXT_NODE && c.textContent.trim().length > 0
            );
            if (hasDirectText && !node.closest('svg')) {
                const fs = parseFloat(st.fontSize);
                const trimmed = node.textContent.trim();
                if (fs < minFont) {
                    smallFonts.push({
                        tag: node.tagName.toLowerCase(),
                        fs,
                        text: trimmed.slice(0, 30)
                    });
                }
                if (
                    minBodyFont > 0 &&
                    trimmed.length >= 18 &&
                    !node.closest('table, .header, .footer-bar, .badge, .rail-step, .chapter-pill, .page-num, [data-allow-compact]') &&
                    fs < minBodyFont
                ) {
                    smallBodyFonts.push({
                        tag: node.tagName.toLowerCase(),
                        fs,
                        cls: String(node.className || ''),
                        text: trimmed.slice(0, 30)
                    });
                }
            }
            if (!node.closest('svg')) {
                if (node.clientHeight > 10 && node.scrollHeight > node.clientHeight + 2) {
                    badOverflows.push({
                        type: 'vertical',
                        cls: String(node.className || ''),
                        diff: node.scrollHeight - node.clientHeight,
                        text: (node.innerText || '').trim().slice(0, 30)
                    });
                }
                if (node.clientWidth > 10 && node.scrollWidth > node.clientWidth + 2) {
                    badOverflows.push({
                        type: 'horizontal',
                        cls: String(node.className || ''),
                        diff: node.scrollWidth - node.clientWidth,
                        text: (node.innerText || '').trim().slice(0, 30)
                    });
                }
            }
        }
        node = walker.nextNode();
    }

    const svgs = Array.from(root.querySelectorAll('svg')).filter(s => {
        const r = s.getBoundingClientRect();
        return r.width > 5 && r.height > 5;
    });
    const text = root.innerText || '';
    const hanziCount = (text.match(/[\\u4e00-\\u9fff]/g) || []).length;
    const textParts = [];
    const tw = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let tn = tw.nextNode();
    while (tn) {
        const pTag = tn.parentElement ? tn.parentElement.tagName.toLowerCase() : '';
        if (pTag !== 'style' && pTag !== 'script') {
            const s = tn.textContent.trim();
            if (s) textParts.push(s);
        }
        tn = tw.nextNode();
    }
    const allText = textParts.join('\\n');
    const dataW = root.dataset && root.dataset.width ? parseFloat(root.dataset.width) : null;
    const dataH = root.dataset && root.dataset.height ? parseFloat(root.dataset.height) : null;
    const dataDensity = (root.dataset && root.dataset.density) ? root.dataset.density.trim().toLowerCase() : '';
    const dataMaxHanzi = (root.dataset && root.dataset.maxHanzi) ? parseInt(root.dataset.maxHanzi, 10) : null;

    return {
        width: Math.round(rect.width * 10) / 10,
        height: Math.round(rect.height * 10) / 10,
        dataWidth: dataW,
        dataHeight: dataH,
        dataDensity,
        dataMaxHanzi,
        rootOx,
        rootOy,
        badOverflows,
        smallFonts,
        smallBodyFonts,
        svgCount: svgs.length,
        hanziCount,
        allText
    };
}"""


def _load_label_font(size: int = 16):
    from PIL import ImageFont

    candidates = [
        "/System/Library/Fonts/PingFang.ttc",
        "/System/Library/Fonts/STHeiti Medium.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path_str in candidates:
        if Path(path_str).exists():
            try:
                return ImageFont.truetype(path_str, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def build_contact_sheet(report_entries: list[dict], out_path: Path, cols: int = 4) -> None:
    try:
        from PIL import Image, ImageDraw
    except ImportError as exc:
        print(f"[CONTACT SHEET SKIPPED] Pillow unavailable: {exc}")
        return

    valid_entries = [e for e in report_entries if e.get("png") and Path(e["png"]).exists()]
    if not valid_entries:
        print("[CONTACT SHEET SKIPPED] No rendered PNGs available.")
        return

    grid_cols = max(1, min(cols, len(valid_entries)))
    grid_rows = math.ceil(len(valid_entries) / grid_cols)
    thumb_w = 640
    thumb_h = 360
    label_h = 30
    pad = 20
    margin = 24

    canvas_w = margin * 2 + grid_cols * thumb_w + (grid_cols - 1) * pad
    canvas_h = margin * 2 + grid_rows * (thumb_h + label_h) + (grid_rows - 1) * pad
    sheet = Image.new("RGB", (canvas_w, canvas_h), (15, 23, 42))
    draw = ImageDraw.Draw(sheet)
    font = _load_label_font(15)

    for idx, entry in enumerate(valid_entries, start=1):
        row = (idx - 1) // grid_cols
        col = (idx - 1) % grid_cols
        x0 = margin + col * (thumb_w + pad)
        y0 = margin + row * (thumb_h + label_h + pad)

        ok = bool(entry.get("ok"))
        hanzi = entry.get("hanziCount", 0)
        name = entry.get("file", f"slide_{idx:02d}.html")
        status_txt = "PASS" if ok else "FAIL"
        cap_color = (74, 222, 128) if ok else (248, 113, 113)
        draw.text((x0 + 2, y0 + 5), f"{idx:02d}  {name}  [{status_txt}]  {hanzi}字", fill=cap_color, font=font)

        img_y0 = y0 + label_h
        draw.rectangle([x0 - 1, img_y0 - 1, x0 + thumb_w, img_y0 + thumb_h], outline=(51, 65, 85), width=1)
        with Image.open(entry["png"]) as im:
            im_rgb = im.convert("RGB")
            ratio = min(thumb_w / im_rgb.width, thumb_h / im_rgb.height)
            new_w = max(1, int(round(im_rgb.width * ratio)))
            new_h = max(1, int(round(im_rgb.height * ratio)))
            resized = im_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
            paste_x = x0 + (thumb_w - new_w) // 2
            paste_y = img_y0 + (thumb_h - new_h) // 2
            sheet.paste(resized, (paste_x, paste_y))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path, format="PNG")
    print(f"[CONTACT SHEET] -> {out_path} ({canvas_w}x{canvas_h}, {grid_cols}x{grid_rows})")


def collect_html_files(src: Path) -> list[Path]:
    if src.is_file():
        if src.suffix.lower() != ".html":
            raise ValueError(f"Expected .html file, got: {src}")
        return [src]
    if src.is_dir():
        files = sorted(src.glob("*.html"))
        if not files:
            raise FileNotFoundError(f"No .html files found in directory: {src}")
        return files
    raise FileNotFoundError(f"Source path not found: {src}")


async def render_and_gate(args: argparse.Namespace) -> int:
    src_path = Path(args.src).resolve()
    out_dir = Path(args.out).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    html_files = collect_html_files(src_path)

    report = []
    copy_dump_lines: list[str] = []
    failures = 0

    init_vw = max(args.width + 120, 1440) if args.width > 0 else 1600
    init_vh = max(args.height + 120, 960) if args.height > 0 else 1080

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        page = await browser.new_page(
            viewport={"width": init_vw, "height": init_vh},
            device_scale_factor=args.scale,
        )
        cur_vw, cur_vh = init_vw, init_vh

        for hp in html_files:
            await page.goto(f"file://{hp}", wait_until="networkidle")
            await page.wait_for_timeout(150)

            metrics = await page.evaluate(EVAL_SCRIPT, [args.selector, args.min_font, args.min_body_font])
            if "error" in metrics:
                failures += 1
                print(f"[FAIL] {hp.name} | {metrics['error']}")
                report.append({"file": hp.name, "ok": False, **metrics})
                continue

            # 若自定义画布大于当前视口，动态放大视口并重测，避免截断或伪溢出
            target_w = args.width if args.width > 0 else (metrics.get("dataWidth") or metrics["width"])
            target_h = args.height if args.height > 0 else (metrics.get("dataHeight") or metrics["height"])
            need_vw = max(cur_vw, int(target_w) + 120)
            need_vh = max(cur_vh, int(target_h) + 120)
            if need_vw > cur_vw or need_vh > cur_vh:
                cur_vw, cur_vh = need_vw, need_vh
                await page.set_viewport_size({"width": cur_vw, "height": cur_vh})
                await page.wait_for_timeout(100)
                metrics = await page.evaluate(EVAL_SCRIPT, [args.selector, args.min_font, args.min_body_font])

            el = await page.query_selector(args.selector)
            if not el:
                failures += 1
                print(f"[FAIL] {hp.name} | Element disappeared: {args.selector}")
                report.append({"file": hp.name, "ok": False, "error": "Element missing on capture"})
                continue

            out_png = out_dir / f"{hp.stem}.png"
            await el.screenshot(path=str(out_png), omit_background=args.omit_background)

            exp_w = args.width if args.width > 0 else metrics.get("dataWidth")
            exp_h = args.height if args.height > 0 else metrics.get("dataHeight")
            w_ok = (metrics["width"] > 10) if not exp_w else (abs(metrics["width"] - exp_w) <= 1.5)
            h_ok = (metrics["height"] > 10) if not exp_h else (abs(metrics["height"] - exp_h) <= 1.5)
            if args.max_hanzi <= 0:
                effective_max_hanzi = 0
            else:
                cap_ceiling = max(args.max_hanzi, args.table_max_hanzi)
                effective_max_hanzi = cap_ceiling if metrics.get("dataDensity") == "table" else args.max_hanzi
                custom_cap = metrics.get("dataMaxHanzi")
                if isinstance(custom_cap, int) and custom_cap > 0:
                    effective_max_hanzi = min(custom_cap, cap_ceiling)
            hanzi_ok = (effective_max_hanzi <= 0) or (metrics["hanziCount"] <= effective_max_hanzi)
            body_font_ok = len(metrics.get("smallBodyFonts", [])) == 0
            all_text = metrics.pop("allText", "")
            flat_copy = " / ".join(s.strip() for s in all_text.splitlines() if s.strip())
            copy_dump_lines.append(f"=== {hp.name} ({metrics['hanziCount']} hanzi) ===\n{flat_copy}")
            copy_warnings = (
                []
                if args.no_check_copy
                else check_copy_warnings(metrics["hanziCount"], args.warn_hanzi)
            )
            copy_ok = True

            ok = (
                w_ok
                and h_ok
                and metrics["rootOx"] <= 2
                and metrics["rootOy"] <= 2
                and len(metrics["badOverflows"]) == 0
                and len(metrics["smallFonts"]) == 0
                and body_font_ok
                and metrics["svgCount"] >= args.min_svgs
                and hanzi_ok
                and copy_ok
            )
            if not ok:
                failures += 1

            status = "PASS" if ok else "FAIL"
            reasons = []
            if not w_ok:
                reasons.append(f"width={metrics['width']}!={exp_w}")
            if not h_ok:
                reasons.append(f"height={metrics['height']}!={exp_h}")
            if metrics["rootOx"] > 2 or metrics["rootOy"] > 2:
                reasons.append(f"root_overflow({metrics['rootOx']},{metrics['rootOy']})")
            if metrics["badOverflows"]:
                reasons.append(f"overflows={len(metrics['badOverflows'])}")
            if metrics["smallFonts"]:
                reasons.append(f"smallFonts={len(metrics['smallFonts'])}")
            if not body_font_ok:
                reasons.append(f"smallBodyFonts={len(metrics['smallBodyFonts'])}")
            if metrics["svgCount"] < args.min_svgs:
                reasons.append(f"svgs={metrics['svgCount']}<{args.min_svgs}")
            if not hanzi_ok:
                reasons.append(f"hanzi={metrics['hanziCount']}>{effective_max_hanzi}")
            reason_str = f" | reasons={','.join(reasons)}" if reasons else ""
            hanzi_str = (
                f"{metrics['hanziCount']}/{effective_max_hanzi}"
                if effective_max_hanzi > 0
                else str(metrics["hanziCount"])
            )

            print(
                f"[{status}] {hp.name} -> {out_png.name} | {metrics['width']}x{metrics['height']} "
                f"@{args.scale:g}x | ox={metrics['rootOx']} oy={metrics['rootOy']} "
                f"| svgs={metrics['svgCount']} | hanzi={hanzi_str} "
                f"| overflows={len(metrics['badOverflows'])} smallFonts={len(metrics['smallFonts'])}"
                f" smallBodyFonts={len(metrics['smallBodyFonts'])}"
                f" copyWarns={len(copy_warnings)}{reason_str}"
            )
            for item in metrics["badOverflows"][:5]:
                print("   OVERFLOW:", item)
            for item in metrics["smallFonts"][:5]:
                print("   SMALLFONT:", item)
            for item in metrics["smallBodyFonts"][:5]:
                print("   SMALLBODYFONT:", item)
            for item in copy_warnings[:8]:
                print(f"   COPY_WARN [{item['type']}]: {item['advice']}")

            report.append(
                {
                    "file": hp.name,
                    "png": str(out_png),
                    "ok": ok,
                    "copyWarnings": copy_warnings,
                    **metrics,
                }
            )

        await browser.close()

    if args.dump_copy:
        dump_path = Path(args.dump_copy).resolve()
        dump_path.parent.mkdir(parents=True, exist_ok=True)
        dump_path.write_text("\n\n".join(copy_dump_lines) + "\n", encoding="utf-8")
        print(f"[COPY AUDIT DUMP] -> {dump_path}")

    if args.report:
        rep_path = Path(args.report).resolve()
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.contact_sheet:
        build_contact_sheet(report, Path(args.contact_sheet).resolve(), cols=args.contact_cols)

    return 1 if failures > 0 else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render HTML+SVG slides/figures to 2K PNG, run physical clipping/font safety checks, and optionally export a studio contact sheet."
    )
    parser.add_argument("--src", required=True, help="Single .html file or directory containing *.html")
    parser.add_argument("--out", required=True, help="Output PNG directory")
    parser.add_argument("--width", type=int, default=1280, help="Expected root width in px (0 = use data-width or natural)")
    parser.add_argument("--height", type=int, default=720, help="Expected root height in px (0 = use data-height or natural)")
    parser.add_argument("--scale", type=float, default=2.0, help="Playwright device_scale_factor (default: 2.0)")
    parser.add_argument("--selector", default="#capture-target", help="Capture root CSS selector (default: #capture-target)")
    parser.add_argument("--min-font", type=float, default=12.5, help="Minimum allowed non-SVG font size in px (default: 12.5)")
    parser.add_argument("--min-body-font", type=float, default=0.0, help="Optional minimum font size in px for prose/card blocks >= 18 chars (0 = disabled, default: 0)")
    parser.add_argument("--min-svgs", type=int, default=0, help="Optional minimum visible inline <svg> count (default: 0)")
    parser.add_argument("--max-hanzi", type=int, default=0, help="Optional maximum Hanzi ceiling for regular slides (0 = disabled, default: 0)")
    parser.add_argument("--table-max-hanzi", type=int, default=0, help="Optional maximum Hanzi ceiling for data-density='table' slides when --max-hanzi > 0 (default: 0)")
    parser.add_argument("--warn-hanzi", type=int, default=0, help="Optional soft warning when slide Hanzi count exceeds threshold (0 = disabled, default: 0)")
    parser.add_argument("--no-check-copy", action="store_true", help="Disable Hanzi density copy warnings")
    parser.add_argument("--strict-copy", action="store_true", help="Kept for CLI compatibility; semantic copy quality is reviewed via --dump-copy")
    parser.add_argument("--dump-copy", default="", help="Dump per-slide plain text to file for semantic read-aloud copy audit")
    parser.add_argument("--contact-sheet", default="", help="Optional path to save a tiled thumbnail contact sheet PNG for whole-deck art direction review")
    parser.add_argument("--contact-cols", type=int, default=4, help="Columns per row in contact sheet grid (default: 4)")
    parser.add_argument("--omit-background", action="store_true", help="Capture transparent PNG background")
    parser.add_argument("--report", default="", help="Optional JSON report output path")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(render_and_gate(parse_args())))
