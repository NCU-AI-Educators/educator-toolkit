# 平面设计工作室型汇报与插图技能 (Slide Art Director)

> **摆脱千篇一律的圆角卡片套壳与硬塞字数产生的电报腔，打造正式场合可直接交付的高审美汇报 PPTX 与教材矢量插图**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg)](https://www.python.org/)
[![Engine](https://img.shields.io/badge/Engine-Playwright%20%2B%20python--pptx-0D9488.svg)](https://playwright.dev/)
[![License](https://img.shields.io/badge/license-AGPL%20v3-blue.svg)](../../README.md)

---

## 📖 技能定位与选型对比

传统 AI 演示文稿管线容易陷入三类退化：**共享卡片 CSS 导致全册十几页长成同一个模具**、**强加硬字数上限逼出各种生造缩略词**、**讲者备注只有干瘪提纲无法开口演讲**。

**Slide Art Director** 采用**轻量物理安全网 + 工作室贴墙审稿**理念，从机制上解放构图创意并守护工程准确度：

| 对比维度 | `md2slide`（快速排版流水线） | `slide-art-director`（精品视觉工坊） |
| :--- | :--- | :--- |
| **核心适用场景** | 日常例会、周会草稿、长文快速转讲义 | **甲方技术方案评审、结题答辩、架构培训图集、教材专著插图** |
| **信息组织方式** | 按源文档章节切片，追求快与稳 | **单上下文 MECE 归属矩阵**，划清每页唯一主旨与排除项 |
| **版面构图策略** | 统一学术模板与标准版式 | **严禁共享卡片模板 CSS**，按页选用剖面、雷达、状态机、三线表等异构范式 |
| **质量门禁机制** | 基础结构核对 | **纯物理零溢出检查 + Contact Sheet 缩略图墙审稿 + `--dump-copy` 人话通读** |
| **讲者备注标准** | 常规概要要点 | **强制第一人称连续口语逐字稿（支持 `--strict-verbatim` 自动校验）** |

---

## ✨ 核心工作机制

1. **视觉异构化与零模板套壳**：不抽取 `.zone` / `.step-card` 共享框体样式表，每页依据内容语义独立构图（不对称深浅分栏、杂志分割线导览、工程剖面矢量图、同心雷达、状态机、算法分布图、甘特时间轴与三线表），相邻两页零撞型。
2. **三大交付模式（支持混排）**：覆盖 **模式 A（`python-pptx` 原生文字表格 + HTML/SVG 主图混合）**、**模式 B（`1280×720 @2x` 全幅 2K 信息图画册）** 与 **模式 C（数字教材/白皮书独立插图与源码）**。
3. **纯物理安全网与正式工程书面语审校**：
   - `render_and_gate.py` 默认仅检查画布尺寸一致性、零滚动溢出、零裁切和可读底线字号（`--min-font 12.5`，可选 `--min-body-font`、`--max-hanzi`），不再设置僵化字数上限来逼迫模型剪词造词；
   - 通过 `--dump-copy` 导出全册纯文本清样后，对照 [视觉语法与审稿规范](./references/visual-grammar-and-critique.md) 进行母语通读审校，严格清理两类表达失范：
     - **截尾生造缩略词**：禁止为塞进角标或窄列强行生造 `必决`、`待锁`、`三进度`、`粉尘码`、`零损无错`、`剥地面`、`撞架`、`停障`、`丢锁` 等残词，写不下时应微调列宽或删减次要定语并保留完整工程术语（如 `需在联调前确认`、`待审定清单`、`地面分离`、`擦碰货架`）；
     - **会议口语与过度包装黑话**：禁止出现 `拍板` / `拍板要点`（改用 `审议确认` / `待确认方案`）、`收口`、`敲定`、`顺带修正`、`不飞红线`（改用 `禁飞场景`）、`双契约` / `跨界交互`（改用 `两项接口规范` / `接口对接`）、`全绿自检门禁` / `对账闸门`、`能力底座`、`刻度尺` 及泛滥的 `硬指标` / `硬保障` / `零 LLM` / `高鲁棒`；
   - 可按需配合 [purify_master_5layers.py](../lecture-n06-content-purifier/scripts/purify_master_5layers.py) 对导出的 `copy_audit.txt` 做交叉语态扫描。
4. **内置 Contact Sheet 贴墙审稿**：`render_and_gate.py --contact-sheet` 自动将全册 PNG 拼接成高清缩略图墙（默认 4 列深底画板），先以设计总监视角俯瞰全册节奏、否决同质卡片页，再逐页看高清大图消除压线与孤字。
5. **第一人称口语逐字稿与 OOXML 兼容性闭环**：`pack_pptx.py` 内置连续逐字稿校验（`--strict-verbatim`）及 OOXML 元数据标准化（自动写准 `docProps/app.xml` 页数与 16:9 标识、补齐 `notesMasterIdLst` 与 `grpSpPr/a:xfrm`、生成真实封面缩略图，并在 `verify` 中强门禁拦截微信/移动端预览空白风险），确保成品在各类终端均可可靠预览与脱稿汇报。

---

## 🧭 五步设计工作室流程

1. **Phase I（唯一用户确认闸门）**：通读源稿完成 **Step 1（MECE 信息归属矩阵）+ Step 2（品牌色板 Token）+ Step 3（逐页异构创意提案）**，输出《设计简报》待用户确认。
2. **Phase II（精绘、贴墙审稿与打包交付）**：
   - **Step 4 自由画布精绘与逐字稿编写**：编写独立 HTML+SVG 页面并整理全册第一人称逐字稿清单 `manifest.json`（或模式 A 组装脚本）。
   - **Step 5 物理门禁、贴墙审稿与终验**：运行 `render_and_gate.py` 生成高清图、`contact_sheet.png` 与 `copy_audit.txt` ➔ 先看 `contact_sheet.png` 检查全册多样性 ➔ 通读 `copy_audit.txt` 排查生造简称 ➔ 逐页查看单张 PNG 修掉穿线/孤字 ➔ 调用 `pack_pptx.py` 打包与终验。

---

## 📂 技能包目录结构

```text
skills/slide-art-director/
├── SKILL.md                               # Agent 技能主规范与轻量五步工作流
├── README.md                              # 本文档（理念、功能与 CLI 速查）
├── references/
│   ├── design-brief-template.md           # Phase I 《设计简报》模板与自检清单
│   ├── visual-grammar-and-critique.md     # 色板 Token、视觉范式词典与贴墙审稿规范
│   └── hybrid-pptx-guide.md               # 模式 A 混合可编辑 PPTX 与模式 C 教材插图指南
└── scripts/
    ├── render_and_gate.py                 # Playwright 2K 渲染、物理溢出门禁、清样与 Contact Sheet 生成
    └── pack_pptx.py                       # PPTX 打包、OOXML 标准化修复 (repair)、逐字稿与兼容性终验
```

---

## 🚀 本地 CLI 参考

### 关键参数速查

| 脚本 | 常用参数 | 作用说明 |
| :--- | :--- | :--- |
| `render_and_gate.py` | `--width 1280 --height 720 --scale 2` | 锁定 16:9 2K 输出尺寸；独立插图可设 `data-width` / `data-height` 并传 `--width 0 --height 0` |
| `render_and_gate.py` | `--min-font 12.5`（可选 `--min-body-font`） | 校核非 SVG 文本与正文区最小可读字号底线 |
| `render_and_gate.py` | `--contact-sheet <png> --contact-cols 4` | 导出全册缩略图墙用于整体节奏与版式多样性审稿 |
| `render_and_gate.py` | `--dump-copy <txt>` | 导出逐页纯文本清样用于正式工程语态通读（`--strict-copy` 仅作兼容保留） |
| `pack_pptx.py pack` | `--strict-verbatim --min-note-chars 180` | 校验并写入第一人称连续口语逐字稿，拦截提纲与列表体 |
| `pack_pptx.py pack` | `--audit-forbidden "<关键词>"` | 扫描页面与逐字稿中的敏感词、内部代号或非公开人员信息 |
| `pack_pptx.py` | `--max-aspect-distortion 0.03` | 校核嵌入图片的宽高比零畸变（默认阈值 `3%`） |
| `pack_pptx.py repair` | `--pptx <path> --title "<标题>"` | 无损修复既有 PPTX 的 `app.xml` 页数、16:9 标识、缩略图与节点规范（保留原图与备注） |

### 环境检查（务必使用系统 `python3`）
```bash
python3 -c "import pptx, playwright, PIL; print('OK')"
```

### 1. 2K 渲染、物理门禁、文本清样与 Contact Sheet 导出
```bash
python3 skills/slide-art-director/scripts/render_and_gate.py \
  --src .agents/scratch/my_deck/src \
  --out .agents/scratch/my_deck/figures \
  --width 1280 --height 720 --scale 2 \
  --dump-copy .agents/scratch/my_deck/copy_audit.txt \
  --contact-sheet .agents/scratch/my_deck/contact_sheet.png \
  --contact-cols 4 \
  --report .agents/scratch/my_deck/gate_report.json
```
*注：非 16:9 的局部插图在 `#capture-target` 上标明 `data-width` / `data-height` 并传入 `--width 0 --height 0` 即可。*

### 2. 全幅图集打包与终验（含逐字稿与禁用词核查）
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py pack \
  --manifest .agents/scratch/my_deck/manifest.json \
  --figures-dir .agents/scratch/my_deck/figures \
  --out output/汇报演示_正式版.pptx \
  --min-note-chars 180 \
  --strict-verbatim \
  --audit-forbidden "内部代号,敏感词"
```

### 3. 无损修复既有 PPTX 的微信/移动端预览兼容性
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py repair \
  --pptx output/汇报演示_正式版.pptx \
  --title "项目技术方案汇报" \
  --strict-verbatim
```

### 4. 任意 PPTX（含模式 A）独立终验
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py verify \
  --pptx output/汇报演示_正式版.pptx \
  --expected-slides 21 \
  --strict-verbatim
```

---

## 📜 开源协议

本项目脚本部分采用 **AGPL v3** 协议，技能文档遵循 **CC BY-NC-SA 4.0** 协议。
南昌大学 AI 赋能教学团队 (NCU-AI-Educators) 出品。
