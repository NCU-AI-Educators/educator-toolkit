#!/usr/bin/env python3
"""
PPTX 打包与终验质量门禁脚本 (slide-art-director)

子命令：
  pack   - 根据 manifest.json 将全幅 PNG + 讲者备注打包为 16:9 PPTX，标准化 OOXML 元数据并自动终验
  repair - 无损修复既有 PPTX 的 OOXML 元数据与移动端/微信预览兼容性问题（保留全部内容与备注）
  verify - 检验任意 PPTX（模式 A 混合原生页 / 模式 B 全幅图集均适用）的画幅、备注、嵌图畸变、OOXML 完整性与禁用词
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import io
import os
import json
import re
import tempfile
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape
import zipfile
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.util import Emu, Inches


_OUTLINE_LINE_RE = re.compile(r"^\s*(?:\d+[.、)）]\s*|[-•*▪●]\s+|【[^】]+】)")

NS_A = "http://schemas.openxmlformats.org/drawingml/2006/main"
NS_R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS_P = "http://schemas.openxmlformats.org/presentationml/2006/main"
NS_MC = "http://schemas.openxmlformats.org/markup-compatibility/2006"
NS_P14 = "http://schemas.microsoft.com/office/powerpoint/2010/main"
NS_EP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
NS_VT = "http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes"
NS_CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
NS_DC = "http://purl.org/dc/elements/1.1/"
NS_DCTERMS = "http://purl.org/dc/terms/"
NS_RELS = "http://schemas.openxmlformats.org/package/2006/relationships"

for _prefix, _uri in (
    ("a", NS_A),
    ("r", NS_R),
    ("p", NS_P),
    ("mc", NS_MC),
    ("p14", NS_P14),
):
    ET.register_namespace(_prefix, _uri)

STANDARD_16_9_CX = 12192000
STANDARD_16_9_CY = 6858000


def _is_16_9(w_in: float, h_in: float) -> bool:
    return h_in > 0 and abs((w_in / h_in) - (16.0 / 9.0)) < 0.02


def _is_4_3(w_in: float, h_in: float) -> bool:
    return h_in > 0 and abs((w_in / h_in) - (4.0 / 3.0)) < 0.02


def _serialize_xml(root: ET.Element) -> bytes:
    body = ET.tostring(root, encoding="utf-8", xml_declaration=False)
    return b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n' + body


def _build_app_xml(slide_titles: list[str], notes_count: int, w_in: float, h_in: float) -> bytes:
    slide_count = len(slide_titles)
    if _is_16_9(w_in, h_in):
        pres_format = "On-screen Show (16:9)"
    elif _is_4_3(w_in, h_in):
        pres_format = "On-screen Show (4:3)"
    else:
        pres_format = "Custom"

    titles_xml = "".join(f"<vt:lpstr>{xml_escape(t)}</vt:lpstr>" for t in slide_titles)
    parts_count = 1 + slide_count
    xml_text = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<Properties xmlns="{NS_EP}" xmlns:vt="{NS_VT}">'
        "<TotalTime>0</TotalTime>"
        "<Words>0</Words>"
        "<Application>Microsoft Office PowerPoint</Application>"
        f"<PresentationFormat>{xml_escape(pres_format)}</PresentationFormat>"
        "<Paragraphs>0</Paragraphs>"
        f"<Slides>{slide_count}</Slides>"
        f"<Notes>{notes_count}</Notes>"
        "<HiddenSlides>0</HiddenSlides>"
        "<MMClips>0</MMClips>"
        "<ScaleCrop>false</ScaleCrop>"
        "<HeadingPairs>"
        '<vt:vector size="4" baseType="variant">'
        "<vt:variant><vt:lpstr>Theme</vt:lpstr></vt:variant>"
        "<vt:variant><vt:i4>1</vt:i4></vt:variant>"
        "<vt:variant><vt:lpstr>Slide Titles</vt:lpstr></vt:variant>"
        f"<vt:variant><vt:i4>{slide_count}</vt:i4></vt:variant>"
        "</vt:vector>"
        "</HeadingPairs>"
        "<TitlesOfParts>"
        f'<vt:vector size="{parts_count}" baseType="lpstr">'
        "<vt:lpstr>Office Theme</vt:lpstr>"
        f"{titles_xml}"
        "</vt:vector>"
        "</TitlesOfParts>"
        "<Manager></Manager>"
        "<Company></Company>"
        "<LinksUpToDate>false</LinksUpToDate>"
        "<SharedDoc>false</SharedDoc>"
        "<HyperlinkBase></HyperlinkBase>"
        "<HyperlinksChanged>false</HyperlinksChanged>"
        "<AppVersion>16.0000</AppVersion>"
        "</Properties>"
    )
    return xml_text.encode("utf-8")


def _build_core_xml(
    old_core_bytes: bytes | None,
    fallback_title: str,
    title: str = "",
    author: str = "",
) -> bytes:
    old_title = ""
    old_creator = ""
    old_subject = ""
    old_keywords = ""
    old_desc = ""
    old_created = ""

    if old_core_bytes:
        try:
            root = ET.fromstring(old_core_bytes)
            old_title = (root.findtext(f"{{{NS_DC}}}title") or "").strip()
            old_creator = (root.findtext(f"{{{NS_DC}}}creator") or "").strip()
            old_subject = (root.findtext(f"{{{NS_DC}}}subject") or "").strip()
            old_keywords = (root.findtext(f"{{{NS_CP}}}keywords") or "").strip()
            old_desc = (root.findtext(f"{{{NS_DC}}}description") or "").strip()
            old_created = (root.findtext(f"{{{NS_DCTERMS}}}created") or "").strip()
        except Exception:
            pass

    now_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    final_title = title.strip() or old_title or fallback_title
    final_creator = author.strip() or old_creator or "Slide Art Director"
    if old_desc.lower() in {"generated using python-pptx", ""}:
        final_desc = final_title
    else:
        final_desc = old_desc
    if not old_created or old_created.startswith("2013-01-27"):
        final_created = now_utc
    else:
        final_created = old_created

    xml_text = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        f'<cp:coreProperties xmlns:cp="{NS_CP}" '
        f'xmlns:dc="{NS_DC}" '
        f'xmlns:dcterms="{NS_DCTERMS}" '
        'xmlns:dcmitype="http://purl.org/dc/dcmitype/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f"<dc:title>{xml_escape(final_title)}</dc:title>"
        f"<dc:subject>{xml_escape(old_subject)}</dc:subject>"
        f"<dc:creator>{xml_escape(final_creator)}</dc:creator>"
        f"<cp:keywords>{xml_escape(old_keywords)}</cp:keywords>"
        f"<dc:description>{xml_escape(final_desc)}</dc:description>"
        f"<cp:lastModifiedBy>{xml_escape(final_creator)}</cp:lastModifiedBy>"
        "<cp:revision>1</cp:revision>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{final_created}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now_utc}</dcterms:modified>'
        "<cp:category/>"
        "</cp:coreProperties>"
    )
    return xml_text.encode("utf-8")


def _make_thumbnail_jpeg(image_bytes: bytes, w_in: float, h_in: float) -> bytes:
    with Image.open(io.BytesIO(image_bytes)) as im:
        rgb = im.convert("RGB")
        target_w = 320
        target_h = max(120, int(round(target_w * (h_in / w_in)))) if w_in > 0 and h_in > 0 else 180
        thumb = rgb.resize((target_w, target_h), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        thumb.save(buf, format="JPEG", quality=88, optimize=True)
        return buf.getvalue()


def _ensure_content_types_has_jpeg(ct_bytes: bytes) -> bytes:
    txt = ct_bytes.decode("utf-8")
    if 'Extension="jpeg"' in txt or "Extension='jpeg'" in txt:
        return ct_bytes
    return txt.replace(
        "<Types ",
        '<Types ',
        1,
    ).replace(
        "</Types>",
        '<Default Extension="jpeg" ContentType="image/jpeg"/></Types>',
        1,
    ).encode("utf-8")


def _ensure_rels_has_thumbnail(rels_bytes: bytes) -> bytes:
    txt = rels_bytes.decode("utf-8")
    if "relationships/metadata/thumbnail" in txt:
        return rels_bytes
    ids = [int(m) for m in re.findall(r'Id="rId(\d+)"', txt)]
    next_id = (max(ids) + 1) if ids else 1
    rel_el = (
        f'<Relationship Id="rId{next_id}" '
        'Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/thumbnail" '
        'Target="docProps/thumbnail.jpeg"/>'
    )
    return txt.replace("</Relationships>", f"{rel_el}</Relationships>", 1).encode("utf-8")


def _normalize_presentation_xml(pres_bytes: bytes, rels_bytes: bytes, w_in: float, h_in: float) -> bytes:
    pres_root = ET.fromstring(pres_bytes)

    # 1. Fix sldSz (precise EMU & remove contradictory type="screen4x3" for non-4:3)
    sld_sz = pres_root.find(f"{{{NS_P}}}sldSz")
    if sld_sz is not None:
        if _is_16_9(w_in, h_in) and abs(w_in - 13.333333) < 0.05 and abs(h_in - 7.5) < 0.05:
            sld_sz.set("cx", str(STANDARD_16_9_CX))
            sld_sz.set("cy", str(STANDARD_16_9_CY))
        if not _is_4_3(w_in, h_in) and sld_sz.get("type") == "screen4x3":
            sld_sz.attrib.pop("type", None)

    # 2. Ensure notesMasterIdLst exists if presentation.xml.rels references a notesMaster
    rels_root = ET.fromstring(rels_bytes)
    notes_master_rid = None
    for rel in rels_root:
        if (rel.get("Type") or "").endswith("/notesMaster"):
            notes_master_rid = rel.get("Id")
            break

    if notes_master_rid and pres_root.find(f"{{{NS_P}}}notesMasterIdLst") is None:
        nm_lst = ET.Element(f"{{{NS_P}}}notesMasterIdLst")
        nm_id = ET.SubElement(nm_lst, f"{{{NS_P}}}notesMasterId")
        nm_id.set(f"{{{NS_R}}}id", notes_master_rid)

        insert_idx = len(list(pres_root))
        for i, child in enumerate(list(pres_root)):
            if child.tag == f"{{{NS_P}}}sldIdLst":
                insert_idx = i + 1
                break
            if child.tag == f"{{{NS_P}}}sldSz":
                insert_idx = i
                break
        pres_root.insert(insert_idx, nm_lst)

    return _serialize_xml(pres_root)


def _normalize_view_props_xml(vp_bytes: bytes) -> bytes:
    root = ET.fromstring(vp_bytes)
    if root.get("lastView") == "sldThumbnailView":
        root.set("lastView", "sldView")
    return _serialize_xml(root)


def _normalize_slide_xml(slide_bytes: bytes, slide_idx: int, fix_16_9_width: bool) -> bytes:
    root = ET.fromstring(slide_bytes)
    c_sld = root.find(f"{{{NS_P}}}cSld")
    if c_sld is None:
        return slide_bytes

    if not c_sld.get("name"):
        c_sld.set("name", f"Slide {slide_idx}")

    sp_tree = c_sld.find(f"{{{NS_P}}}spTree")
    if sp_tree is not None:
        grp_sp_pr = sp_tree.find(f"{{{NS_P}}}grpSpPr")
        if grp_sp_pr is not None and grp_sp_pr.find(f"{{{NS_A}}}xfrm") is None:
            xfrm = ET.SubElement(grp_sp_pr, f"{{{NS_A}}}xfrm")
            off = ET.SubElement(xfrm, f"{{{NS_A}}}off")
            off.set("x", "0")
            off.set("y", "0")
            ext = ET.SubElement(xfrm, f"{{{NS_A}}}ext")
            ext.set("cx", "0")
            ext.set("cy", "0")
            ch_off = ET.SubElement(xfrm, f"{{{NS_A}}}chOff")
            ch_off.set("x", "0")
            ch_off.set("y", "0")
            ch_ext = ET.SubElement(xfrm, f"{{{NS_A}}}chExt")
            ch_ext.set("cx", "0")
            ch_ext.set("cy", "0")

        for blip_fill in sp_tree.iter(f"{{{NS_P}}}blipFill"):
            stretch = blip_fill.find(f"{{{NS_A}}}stretch")
            if stretch is not None and blip_fill.find(f"{{{NS_A}}}srcRect") is None:
                children = list(blip_fill)
                idx = children.index(stretch)
                blip_fill.insert(idx, ET.Element(f"{{{NS_A}}}srcRect"))

        if fix_16_9_width:
            for ext in sp_tree.iter(f"{{{NS_A}}}ext"):
                if ext.get("cx") == "12191999" and ext.get("cy") == str(STANDARD_16_9_CY):
                    ext.set("cx", str(STANDARD_16_9_CX))

    return _serialize_xml(root)


def normalize_ooxml_package(
    pptx_path: Path,
    out_path: Path | None = None,
    title: str = "",
    author: str = "",
) -> dict[str, object]:
    """Losslessly normalize OOXML metadata, 16:9 sizing, notesMaster link, slide grpSpPr/xfrm, and thumbnail."""
    src_path = pptx_path.resolve()
    dst_path = (out_path or src_path).resolve()

    prs = Presentation(str(src_path))
    w_in = prs.slide_width.inches
    h_in = prs.slide_height.inches
    fix_16_9 = _is_16_9(w_in, h_in) and abs(w_in - 13.333333) < 0.05 and abs(h_in - 7.5) < 0.05

    slide_titles: list[str] = []
    notes_count = 0
    cover_img_bytes: bytes | None = None

    for idx, slide in enumerate(prs.slides, 1):
        title_candidate = ""
        for shape in slide.shapes:
            if shape.has_text_frame and shape.text.strip():
                first_line = shape.text.strip().splitlines()[0].strip()
                if first_line:
                    title_candidate = first_line[:80]
                    break
            if idx == 1 and cover_img_bytes is None and shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                cover_img_bytes = shape.image.blob
        slide_titles.append(title_candidate or f"Slide {idx}")

        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            if slide.notes_slide.notes_text_frame.text.strip():
                notes_count += 1

    with zipfile.ZipFile(src_path, "r") as zin:
        entries = {name: zin.read(name) for name in zin.namelist()}
        order = zin.namelist()

    if cover_img_bytes is None:
        for candidate in ("ppt/media/image1.png", "ppt/media/image1.jpg", "ppt/media/image1.jpeg"):
            if candidate in entries:
                cover_img_bytes = entries[candidate]
                break

    # Normalize core OOXML metadata files
    entries["docProps/app.xml"] = _build_app_xml(slide_titles, notes_count, w_in, h_in)
    entries["docProps/core.xml"] = _build_core_xml(
        entries.get("docProps/core.xml"),
        fallback_title=dst_path.stem,
        title=title,
        author=author,
    )

    if cover_img_bytes is not None:
        entries["docProps/thumbnail.jpeg"] = _make_thumbnail_jpeg(cover_img_bytes, w_in, h_in)
        if "docProps/thumbnail.jpeg" not in order:
            order.append("docProps/thumbnail.jpeg")
        if "[Content_Types].xml" in entries:
            entries["[Content_Types].xml"] = _ensure_content_types_has_jpeg(entries["[Content_Types].xml"])
        if "_rels/.rels" in entries:
            entries["_rels/.rels"] = _ensure_rels_has_thumbnail(entries["_rels/.rels"])

    if "ppt/presentation.xml" in entries and "ppt/_rels/presentation.xml.rels" in entries:
        entries["ppt/presentation.xml"] = _normalize_presentation_xml(
            entries["ppt/presentation.xml"],
            entries["ppt/_rels/presentation.xml.rels"],
            w_in,
            h_in,
        )

    if "ppt/viewProps.xml" in entries:
        entries["ppt/viewProps.xml"] = _normalize_view_props_xml(entries["ppt/viewProps.xml"])

    slide_re = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
    for name in list(entries.keys()):
        m = slide_re.match(name)
        if m:
            entries[name] = _normalize_slide_xml(entries[name], int(m.group(1)), fix_16_9)

    dst_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".pack_pptx_", suffix=".pptx", dir=str(dst_path.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
            for name in order:
                if name in entries:
                    zout.writestr(name, entries[name])
        os.replace(tmp_path, dst_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)

    return {
        "slides": len(slide_titles),
        "notes": notes_count,
        "thumbnail_updated": cover_img_bytes is not None,
    }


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


def verify_ooxml_compatibility(pptx_path: Path, expected_slides: int, w_in: float, h_in: float) -> list[str]:
    """Verify OOXML metadata completeness required by WeChat and mobile lightweight PPTX viewers."""
    errs: list[str] = []
    with zipfile.ZipFile(pptx_path, "r") as z:
        names = set(z.namelist())

        # 1. docProps/app.xml check
        if "docProps/app.xml" not in names:
            errs.append("OOXML: missing docProps/app.xml")
        else:
            try:
                app_root = ET.fromstring(z.read("docProps/app.xml"))
                slides_txt = app_root.findtext(f"{{{NS_EP}}}Slides")
                if slides_txt is None or int(slides_txt) != expected_slides or int(slides_txt) <= 0:
                    errs.append(
                        f"OOXML: docProps/app.xml <Slides>={slides_txt!r} does not match actual slide count ({expected_slides})"
                    )
                fmt = app_root.findtext(f"{{{NS_EP}}}PresentationFormat") or ""
                if _is_16_9(w_in, h_in) and "4:3" in fmt:
                    errs.append(f"OOXML: docProps/app.xml <PresentationFormat>={fmt!r} contradicts 16:9 size")
            except Exception as exc:
                errs.append(f"OOXML: failed to parse docProps/app.xml ({exc})")

        # 2. ppt/presentation.xml check
        if "ppt/presentation.xml" not in names:
            errs.append("OOXML: missing ppt/presentation.xml")
        else:
            try:
                pres_root = ET.fromstring(z.read("ppt/presentation.xml"))
                sld_sz = pres_root.find(f"{{{NS_P}}}sldSz")
                if sld_sz is not None and _is_16_9(w_in, h_in) and sld_sz.get("type") == "screen4x3":
                    errs.append('OOXML: ppt/presentation.xml <p:sldSz> still has type="screen4x3" on a 16:9 deck')

                if "ppt/_rels/presentation.xml.rels" in names:
                    rels_root = ET.fromstring(z.read("ppt/_rels/presentation.xml.rels"))
                    has_nm_rel = any((r.get("Type") or "").endswith("/notesMaster") for r in rels_root)
                    if has_nm_rel and pres_root.find(f"{{{NS_P}}}notesMasterIdLst") is None:
                        errs.append("OOXML: presentation.xml.rels references notesMaster but <p:notesMasterIdLst> is missing")
            except Exception as exc:
                errs.append(f"OOXML: failed to parse ppt/presentation.xml ({exc})")

        # 3. slide*.xml grpSpPr/xfrm check
        slide_re = re.compile(r"^ppt/slides/slide(\d+)\.xml$")
        for name in sorted(names):
            if slide_re.match(name):
                try:
                    s_root = ET.fromstring(z.read(name))
                    grp = s_root.find(f"{{{NS_P}}}cSld/{{{NS_P}}}spTree/{{{NS_P}}}grpSpPr")
                    if grp is not None and grp.find(f"{{{NS_A}}}xfrm") is None:
                        errs.append(f"OOXML: {name} <p:grpSpPr> missing <a:xfrm>")
                except Exception as exc:
                    errs.append(f"OOXML: failed to parse {name} ({exc})")

        # 4. thumbnail.jpeg non-blank check
        if "docProps/thumbnail.jpeg" in names:
            try:
                with Image.open(io.BytesIO(z.read("docProps/thumbnail.jpeg"))) as im:
                    extrema = im.getextrema()
                    if extrema == ((255, 255), (255, 255), (255, 255)) or extrema == (255, 255):
                        errs.append("OOXML: docProps/thumbnail.jpeg is solid blank white")
            except Exception as exc:
                errs.append(f"OOXML: invalid docProps/thumbnail.jpeg ({exc})")

    return errs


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

    ooxml_errors = verify_ooxml_compatibility(pptx_path, slide_count, w_in, h_in)
    errors.extend(ooxml_errors)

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
    if _is_16_9(width_in, height_in) and abs(width_in - 13.333333) < 0.05 and abs(height_in - 7.5) < 0.05:
        prs.slide_width = Emu(STANDARD_16_9_CX)
        prs.slide_height = Emu(STANDARD_16_9_CY)
    else:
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
    normalize_ooxml_package(
        out_pptx,
        out_path=out_pptx,
        title=args.title or data.get("title", ""),
        author=args.author or data.get("author", ""),
    )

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


def cmd_repair(args: argparse.Namespace) -> int:
    in_pptx = Path(args.pptx).resolve()
    if not in_pptx.exists():
        raise FileNotFoundError(f"PPTX not found: {in_pptx}")
    out_pptx = Path(args.out).resolve() if args.out else in_pptx

    stats = normalize_ooxml_package(
        in_pptx,
        out_path=out_pptx,
        title=args.title,
        author=args.author,
    )
    print(
        f"[PPTX REPAIR] {out_pptx} | slides={stats['slides']} notes={stats['notes']} "
        f"thumbnail_updated={stats['thumbnail_updated']}"
    )
    if args.skip_verify:
        return 0

    prs = Presentation(str(out_pptx))
    ok, _ = verify_pptx(
        out_pptx,
        expected_slides=args.expected_slides,
        min_note_chars=args.min_note_chars,
        max_aspect_distortion=args.max_aspect_distortion,
        audit_forbidden=args.audit_forbidden.split(",") if args.audit_forbidden else None,
        allow_empty_notes=args.allow_empty_notes,
        strict_verbatim=args.strict_verbatim,
        expected_width=prs.slide_width.inches,
        expected_height=prs.slide_height.inches,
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
    parser = argparse.ArgumentParser(description="Pack, repair, & verify formal PPTX deliverables (slide-art-director).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_pack = sub.add_parser("pack", help="Pack full-bleed PNG slides + speaker notes from manifest.json into 16:9 PPTX")
    p_pack.add_argument("--manifest", required=True, help="Path to manifest.json")
    p_pack.add_argument("--figures-dir", required=True, help="Directory resolving relative slide image paths")
    p_pack.add_argument("--out", required=True, help="Output .pptx file path")
    p_pack.add_argument("--title", default="", help="Optional presentation title for OOXML docProps")
    p_pack.add_argument("--author", default="", help="Optional author/creator name for OOXML docProps")
    p_pack.add_argument("--min-note-chars", type=int, default=20, help="Minimum speaker notes length per slide")
    p_pack.add_argument("--max-aspect-distortion", type=float, default=0.03, help="Max allowed image aspect distortion (default 0.03)")
    p_pack.add_argument("--audit-forbidden", default="", help="Comma-separated forbidden keywords to scan in slides and notes")
    p_pack.add_argument("--allow-empty-notes", action="store_true", help="Allow empty speaker notes")
    p_pack.add_argument("--strict-verbatim", action="store_true", help="Fail if speaker notes use outline/bullet format instead of spoken script")
    p_pack.set_defaults(func=cmd_pack)

    p_rep = sub.add_parser("repair", help="Losslessly repair OOXML metadata & viewer compatibility on an existing PPTX")
    p_rep.add_argument("--pptx", required=True, help="Input .pptx file path")
    p_rep.add_argument("--out", default="", help="Optional output .pptx path (defaults to in-place overwrite)")
    p_rep.add_argument("--title", default="", help="Optional presentation title for OOXML docProps")
    p_rep.add_argument("--author", default="", help="Optional author/creator name for OOXML docProps")
    p_rep.add_argument("--expected-slides", type=int, default=0, help="Expected slide count (0 = skip count check)")
    p_rep.add_argument("--min-note-chars", type=int, default=20, help="Minimum speaker notes length per slide")
    p_rep.add_argument("--max-aspect-distortion", type=float, default=0.03, help="Max allowed image aspect distortion (default 0.03)")
    p_rep.add_argument("--audit-forbidden", default="", help="Comma-separated forbidden keywords to scan in slides and notes")
    p_rep.add_argument("--allow-empty-notes", action="store_true", help="Allow empty speaker notes")
    p_rep.add_argument("--strict-verbatim", action="store_true", help="Fail if speaker notes use outline/bullet format instead of spoken script")
    p_rep.add_argument("--skip-verify", action="store_true", help="Skip post-repair verification")
    p_rep.set_defaults(func=cmd_repair)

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
