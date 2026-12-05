#!/usr/bin/env node
/**
 * Publication-grade clean SVG exporter for Archify v3.3+ HTML artifacts.
 * Built on upstream `renderers/shared/svg-bake.mjs` (zero browser launch required).
 *
 * Usage:
 *   node scripts/export-clean-svg.mjs <input.html> [output.clean.svg] [light|dark] [--preset <preset>] [--transparent-bg] [--raw-sizes]
 *   node scripts/export-clean-svg.mjs   # batch-export docs/figures/*.html in cwd
 */
import crypto from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  BAKE_PRESETS,
  BAKE_THEMES,
  authoredPreset,
  bakeSvg,
  extractCanonicalSvg,
  loadViewerStyles,
} from '../renderers/shared/svg-bake.mjs';

const CJK_FONT_FALLBACK = "'JetBrains Mono', 'PingFang SC', 'Noto Sans CJK SC', 'Hiragino Sans GB', 'Microsoft YaHei', ui-monospace, SFMono-Regular, Menlo, Consolas, sans-serif";

function writeFileAtomically(targetPath, content) {
  const resolved = path.resolve(targetPath);
  const dir = path.dirname(resolved);
  fs.mkdirSync(dir, { recursive: true });
  const tmpPath = path.join(dir, `.${path.basename(resolved)}.${process.pid}.${crypto.randomBytes(4).toString('hex')}.tmp`);
  try {
    fs.writeFileSync(tmpPath, content, 'utf8');
    fs.renameSync(tmpPath, resolved);
  } catch (err) {
    try { fs.unlinkSync(tmpPath); } catch { }
    throw err;
  }
}

function decodeXmlEntities(str) {
  return String(str || '')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'");
}

function textEmWidth(raw) {
  const s = decodeXmlEntities(raw).trim();
  let em = 0;
  for (const ch of s) {
    if (/[\u2e80-\u9fff\uf900-\ufaff\uff00-\uffef]/.test(ch)) em += 1.04;
    else if (/[A-Z]/.test(ch)) em += 0.66;
    else if (ch === ' ') em += 0.32;
    else em += 0.56;
  }
  return em;
}

function getAttr(tagText, name) {
  const m = tagText.match(new RegExp(`\\b${name}="([^"]*)"`));
  return m ? m[1] : null;
}

function getNumAttr(tagText, name, fallback = 0) {
  const raw = getAttr(tagText, name);
  if (raw === null) return fallback;
  const n = Number(raw);
  return Number.isFinite(n) ? n : fallback;
}

function setAttr(tagText, name, value) {
  const escaped = String(value);
  const re = new RegExp(`(\\s${name}=")([^"]*)(")`);
  if (re.test(tagText)) {
    return tagText.replace(re, `$1${escaped}$3`);
  }
  if (tagText.endsWith('/>')) {
    return `${tagText.slice(0, -2)} ${name}="${escaped}"/>`;
  }
  return `${tagText.slice(0, -1)} ${name}="${escaped}">`;
}

function mergeInlineStyle(tagText, decls) {
  const existing = getAttr(tagText, 'style') || '';
  const map = new Map();
  for (const part of existing.split(';')) {
    const colon = part.indexOf(':');
    if (colon === -1) continue;
    const prop = part.slice(0, colon).trim().toLowerCase();
    const val = part.slice(colon + 1).trim();
    if (prop && val) map.set(prop, val);
  }
  for (const [prop, val] of Object.entries(decls)) {
    map.set(prop.toLowerCase(), String(val));
  }
  const serialized = [...map.entries()].map(([p, v]) => `${p}: ${v}`).join('; ');
  return setAttr(tagText, 'style', serialized);
}

function round1(n) {
  return Math.round(n * 10) / 10;
}

function lerpTarget(orig, target, k) {
  return orig + (Math.max(orig, target) - orig) * k;
}

/**
 * Find balanced top-level `<g ...>...</g>` blocks whose opening tag matches `openPredicate`.
 */
function replaceBalancedGroups(xml, openPredicate, transformFn) {
  let out = '';
  let cursor = 0;
  const tagRe = /<\/?g\b[^>]*>/g;
  while (cursor < xml.length) {
    tagRe.lastIndex = cursor;
    const match = tagRe.exec(xml);
    if (!match) {
      out += xml.slice(cursor);
      break;
    }
    const openTag = match[0];
    if (openTag.startsWith('</') || openTag.endsWith('/>') || !openPredicate(openTag)) {
      out += xml.slice(cursor, match.index + openTag.length);
      cursor = match.index + openTag.length;
      continue;
    }
    // Walk nested <g> / </g> to find the matching closing tag.
    let depth = 1;
    let endIndex = -1;
    while (depth > 0) {
      const next = tagRe.exec(xml);
      if (!next) break;
      const tok = next[0];
      if (tok.startsWith('</')) {
        depth -= 1;
        if (depth === 0) endIndex = next.index + tok.length;
      } else if (!tok.endsWith('/>')) {
        depth += 1;
      }
    }
    if (endIndex === -1) {
      out += xml.slice(cursor);
      break;
    }
    out += xml.slice(cursor, match.index);
    const fullGroup = xml.slice(match.index, endIndex);
    out += transformFn(fullGroup);
    cursor = endIndex;
  }
  return out;
}

function scaleNodeCards(svg, k) {
  return replaceBalancedGroups(
    svg,
    (open) => /\bdata-node-id="/.test(open),
    (groupXml) => {
      const rectMatch = groupXml.match(/<rect\b[^>]*class="c-mask"[^>]*>/)
        || groupXml.match(/<rect\b[^>]*>/);
      if (!rectMatch) return groupXml;

      const rx = getNumAttr(rectMatch[0], 'x', NaN);
      const ry = getNumAttr(rectMatch[0], 'y', NaN);
      const rw = getNumAttr(rectMatch[0], 'width', NaN);
      const rh = getNumAttr(rectMatch[0], 'height', NaN);
      if (![rx, ry, rw, rh].every(Number.isFinite) || rw <= 0 || rh <= 0) return groupXml;

      const texts = [...groupXml.matchAll(/<text\b([^>]*)>([\s\S]*?)<\/text>/g)];
      if (!texts.length) return groupXml;

      const availW = Math.max(24, rw - 10);
      const parsed = texts.map((m) => {
        const openTag = `<text${m[1]}>`;
        const content = m[2];
        const origFs = getNumAttr(openTag, 'font-size', 11);
        let role = 'other';
        let target = origFs;
        let weight = getAttr(openTag, 'font-weight');
        if (/\bdata-node-label\b/.test(openTag)) {
          role = 'title';
          target = 17.5;
          weight = '700';
        } else if (/data-detail="context"/.test(openTag)) {
          role = 'sub';
          target = 13.5;
          weight = '600';
        } else if (/data-detail="fine"/.test(openTag)) {
          role = 'tag';
          target = 12.0;
          weight = '650';
        }
        const units = Math.max(1, textEmWidth(content));
        const maxByWidth = availW / units;
        const desired = Math.max(origFs, Math.min(lerpTarget(origFs, target, k), maxByWidth));
        return {
          full: m[0],
          openTag,
          content,
          role,
          origFs,
          fs: desired,
          weight,
        };
      });

      // Vertical fit safety for 3-line cards so boosted lines never crowd vertically.
      if (parsed.length >= 3) {
        const sumOrig = parsed.reduce((acc, p) => acc + p.origFs, 0);
        const sumDesired = parsed.reduce((acc, p) => acc + p.fs, 0);
        const maxSum = rh * 0.74;
        if (sumDesired > maxSum && sumDesired > sumOrig) {
          const ratio = Math.max(0, (maxSum - sumOrig) / (sumDesired - sumOrig));
          for (const p of parsed) {
            p.fs = p.origFs + (p.fs - p.origFs) * ratio;
          }
        }
      }

      const baselines = parsed.length === 1
        ? [ry + rh * 0.56]
        : parsed.length === 2
          ? [ry + rh * 0.43, ry + rh * 0.77]
          : [ry + rh * 0.34, ry + rh * 0.63, ry + rh * 0.87];

      let updated = groupXml;
      let titleInfo = null;
      parsed.forEach((p, idx) => {
        const fs = round1(p.fs);
        const y = idx < baselines.length ? round1(baselines[idx]) : getNumAttr(p.openTag, 'y', ry + rh * 0.5);
        let newOpen = setAttr(p.openTag, 'font-size', fs);
        if (p.weight) newOpen = setAttr(newOpen, 'font-weight', p.weight);
        newOpen = setAttr(newOpen, 'y', y);
        updated = updated.replace(p.full, `${newOpen}${p.content}</text>`);
        if (p.role === 'title') {
          const cx = getNumAttr(p.openTag, 'x', rx + rw / 2);
          titleInfo = { cx, fs, content: p.content };
        }
      });

      // Smart sigil guard: strip top-left icon when widened title approaches or enters the icon box (rx+4..rx+26).
      if (titleInfo && /\bdata-semantic-sigil="/.test(updated)) {
        const titleLeft = titleInfo.cx - (textEmWidth(titleInfo.content) * titleInfo.fs) / 2;
        if (titleLeft < rx + (titleInfo.fs >= 13.5 ? 30 : 21)) {
          updated = replaceBalancedGroups(
            updated,
            (open) => /\bdata-semantic-sigil="/.test(open),
            () => '',
          );
        }
      }

      return updated;
    },
  );
}

function scaleBoundaryAndSegmentHeaders(svg, { vy, k, theme }) {
  const isDark = theme === 'dark';

  // 1. Architecture / Workflow structural frame headers
  let out = replaceBalancedGroups(
    svg,
    (open) => /data-graph-role="structural-frame-label"/.test(open),
    (groupXml) => {
      const rectM = groupXml.match(/<rect\b[^>]*>/);
      const textM = groupXml.match(/<text\b([^>]*)>([\s\S]*?)<\/text>/);
      if (!rectM || !textM) return groupXml;

      let rectTag = rectM[0];
      const origX = getNumAttr(rectTag, 'x', 0);
      const origY = getNumAttr(rectTag, 'y', 0);
      const origW = getNumAttr(rectTag, 'width', 0);
      const origH = getNumAttr(rectTag, 'height', 16);

      const textOpen = `<text${textM[1]}>`;
      const content = textM[2];
      const origFs = getNumAttr(textOpen, 'font-size', 9);
      const newFs = round1(lerpTarget(origFs, 16.5, k));

      const newH = Math.max(origH, Math.ceil(newFs + 10));
      const newY = round1(Math.max(vy + 2, origY - (newH - origH) * 1.15));
      const newW = Math.max(origW, Math.ceil(textEmWidth(content) * newFs + 22));
      const textY = round1(newY + newH * 0.73);

      const amberFill = isDark ? 'rgba(245, 158, 11, 0.22)' : 'rgba(251, 191, 36, 0.22)';
      const amberStroke = isDark ? 'rgba(251, 191, 36, 0.52)' : 'rgba(217, 119, 6, 0.50)';
      rectTag = setAttr(rectTag, 'y', newY);
      rectTag = setAttr(rectTag, 'width', newW);
      rectTag = setAttr(rectTag, 'height', newH);
      rectTag = setAttr(rectTag, 'rx', 6);
      rectTag = mergeInlineStyle(rectTag, {
        fill: amberFill,
        stroke: amberStroke,
        'stroke-width': '1px',
        rx: '6px',
      });

      let newTextOpen = setAttr(textOpen, 'font-size', newFs);
      newTextOpen = setAttr(newTextOpen, 'font-weight', '800');
      newTextOpen = setAttr(newTextOpen, 'x', round1(origX + 8));
      newTextOpen = setAttr(newTextOpen, 'y', textY);
      newTextOpen = mergeInlineStyle(newTextOpen, {
        fill: isDark ? '#fbbf24' : '#b45309',
      });

      return groupXml
        .replace(rectM[0], rectTag)
        .replace(textM[0], `${newTextOpen}${content}</text>`);
    },
  );

  // 2. Sequence segment headers
  out = replaceBalancedGroups(
    out,
    (open) => /data-graph-role="segment-label"/.test(open),
    (groupXml) => {
      const rectM = groupXml.match(/<rect\b[^>]*>/);
      const textM = groupXml.match(/<text\b([^>]*)>([\s\S]*?)<\/text>/);
      if (!rectM || !textM) return groupXml;

      let rectTag = rectM[0];
      const origX = getNumAttr(rectTag, 'x', 0);
      const origY = getNumAttr(rectTag, 'y', 0);
      const origW = getNumAttr(rectTag, 'width', 0);
      const origH = getNumAttr(rectTag, 'height', 18);

      const textOpen = `<text${textM[1]}>`;
      const content = textM[2];
      const origFs = getNumAttr(textOpen, 'font-size', 9);
      const newFs = round1(lerpTarget(origFs, 14.5, k));

      const newH = Math.max(origH, Math.ceil(newFs + 8));
      const newY = round1(Math.max(vy + 2, origY - (newH - origH) * 0.85));
      const newW = Math.max(origW, Math.ceil(textEmWidth(content) * newFs + 20));
      const textY = round1(newY + newH * 0.73);

      const blueFill = isDark ? 'rgba(59, 130, 246, 0.24)' : 'rgba(59, 130, 246, 0.14)';
      const blueStroke = isDark ? 'rgba(96, 165, 250, 0.50)' : 'rgba(37, 99, 235, 0.40)';
      rectTag = setAttr(rectTag, 'y', newY);
      rectTag = setAttr(rectTag, 'width', newW);
      rectTag = setAttr(rectTag, 'height', newH);
      rectTag = setAttr(rectTag, 'rx', 5);
      rectTag = mergeInlineStyle(rectTag, {
        fill: blueFill,
        stroke: blueStroke,
        'stroke-width': '1px',
        rx: '5px',
      });

      let newTextOpen = setAttr(textOpen, 'font-size', newFs);
      newTextOpen = setAttr(newTextOpen, 'font-weight', '750');
      newTextOpen = setAttr(newTextOpen, 'x', round1(origX + 8));
      newTextOpen = setAttr(newTextOpen, 'y', textY);
      newTextOpen = mergeInlineStyle(newTextOpen, {
        fill: isDark ? '#93c5fd' : '#1e40af',
      });

      return groupXml
        .replace(rectM[0], rectTag)
        .replace(textM[0], `${newTextOpen}${content}</text>`);
    },
  );

  return out;
}

function scaleWorkflowPhasesAndLanes(svg, k) {
  // Phase chips: <rect ... class="c-mask phase-chip"/> followed immediately by <text ...>...</text>
  let out = svg.replace(
    /(<rect\b[^>]*class="[^"]*\bphase-chip\b[^"]*"[^>]*\/>)(\s*)(<text\b[^>]*>[\s\S]*?<\/text>)/g,
    (full, rectTag, ws, textEl) => {
      const textM = textEl.match(/^(<text\b[^>]*>)([\s\S]*?)(<\/text>)$/);
      if (!textM) return full;
      const origX = getNumAttr(rectTag, 'x', 0);
      const origY = getNumAttr(rectTag, 'y', 0);
      const origW = getNumAttr(rectTag, 'width', 80);
      const origH = getNumAttr(rectTag, 'height', 16);
      const cx = origX + origW / 2;
      const cy = origY + origH / 2;

      const origFs = getNumAttr(textM[1], 'font-size', 8);
      const newFs = round1(lerpTarget(origFs, 13.0, k));
      const newW = Math.max(origW, Math.ceil(textEmWidth(textM[2]) * newFs + 22));
      const newH = Math.max(origH, Math.ceil(newFs + 8));
      const newX = round1(cx - newW / 2);
      const newY = round1(cy - newH / 2);
      const textY = round1(newY + newH * 0.72);
      const rx = Math.round(newH / 2);

      let newRect = setAttr(rectTag, 'x', newX);
      newRect = setAttr(newRect, 'y', newY);
      newRect = setAttr(newRect, 'width', newW);
      newRect = setAttr(newRect, 'height', newH);
      newRect = setAttr(newRect, 'rx', rx);
      newRect = mergeInlineStyle(newRect, { rx: `${rx}px` });

      let newTextOpen = setAttr(textM[1], 'font-size', newFs);
      newTextOpen = setAttr(newTextOpen, 'font-weight', '700');
      newTextOpen = setAttr(newTextOpen, 'y', textY);

      return `${newRect}${ws}${newTextOpen}${textM[2]}</text>`;
    },
  );

  // Lane titles following <rect ... class="c-lane" .../>
  out = out.replace(
    /(<rect\b[^>]*class="[^"]*\bc-lane\b[^"]*"[^>]*\/>)(\s*)(<text\b[^>]*>[\s\S]*?<\/text>)/g,
    (full, laneRect, ws, textEl) => {
      const textM = textEl.match(/^(<text\b[^>]*>)([\s\S]*?)(<\/text>)$/);
      if (!textM) return full;
      const origFs = getNumAttr(textM[1], 'font-size', 10);
      const origY = getNumAttr(textM[1], 'y', 0);
      const newFs = round1(lerpTarget(origFs, 15.0, k));
      let newTextOpen = setAttr(textM[1], 'font-size', newFs);
      newTextOpen = setAttr(newTextOpen, 'font-weight', '750');
      if (origY > 2) newTextOpen = setAttr(newTextOpen, 'y', round1(origY - 2));
      return `${laneRect}${ws}${newTextOpen}${textM[2]}</text>`;
    },
  );

  return out;
}

function edgePillStyle(textClass, isDark, isSequenceMsg = false) {
  if (/t-edge-emphasis/.test(textClass)) {
    return {
      fill: isDark
        ? (isSequenceMsg ? 'rgba(6, 78, 59, 0.92)' : 'rgba(16, 185, 129, 0.22)')
        : (isSequenceMsg ? 'rgba(236, 253, 245, 0.95)' : 'rgba(16, 185, 129, 0.14)'),
      stroke: isDark ? 'rgba(52, 211, 153, 0.50)' : 'rgba(5, 150, 105, 0.45)',
    };
  }
  if (/t-edge-security/.test(textClass)) {
    return {
      fill: isDark
        ? (isSequenceMsg ? 'rgba(136, 19, 55, 0.92)' : 'rgba(244, 63, 94, 0.22)')
        : (isSequenceMsg ? 'rgba(255, 241, 242, 0.95)' : 'rgba(244, 63, 94, 0.14)'),
      stroke: isDark ? 'rgba(251, 113, 133, 0.50)' : 'rgba(225, 29, 72, 0.45)',
    };
  }
  if (/t-edge-dashed/.test(textClass)) {
    return {
      fill: isDark
        ? (isSequenceMsg ? 'rgba(76, 29, 149, 0.92)' : 'rgba(139, 92, 246, 0.22)')
        : (isSequenceMsg ? 'rgba(245, 243, 255, 0.95)' : 'rgba(124, 58, 237, 0.14)'),
      stroke: isDark ? 'rgba(167, 139, 250, 0.50)' : 'rgba(124, 58, 237, 0.45)',
    };
  }
  return {
    fill: isDark ? 'rgba(30, 41, 59, 0.94)' : 'rgba(248, 250, 252, 0.95)',
    stroke: isDark ? 'rgba(100, 116, 139, 0.55)' : 'rgba(148, 163, 184, 0.50)',
  };
}

function transformSingleEdgeLabelGroup(groupXml, { vx, vw, k, isDark, isSequenceMsg }) {
  const rectM = groupXml.match(/<rect\b[^>]*class="[^"]*\bc-mask\b[^"]*"[^>]*>/);
  const textM = groupXml.match(/<text\b([^>]*)>([\s\S]*?)<\/text>/);
  if (!rectM || !textM) return groupXml;

  let rectTag = rectM[0];
  const origX = getNumAttr(rectTag, 'x', 0);
  const origY = getNumAttr(rectTag, 'y', 0);
  const origW = getNumAttr(rectTag, 'width', 40);
  const origH = getNumAttr(rectTag, 'height', 14);
  const cx = origX + origW / 2;
  const cy = origY + origH / 2;

  const textOpen = `<text${textM[1]}>`;
  const content = textM[2];
  const origFs = getNumAttr(textOpen, 'font-size', 8.5);
  const isTightWorkflow = origFs < 8.8;
  const target = isTightWorkflow ? 9.5 : 13.5;
  let newFs = lerpTarget(origFs, target, k);
  const units = Math.max(1, textEmWidth(content));

  let newW = Math.max(origW, Math.ceil(units * newFs + (isTightWorkflow ? 10 : 18)));
  if (isTightWorkflow) {
    const maxW = Math.max(origW + 6, origW * 1.15);
    if (newW > maxW) {
      newW = Math.ceil(maxW);
      newFs = Math.max(origFs, Math.min(newFs, (newW - 8) / units));
    }
  }
  newFs = round1(newFs);

  const newH = Math.max(origH, Math.ceil(newFs + 7));
  const newX = round1(Math.max(vx + 4, Math.min(cx - newW / 2, vx + vw - newW - 4)));
  const newY = round1(isSequenceMsg ? (origY - (newH - origH)) : (cy - newH / 2));
  const newCx = round1(newX + newW / 2);
  const origTextX = getNumAttr(textOpen, 'x', cx);
  const textX = round1(origTextX + (newCx - cx));
  const textY = round1(newY + newH * 0.72);

  const { fill, stroke } = edgePillStyle(getAttr(textOpen, 'class') || '', isDark, isSequenceMsg);
  rectTag = setAttr(rectTag, 'x', newX);
  rectTag = setAttr(rectTag, 'y', newY);
  rectTag = setAttr(rectTag, 'width', newW);
  rectTag = setAttr(rectTag, 'height', newH);
  rectTag = setAttr(rectTag, 'rx', 5);
  rectTag = mergeInlineStyle(rectTag, {
    fill,
    stroke,
    'stroke-width': '0.9px',
    rx: '5px',
  });

  let newTextOpen = setAttr(textOpen, 'font-size', newFs);
  newTextOpen = setAttr(newTextOpen, 'font-weight', '700');
  newTextOpen = setAttr(newTextOpen, 'x', textX);
  newTextOpen = setAttr(newTextOpen, 'y', textY);

  return groupXml
    .replace(rectM[0], rectTag)
    .replace(textM[0], `${newTextOpen}${content}</text>`);
}

function scaleEdgeLabels(svg, { vx, vw, k, theme }) {
  const isDark = theme === 'dark';

  // 1. Direct edge label groups in architecture / workflow
  let out = replaceBalancedGroups(
    svg,
    (open) => /\bdata-edge-from="/.test(open) && /data-detail="context"/.test(open),
    (groupXml) => transformSingleEdgeLabelGroup(groupXml, { vx, vw, k, isDark, isSequenceMsg: false }),
  );

  // 2. Sequence message groups wrapping a <path> and an inner <g data-detail="context">
  out = replaceBalancedGroups(
    out,
    (open) => /\bdata-edge-from="/.test(open) && !/data-detail="context"/.test(open),
    (outerGroup) => replaceBalancedGroups(
      outerGroup,
      (innerOpen) => /data-detail="context"/.test(innerOpen),
      (innerGroup) => transformSingleEdgeLabelGroup(innerGroup, { vx, vw, k, isDark, isSequenceMsg: true }),
    ),
  );

  return out;
}

function shiftSvgElementX(elXml, dx) {
  if (Math.abs(dx) < 0.05) return elXml;
  let shifted = elXml.replace(/\bx="([-0-9.]+)"/, (_, val) => `x="${round1(Number(val) + dx)}"`);
  shifted = shifted.replace(/\bx1="([-0-9.]+)"/, (_, val) => `x1="${round1(Number(val) + dx)}"`);
  shifted = shifted.replace(/\bx2="([-0-9.]+)"/, (_, val) => `x2="${round1(Number(val) + dx)}"`);
  if (/^<path\b/.test(shifted)) {
    shifted = shifted.replace(/\bd="([^"]+)"/, (_, d) => {
      const nextD = d.replace(/([ML])\s*([-0-9.]+)\s+([-0-9.]+)/g, (__, cmd, x, y) => (
        `${cmd} ${round1(Number(x) + dx)} ${y}`
      ));
      return `d="${nextD}"`;
    });
  }
  return shifted;
}

function scaleAndReflowLegend(svg, { vx, vw, k }) {
  return replaceBalancedGroups(
    svg,
    (open) => /\bdata-legend=""/.test(open),
    (legendXml) => {
      // Boost legend heading <text> directly inside <g data-legend="">
      let out = legendXml.replace(
        /(<g\b[^>]*data-legend=""[^>]*>\s*)(<text\b([^>]*)>([\s\S]*?)<\/text>)/,
        (_, prefix, textEl, attrs, content) => {
          const origFs = getNumAttr(`<text${attrs}>`, 'font-size', 12);
          const newFs = round1(lerpTarget(origFs, 15.5, k));
          let open = setAttr(`<text${attrs}>`, 'font-size', newFs);
          open = setAttr(open, 'font-weight', '700');
          return `${prefix}${open}${content}</text>`;
        },
      );

      // Parse legend items
      const itemGroups = [];
      replaceBalancedGroups(
        out,
        (open) => /\bdata-legend-semantic-kind="/.test(open),
        (itemXml) => {
          const openM = itemXml.match(/^<g\b[^>]*>/);
          const textM = itemXml.match(/<text\b([^>]*)>([\s\S]*?)<\/text>/);
          if (!openM || !textM) return itemXml;
          const origX = getNumAttr(openM[0], 'data-legend-x', getNumAttr(`<text${textM[1]}>`, 'x', 40) - 22);
          const baseline = getNumAttr(openM[0], 'data-legend-baseline', getNumAttr(`<text${textM[1]}>`, 'y', 0));
          const textX = getNumAttr(`<text${textM[1]}>`, 'x', origX + 22);
          const swatchSpan = Math.max(16, textX - origX);
          const origFs = getNumAttr(`<text${textM[1]}>`, 'font-size', 10);
          itemGroups.push({
            raw: itemXml,
            openTag: openM[0],
            textM,
            origX,
            baseline,
            swatchSpan,
            origFs,
            content: textM[2],
            units: Math.max(1, textEmWidth(textM[2])),
          });
          return itemXml;
        },
      );

      if (!itemGroups.length) return out;

      // Group items into rows by baseline (±4px)
      const rows = [];
      for (const item of itemGroups) {
        let row = rows.find((r) => Math.abs(r.baseline - item.baseline) <= 4);
        if (!row) {
          row = { baseline: item.baseline, items: [] };
          rows.push(row);
        }
        row.items.push(item);
      }

      const itemGap = 16;
      const minStartX = Math.min(...itemGroups.map((i) => i.origX));
      const availRowW = Math.max(240, vw - (minStartX - vx) - 24);
      const targetFs = lerpTarget(itemGroups[0].origFs, 12.5, k);

      // Compute uniform max font size that fits every row cleanly
      let rowFs = targetFs;
      for (const row of rows) {
        const fixedW = row.items.reduce((acc, it) => acc + it.swatchSpan, 0)
          + itemGap * Math.max(0, row.items.length - 1);
        const totalUnits = row.items.reduce((acc, it) => acc + it.units, 0);
        if (fixedW + totalUnits * rowFs > availRowW && totalUnits > 0) {
          rowFs = Math.min(rowFs, (availRowW - fixedW) / totalUnits);
        }
      }
      rowFs = round1(Math.max(itemGroups[0].origFs, rowFs));

      const replacements = new Map();
      for (const row of rows) {
        row.items.sort((a, b) => a.origX - b.origX);
        let cursorX = row.items[0].origX;
        for (const item of row.items) {
          const dx = cursorX - item.origX;
          let updatedItem = item.raw.replace(/<[^>]+>/g, (tag) => {
            if (/^<(rect|path|line)\b/.test(tag)) return shiftSvgElementX(tag, dx);
            return tag;
          });
          const textOpen = `<text${item.textM[1]}>`;
          let newTextOpen = setAttr(textOpen, 'font-size', rowFs);
          newTextOpen = setAttr(newTextOpen, 'font-weight', '550');
          newTextOpen = shiftSvgElementX(newTextOpen, dx);
          updatedItem = updatedItem.replace(item.textM[0], `${newTextOpen}${item.content}</text>`);
          const itemW = Math.ceil(item.swatchSpan + item.units * rowFs);
          updatedItem = updatedItem.replace(
            item.openTag,
            setAttr(setAttr(item.openTag, 'data-legend-x', round1(cursorX)), 'data-legend-width', itemW),
          );
          replacements.set(item.raw, updatedItem);
          cursorX += itemW + itemGap;
        }
      }

      for (const [origItem, nextItem] of replacements) {
        out = out.replace(origItem, nextItem);
      }
      return out;
    },
  );
}

function applyAdaptiveTypography(svg, { theme, rawSizes = false }) {
  if (rawSizes) return svg;
  const vbMatch = svg.match(/\bviewBox="([^"]+)"/);
  if (!vbMatch) return svg;
  const parts = vbMatch[1].trim().split(/[\s,]+/).map(Number);
  if (parts.length !== 4 || !parts.every(Number.isFinite)) return svg;
  const [vx, vy, vw] = parts;
  const k = Math.max(0, Math.min(1, (vw - 520) / 480));
  if (k <= 0.05) return svg;

  let out = scaleNodeCards(svg, k);
  out = scaleBoundaryAndSegmentHeaders(out, { vy, k, theme });
  out = scaleWorkflowPhasesAndLanes(out, k);
  out = scaleEdgeLabels(out, { vx, vw, k, theme });
  out = scaleAndReflowLegend(out, { vx, vw, k });
  return out;
}

function applyPublicationPolish(bakedSvg, { theme, transparentBg = false, rawSizes = false }) {
  let svg = bakedSvg;

  // 1. Prioritize CJK-capable font fallback alongside JetBrains Mono for Typst/Word/Inkscape.
  svg = svg.replace(
    /svg\s*\{\s*font-family:\s*[^;]+;\s*\}/,
    `svg { font-family: ${CJK_FONT_FALLBACK}; }`,
  );

  // 2. Remove unused custom-property variable declaration block emitted by bakeSvg;
  //    all CSS rules and inline styles have already been resolved to concrete values.
  svg = svg.replace(
    new RegExp(`\\nsvg\\[data-theme="${theme}"\\]\\s*\\{[^}]*\\}`, 'g'),
    '',
  );

  // 3. Optionally drop the full-canvas background rect for transparent document embedding.
  if (transparentBg) {
    svg = svg.replace(/<rect class="archify-bake-background"[^>]*\/>/, '');
  }

  // 4. Strip interactive viewer-only attributes from <g> elements without altering geometry.
  svg = svg.replace(/<g\b[^>]*>/g, (openTag) => openTag
    .replace(/\s+tabindex="[^"]*"/g, '')
    .replace(/\s+role="button"/g, '')
    .replace(/\s+aria-pressed="[^"]*"/g, ''));

  // 5. Apply width-budgeted adaptive print typography scaling & frosted badge expansion.
  svg = applyAdaptiveTypography(svg, { theme, rawSizes });

  // 6. Self-check assertions: zero unresolved var(--...) or color-mix(...), keep license metadata.
  if (/var\(--/i.test(svg)) {
    throw new Error('export-clean-svg: emitted SVG still contains unresolved var(--...) references');
  }
  if (/color-mix\(/i.test(svg)) {
    throw new Error('export-clean-svg: emitted SVG still contains uncompiled color-mix(...) expressions');
  }
  if (!svg.includes('id="archify-software-notices"')) {
    throw new Error('export-clean-svg: missing required archify-software-notices metadata');
  }

  return svg;
}

/**
 * Convert a finalized Archify HTML artifact into a publication-grade clean SVG.
 * @param {string} htmlPath
 * @param {string} [outputSvgPath]
 * @param {'light'|'dark'|{theme?: 'light'|'dark', preset?: string, transparentBg?: boolean, rawSizes?: boolean}} [themeOrOptions='light']
 * @returns {Promise<string>}
 */
export async function exportCleanSvg(htmlPath, outputSvgPath, themeOrOptions = 'light') {
  const opts = typeof themeOrOptions === 'string'
    ? { theme: themeOrOptions }
    : (themeOrOptions || {});
  const theme = opts.theme || 'light';
  const transparentBg = Boolean(opts.transparentBg);
  const rawSizes = Boolean(opts.rawSizes);

  if (!BAKE_THEMES.includes(theme)) {
    throw new Error(`Invalid theme "${theme}". Expected one of: ${BAKE_THEMES.join(', ')}`);
  }
  if (opts.preset !== undefined && !BAKE_PRESETS.includes(opts.preset)) {
    throw new Error(`Invalid preset "${opts.preset}". Expected one of: ${BAKE_PRESETS.join(', ')}`);
  }

  const htmlAbs = path.resolve(htmlPath);
  if (!fs.existsSync(htmlAbs) || !fs.statSync(htmlAbs).isFile()) {
    throw new Error(`Input HTML file not found: ${htmlAbs}`);
  }

  const targetSvg = outputSvgPath || htmlAbs.replace(/\.html$/i, '.clean.svg');
  const html = fs.readFileSync(htmlAbs, 'utf8');
  const rawSvg = extractCanonicalSvg(html);
  const resolvedPreset = opts.preset || authoredPreset(rawSvg) || 'classic';
  const styles = loadViewerStyles();

  const baked = bakeSvg(rawSvg, {
    theme,
    preset: resolvedPreset,
    styles,
  });
  const cleanSvg = applyPublicationPolish(baked, { theme, transparentBg, rawSizes });

  writeFileAtomically(targetSvg, cleanSvg);

  const viewBoxMatch = cleanSvg.match(/\bviewBox="([^"]+)"/);
  const viewBox = viewBoxMatch ? viewBoxMatch[1] : 'unknown';
  const bytes = Buffer.byteLength(cleanSvg, 'utf8');
  console.log(`Exported ${targetSvg} (${bytes} B, viewBox=${viewBox}, theme=${theme}, preset=${resolvedPreset})`);
  return cleanSvg;
}

function parseCliArgs(argv) {
  const positionals = [];
  const options = { transparentBg: false, rawSizes: false };
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (arg === '--transparent-bg') {
      options.transparentBg = true;
    } else if (arg === '--raw-sizes') {
      options.rawSizes = true;
    } else if (arg === '--preset') {
      options.preset = argv[i + 1];
      if (!options.preset) throw new Error('--preset requires a value');
      i += 1;
    } else if (arg.startsWith('--preset=')) {
      options.preset = arg.slice('--preset='.length);
    } else if (arg === '-h' || arg === '--help') {
      options.help = true;
    } else if (arg.startsWith('-')) {
      throw new Error(`Unknown option: ${arg}`);
    } else {
      positionals.push(arg);
    }
  }
  return { positionals, options };
}

async function runCli() {
  const { positionals, options } = parseCliArgs(process.argv.slice(2));
  if (options.help) {
    console.log('Usage: node export-clean-svg.mjs <input.html> [output.clean.svg] [light|dark] [--preset <preset>] [--transparent-bg] [--raw-sizes]');
    return;
  }

  if (positionals.length > 0) {
    const [inputHtml, maybeSecond, maybeThird] = positionals;
    let outputSvg;
    let theme = 'light';
    if (maybeSecond && BAKE_THEMES.includes(maybeSecond) && !maybeThird) {
      theme = maybeSecond;
    } else {
      outputSvg = maybeSecond;
      if (maybeThird) theme = maybeThird;
    }
    await exportCleanSvg(inputHtml, outputSvg, { ...options, theme });
    return;
  }

  const defaultDir = path.resolve(process.cwd(), 'docs/figures');
  if (!fs.existsSync(defaultDir)) {
    console.log('Usage: node export-clean-svg.mjs <input.html> [output.clean.svg] [light|dark] [--preset <preset>] [--transparent-bg] [--raw-sizes]');
    return;
  }

  const files = fs.readdirSync(defaultDir)
    .filter((name) => name.endsWith('.html') && !name.includes('.clean') && !name.includes('.visual-check'))
    .sort();
  if (!files.length) {
    console.log(`No HTML diagrams found in ${defaultDir}`);
    return;
  }
  for (const name of files) {
    const inPath = path.join(defaultDir, name);
    const outPath = path.join(defaultDir, name.replace(/\.html$/i, '.clean.svg'));
    await exportCleanSvg(inPath, outPath, { ...options, theme: 'light' });
  }
}

const isEntrypoint = Boolean(
  process.argv[1]
  && fs.realpathSync(process.argv[1]) === fs.realpathSync(fileURLToPath(import.meta.url)),
);
if (isEntrypoint) {
  runCli().catch((err) => {
    console.error(err.message || String(err));
    process.exitCode = 1;
  });
}
