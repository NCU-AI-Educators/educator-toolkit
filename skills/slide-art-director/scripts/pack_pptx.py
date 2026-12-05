#!/usr/bin/env python3
"""
PPTX 打包与终验质量门禁脚本 (slide-art-director)

子命令：
  pack   - 根据 manifest.json 将全幅 PNG + 讲者备注打包为 16:9 PPTX 并自动终验
  verify - 检验任意 PPTX（模式 A 混合原生页 / 模式 B 全幅图集均适用）的画幅、备注、嵌图纵横比畸变与禁用词
"""

import argparse
import json
import re
from pathlib import Path
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Inches


_OUTLINE_LINE_RE = re.compile(r"^\s*(?:\d+[.、)）]\s*|[-•*▪●]\s+|【[^】]+】)")


def check_verbatim_notes(note_text: str) -> list[str]:
    """Check whether speaker notes look like a numbered/bulleted outline instead of spoken script."""
    lines = [ln.strip() for ln in note_text.splitlines() if ln.strip()]
    if not lines:
        return []
    hits = [ln for ln in lines if _OUTLINE_LINE_RE.match(ln)]
    if len(hits) >= 2 or (lines and re.match(r"^\s*【[^】]+】", lines[0])):
        return [
            f"outline-style speaker notes detected ({len(hits)} bullet/heading lines); "
            "rewrite as continuous spoken verbatim script"
        ]
    return []


def verify_pptx(
    pptx_path: Path,
    expected_slides: int = 0,
    min_note_chars: int = 20,
    max_aspect_distortion: float = 0.03,
    audit_forbidden: list[str] | None = None,
    allow_empty_notes: bool = False,
    strict_verbatim: bool = False,
    expected_width: float = 13.333333,
    expected_height: float = 7.5,
) -> tuple[bool, list[str]]:
    prs = Presentation(str(pptx_path))
    errors: list[str] = []

    w_in = prs.slide_width.inches
    h_in = prs.slide_height.inches
    if abs(w_in - expected_width) > 0.05 or abs(h_in - expected_height) > 0.05:
        errors.append(
            f"Slide size mismatch: got {w_in:.3f}x{h_in:.3f}in, expected {expected_width:.3f}x{expected_height:.3f}in"
        )

    slide_count = len(prs.slides)
    if expected_slides > 0 and slide_count != expected_slides:
        errors.append(f"Slide count mismatch: got {slide_count}, expected {expected_slides}")

    forbidden_terms = [t.strip() for t in (audit_forbidden or []) if t.strip()]
    print(f"=== Verify PPTX: {pptx_path.name} ({slide_count} slides, {w_in:.2f}x{h_in:.2f} in) ===")

    for idx, slide in enumerate(prs.slides, 1):
        shapes = list(slide.shapes)
        pics = [s for s in shapes if s.shape_type == MSO_SHAPE_TYPE.PICTURE]
        tables = [s for s in shapes if s.has_table]
        text_boxes = [s for s in shapes if s.has_text_frame and s.text.strip()]

        note_text = ""
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            note_text = slide.notes_slide.notes_text_frame.text.strip()

        if not allow_empty_notes and len(note_text) < min_note_chars:
            errors.append(f"Slide {idx:02d}: speaker notes too short ({len(note_text)} < {min_note_chars} chars)")
        verbatim_warns = [] if allow_empty_notes else check_verbatim_notes(note_text)
        if strict_verbatim and verbatim_warns:
            for w in verbatim_warns:
                errors.append(f"Slide {idx:02d}: {w}")

        max_dist = 0.0
        for p_idx, pic in enumerate(pics, 1):
            try:
                px_w, px_h = pic.image.size
                if px_w <= 4 or px_h <= 4 or pic.width <= 0 or pic.height <= 0:
                    continue
                crop_l = getattr(pic, "crop_left", 0.0) or 0.0
                crop_r = getattr(pic, "crop_right", 0.0) or 0.0
                crop_t = getattr(pic, "crop_top", 0.0) or 0.0
                crop_b = getattr(pic, "crop_bottom", 0.0) or 0.0
                eff_w = px_w * max(0.01, 1.0 - crop_l - crop_r)
                eff_h = px_h * max(0.01, 1.0 - crop_t - crop_b)
                intrinsic_ratio = eff_w / eff_h
                placed_ratio = pic.width / pic.height
                dist = abs(placed_ratio - intrinsic_ratio) / intrinsic_ratio
                max_dist = max(max_dist, dist)
                if dist > max_aspect_distortion:
                    errors.append(
                        f"Slide {idx:02d} Pic#{p_idx}: aspect distortion {dist:.1%} > {max_aspect_distortion:.1%} "
                        f"(image={px_w}x{px_h}px vs box={pic.width.inches:.2f}x{pic.height.inches:.2f}in)"
                    )
            except Exception as exc:
                errors.append(f"Slide {idx:02d} Pic#{p_idx}: unable to inspect image metadata ({exc})")

        if forbidden_terms:
            corpus_parts = [note_text]
            for tb in text_boxes:
                corpus_parts.append(tb.text)
            for tbl in tables:
                for row in tbl.table.rows:
                    for cell in row.cells:
                        corpus_parts.append(cell.text)
            corpus = "\n".join(corpus_parts)
            hits = [term for term in forbidden_terms if term in corpus]
            if hits:
                errors.append(f"Slide {idx:02d}: forbidden terms found: {hits}")

        mode_hint = "Mode-B(FullBleed)" if (len(pics) == 1 and len(text_boxes) == 0 and len(tables) == 0) else "Mode-A/Hybrid"
        print(
            f"  Slide {idx:02d} [{mode_hint}]: shapes={len(shapes)} pics={len(pics)} "
            f"text_boxes={len(text_boxes)} tables={len(tables)} notes={len(note_text)}ch max_dist={max_dist:.2%}"
        )
        for w in verbatim_warns:
            print(f"    [NOTE_WARN] Slide {idx:02d}: {w}")

    if errors:
        print("[PPTX VERIFY FAIL]")
        for err in errors:
            print("  -", err)
        return False, errors

    print(f"[PPTX VERIFY PASS] {pptx_path}")
    return True, []


def cmd_pack(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest).resolve()
    figures_dir = Path(args.figures_dir).resolve()
    out_pptx = Path(args.out).resolve()

    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    width_in = float(data.get("width_in", 13.333333))
    height_in = float(data.get("height_in", 7.5))
    slides = data.get("slides", [])
    if not slides:
        raise ValueError(f"Manifest has no slides: {manifest_path}")

    prs = Presentation()
    prs.slide_width = Inches(width_in)
    prs.slide_height = Inches(height_in)
    blank_layout = prs.slide_layouts[6]

    for idx, item in enumerate(slides, 1):
        img_spec = item.get("image", "")
        if not img_spec:
            raise ValueError(f"Slide {idx} missing 'image' field in manifest")
        img_path = Path(img_spec)
        if not img_path.is_absolute():
            img_path = (figures_dir / img_path).resolve()
        if not img_path.exists():
            raise FileNotFoundError(f"Missing slide image for slide {idx}: {img_path}")

        slide = prs.slides.add_slide(blank_layout)
        slide.shapes.add_picture(
            str(img_path),
            Inches(0),
            Inches(0),
            width=prs.slide_width,
            height=prs.slide_height,
        )
        notes = item.get("notes", "")
        slide.notes_slide.notes_text_frame.text = notes

    out_pptx.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out_pptx))

    ok, _ = verify_pptx(
        out_pptx,
        expected_slides=len(slides),
        min_note_chars=args.min_note_chars,
        max_aspect_distortion=args.max_aspect_distortion,
        audit_forbidden=args.audit_forbidden.split(",") if args.audit_forbidden else None,
        allow_empty_notes=args.allow_empty_notes,
        strict_verbatim=args.strict_verbatim,
        expected_width=width_in,
        expected_height=height_in,
    )
    return 0 if ok else 1


def cmd_verify(args: argparse.Namespace) -> int:
    pptx_path = Path(args.pptx).resolve()
    if not pptx_path.exists():
        raise FileNotFoundError(f"PPTX not found: {pptx_path}")
    ok, _ = verify_pptx(
        pptx_path,
        expected_slides=args.expected_slides,
        min_note_chars=args.min_note_chars,
        max_aspect_distortion=args.max_aspect_distortion,
        audit_forbidden=args.audit_forbidden.split(",") if args.audit_forbidden else None,
        allow_empty_notes=args.allow_empty_notes,
        strict_verbatim=args.strict_verbatim,
        expected_width=args.expected_width,
        expected_height=args.expected_height,
    )
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Pack & verify formal PPTX deliverables (slide-art-director).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="Pack full-bleed PNG slides + speaker notes from manifest.json into 16:9 PPTX")
    p_pack.add_argument("--manifest", required=True, help="Path to manifest.json")
    p_pack.add_argument("--figures-dir", required=True, help="Directory resolving relative slide image paths")
    p_pack.add_argument("--out", required=True, help="Output .pptx file path")
    p_pack.add_argument("--min-note-chars", type=int, default=20, help="Minimum speaker notes length per slide")
    p_pack.add_argument("--max-aspect-distortion", type=float, default=0.03, help="Max allowed image aspect distortion (default 0.03)")
    p_pack.add_argument("--audit-forbidden", default="", help="Comma-separated forbidden keywords to scan in slides and notes")
    p_pack.add_argument("--allow-empty-notes", action="store_true", help="Allow empty speaker notes")
    p_pack.add_argument("--strict-verbatim", action="store_true", help="Fail if speaker notes use outline/bullet format instead of spoken script")
    p_pack.set_defaults(func=cmd_pack)

    p_ver = sub.add_parser("verify", help="Verify an existing PPTX (Mode A hybrid or Mode B full-bleed)")
    p_ver.add_argument("--pptx", required=True, help="Path to .pptx file")
    p_ver.add_argument("--expected-slides", type=int, default=0, help="Expected slide count (0 = skip count check)")
    p_ver.add_argument("--expected-width", type=float, default=13.333333, help="Expected slide width in inches")
    p_ver.add_argument("--expected-height", type=float, default=7.5, help="Expected slide height in inches")
    p_ver.add_argument("--min-note-chars", type=int, default=20, help="Minimum speaker notes length per slide")
    p_ver.add_argument("--max-aspect-distortion", type=float, default=0.03, help="Max allowed image aspect distortion (default 0.03)")
    p_ver.add_argument("--audit-forbidden", default="", help="Comma-separated forbidden keywords to scan in slides and notes")
    p_ver.add_argument("--allow-empty-notes", action="store_true", help="Allow empty speaker notes")
    p_ver.add_argument("--strict-verbatim", action="store_true", help="Fail if speaker notes use outline/bullet format instead of spoken script")
    p_ver.set_defaults(func=cmd_verify)

    return parser


if __name__ == "__main__":
    cli_args = build_parser().parse_args()
    raise SystemExit(cli_args.func(cli_args))
