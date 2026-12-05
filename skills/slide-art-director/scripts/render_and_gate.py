#!/usr/bin/env python3
"""
HTML+SVG 视觉渲染与四重质量门禁脚本 (slide-art-director)

注意：必须使用系统 python3 执行（严禁 `uv run --with playwright`），
以确保 Playwright 与本机已缓存的 Chromium 内核版本匹配。
"""

import argparse
import asyncio
import json
import re
from pathlib import Path
from playwright.async_api import async_playwright


JARGON_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"余时"), "「余时」疑似缩写，请改用「剩余可飞时间」或「预计可飞时长」"),
    (re.compile(r"测容"), "「测容」疑似缩写，请改用「体积测算」"),
    (re.compile(r"防切机"), "「防切机」为生造压缩词，请改用「禁止切换设备」或「巡检期锁定设备」"),
    (re.compile(r"(?<![连继])续巡(?!检)"), "「续巡」为生造压缩词，请改用「继续巡检」"),
    (re.compile(r"全角符"), "「全角符」疑似截肢缩写，请改用「全角连字符」"),
    (re.compile(r"缺件"), "「缺件」易产生歧义，请改用「缺失文件」或「缺附件」"),
    (re.compile(r"起降落锁"), "「起降落锁」为压缩拼贴，请改用「返回起降点」"),
    (re.compile(r"法向(?![量角一精])"), "「法向」疑似截肢缩写，请写全「法向量」"),
    (re.compile(r"(?<!激光)跟踪仪"), "「跟踪仪」疑似截肢缩写，请写全「激光跟踪仪」"),
    (re.compile(r"(?<![A-Za-z])PB(?![A-Za-z])"), "「PB」易与存储单位混淆，请写全「Protobuf」"),
    (re.compile(r"刚性防呆"), "「刚性防呆」偏黑话，请改用「安全防线」或「防误操作机制」"),
    (re.compile(r"单入口手控"), "「单入口手控」偏电报体，请改用「单一手动干预入口」或「防误触管控」"),
    (re.compile(r"防错飞"), "「防错飞」偏电报体，请改用「防止选错航线」"),
    (re.compile(r"抗压收口"), "「抗压收口」为生造黑话，请改用「全链路压测通过」"),
    (re.compile(r"底座改造|建底座"), "「底座改造/建底座」偏黑话，请改用「改造基地数据库/重复建设基础服务」"),
    (re.compile(r"强互斥"), "「强互斥」偏生造压缩，请改用「独占控制」或「互斥锁」"),
    (re.compile(r"安全收敛"), "「安全收敛」偏黑话，请改用「权限划分」或「最小权限原则」"),
    (re.compile(r"账实直连|账实回写"), "「账实直连/回写」偏压缩黑话，请改用「账务回写」或「结果回写 WMS」"),
    (re.compile(r"回环重"), "「回环重」偏电报体，请改用「回环开销大」"),
    (re.compile(r"纯体素锯齿"), "「纯体素锯齿」偏截肢压缩，请改用「纯体素边界锯齿大」"),
    (re.compile(r"双模统一|双模一套|双模部署"), "「双模」易与双模态感知混淆，请改用「离线专网与门户集成兼容」或「两类部署环境」"),
    (re.compile(r"拍什么板|现场拍板"), "「拍板」过于口语化，正式评审汇报请改用「前置确认事项」「拟请评审确认」"),
    (re.compile(r"凭什么签字"), "「凭什么签字」口语且带压迫感，请改用「量化验收指标与复测基准」"),
    (re.compile(r"绝对安全"), "工程方案慎用「绝对安全」绝对化表述，请改用「主动安全防线」「纵深安全防护」"),
    (re.compile(r"怎么不飘"), "「不飘」偏口语，正式评审请改用「定位防漂移」「抑制定位漂移」"),
]


def check_copy_warnings(all_text: str, hanzi_count: int, warn_hanzi: int) -> list[dict]:
    warnings: list[dict] = []
    for pat, msg in JARGON_RULES:
        for m in pat.finditer(all_text):
            warnings.append({"type": "copy_jargon", "term": m.group(0), "advice": msg})
    if warn_hanzi > 0 and hanzi_count > warn_hanzi:
        warnings.append(
            {
                "type": "hanzi_density",
                "term": f"{hanzi_count}字",
                "advice": f"全页汉字 {hanzi_count} > {warn_hanzi}，建议精简次要信息并下沉至讲者备注",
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
            copy_warnings = (
                []
                if args.no_check_copy
                else check_copy_warnings(all_text, metrics["hanziCount"], args.warn_hanzi)
            )
            jargon_hits = [w for w in copy_warnings if w["type"] == "copy_jargon"]
            copy_ok = (not args.strict_copy) or (len(jargon_hits) == 0)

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
            if not copy_ok:
                reasons.append(f"copyJargon={len(jargon_hits)}")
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

    if args.report:
        rep_path = Path(args.report).resolve()
        rep_path.parent.mkdir(parents=True, exist_ok=True)
        rep_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    return 1 if failures > 0 else 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Render HTML+SVG slides/figures to 2K PNG and run 4-gate layout/typography checks."
    )
    parser.add_argument("--src", required=True, help="Single .html file or directory containing *.html")
    parser.add_argument("--out", required=True, help="Output PNG directory")
    parser.add_argument("--width", type=int, default=1280, help="Expected root width in px (0 = use data-width or natural)")
    parser.add_argument("--height", type=int, default=720, help="Expected root height in px (0 = use data-height or natural)")
    parser.add_argument("--scale", type=float, default=2.0, help="Playwright device_scale_factor (default: 2.0)")
    parser.add_argument("--selector", default="#capture-target", help="Capture root CSS selector (default: #capture-target)")
    parser.add_argument("--min-font", type=float, default=14.0, help="Minimum allowed non-SVG font size in px (default: 14.0)")
    parser.add_argument("--min-body-font", type=float, default=16.0, help="Minimum allowed font size in px for prose/card body blocks >= 18 chars (0 = disabled, default: 16.0)")
    parser.add_argument("--min-svgs", type=int, default=1, help="Minimum visible inline <svg> count (default: 1)")
    parser.add_argument("--max-hanzi", type=int, default=280, help="Hard maximum Hanzi budget for regular slides (0 = disabled, default: 280)")
    parser.add_argument("--table-max-hanzi", type=int, default=340, help="Hard maximum Hanzi budget for slides marked data-density='table' when --max-hanzi > 0 (default: 340)")
    parser.add_argument("--warn-hanzi", type=int, default=240, help="Warn when slide Hanzi count exceeds threshold (0 = disabled, default: 240)")
    parser.add_argument("--no-check-copy", action="store_true", help="Disable coined-abbreviation and Hanzi density copy scan")
    parser.add_argument("--strict-copy", action="store_true", help="Fail gate if coined-abbreviation copy jargon is detected")
    parser.add_argument("--omit-background", action="store_true", help="Capture transparent PNG background")
    parser.add_argument("--report", default="", help="Optional JSON report output path")
    return parser.parse_args()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(render_and_gate(parse_args())))
