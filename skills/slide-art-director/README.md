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
3. **不设硬字数卡尺与静态词黑名单**：`render_and_gate.py` 默认只检查尺寸一致性、零滚动溢出、零裁切和可读底线字号（`12.5px`），消除模型因担心超限而砍词尾、造黑话的诱因；文案质量通过 `--dump-copy` 导出纯文本做语义人话通读来把关。
4. **内置 Contact Sheet 贴墙审稿**：`render_and_gate.py --contact-sheet` 自动将全册 PNG 拼接成高清缩略图墙（默认 4 列深底画板），先以设计总监视角俯瞰全册节奏、否决同质卡片页，再逐页看高清大图消除压线与孤字。
5. **第一人称口语逐字稿闭环**：`pack_pptx.py` 内置连续逐字稿校验（`--strict-verbatim`），拦截 `1./2.` 与项目符号提纲，确保每页都能直接拿来现场脱稿汇报或配音。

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
    └── pack_pptx.py                       # PPTX 打包、纵横比畸变校验、逐字稿与禁用词终验
```

---

## 🚀 本地 CLI 参考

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

### 3. 任意 PPTX（含模式 A）独立终验
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py verify \
  --pptx output/汇报演示_正式版.pptx \
  --expected-slides 19 \
  --strict-verbatim
```

---

## 📜 开源协议

本项目脚本部分采用 **AGPL v3** 协议，技能文档遵循 **CC BY-NC-SA 4.0** 协议。
南昌大学 AI 赋能教学团队 (NCU-AI-Educators) 出品。
