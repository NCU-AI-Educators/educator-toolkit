# 平面设计工作室型汇报与插图技能 (Slide Art Director)

> **告别千篇一律的卡片套壳与 AI 电报腔，打造正式场合可直接交付的高审美汇报 PPTX 与教材矢量插图**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg)](https://www.python.org/)
[![Engine](https://img.shields.io/badge/Engine-Playwright%20%2B%20python--pptx-0D9488.svg)](https://playwright.dev/)
[![License](https://img.shields.io/badge/license-AGPL%20v3-blue.svg)](../../README.md)

---

## 📖 技能定位与选型对比

在日常使用 AI 生成演示文稿时，传统的自动化流水线往往存在四大顽疾：**跨页内容反复车轱辘话、每页机械套用“标题 + 3 张卡片”模板、为了塞进窄框生造截肢缩略词、以及讲者备注只给干瘪的提纲要点**。

**Slide Art Director** 定位为**正式场合精品视觉工坊**，通过主推理模型统筹规划与精绘，彻底根治上述退化问题：

| 对比维度 | `md2slide`（快速排版流水线） | `slide-art-director`（精品视觉工坊） |
| :--- | :--- | :--- |
| **核心适用场景** | 日常例会、周会草稿、快速将长文转为演讲幻灯片 | **项目结题答辩、客户/甲方技术方案评审、架构培训图集、数字教材插图** |
| **信息组织方式** | 顺着 Markdown 章节切片，侧重快而稳 | **全局单上下文 MECE 信息归属矩阵**，划定每页唯一核心结论与显式排除项 |
| **视觉构图方式** | 标准学术主题模板 + 常规版式 | **视觉隐喻先于布局**（物理剖面、同心包络、双角色泳道、演进轨道等），相邻页零撞型 |
| **文案与备注标准** | 常规摘要与提纲要点 | **严禁生造截肢缩写 + 强制第一人称口语逐字稿（支持程序硬拦截）** |

---

## ✨ 核心特性

### 1. 五大防退化铁律
- **软件模块化设计（页内高内聚 · 页间低耦合 · 跨页高层次内聚）**：同一上下文通读全稿收敛为 3～5 个宏观逻辑模块，第 02 页设《汇报导览页》；**单页只讲一个完整自洽主题**，用“语义淡色大区 + 显式箭头 + 完整通顺白话”替代拼盘与残缺电报短语，单抽一页无需前后跳转即可独立读懂。
- **视觉去噪与语义流图**：采用纯白画布、顶部细渐变彩条与右上角单模块标签，废除多层卡片套娃与强凑小图标，让视觉大区、物理剖面与流向箭头本身直接交代逻辑，相邻两页构图零雷同。
- **拆页优先于缩字 + 大字阶正式语态**：按 `1280px → 960pt (×0.75)` 折算，画布以 `16–18px`（≥ 12pt）精炼自然白话讲清单一主题（常规页硬上限 **`280` 汉字**、大表 **`340` 汉字**），超限时拆页而非缩字；正式汇报禁用口语化/绝对化设问与生造简称，详细参数与过渡全部沉入第一人称口语逐字稿。
- **单一合并《设计简报》确认闸门**：将 MECE 分镜、视觉色板 Token 与逐页空间构图创意合并为一份可读简报，等待用户一次性拍板后再进入精绘，杜绝反复沟通偏差。
- **主模型亲手精绘 + 双重红笔审稿闭环**：HTML+SVG 自由画布精绘后，依次经过 Playwright 四重程序硬门禁与逐页多模态看图红笔审稿，消除孤字换行、中段空洞与图元碰撞。

### 2. 三大交付模式（支持同册混排）

| 模式 | 名称 | 核心形态与特点 | 典型场景 |
| :---: | :--- | :--- | :--- |
| **模式 A** | **混合精编 PPTX** | 外框标题、章节徽章、解读卡片与三线表由 `python-pptx` 原生可编辑绘制，仅核心机理/拓扑/边界主图嵌入 2K HTML+SVG 高清图（严格校验纵横比零畸变）。 | 会前仍需微调文字数据的结题答辩、验收汇报 |
| **模式 B** | **全幅 2K 信息图画册** | 以 `1280×720 @2x`（`2560×1440`）纯自由画布精绘整页信息图，全幅嵌入 16:9 PPTX 并附完整口语逐字稿。 | 甲方评审画册、新成员入组培训、技术全景挂图 |
| **模式 C** | **数字教材 / 专著独立插图** | 挑出章内最抽象难懂的机理与对比段落，生成风格统一的 `@2x` PNG 与可维护 HTML+SVG 源码，直接回插 Markdown/Typst/Word。 | 数字教材配图升级、技术白皮书与专著插图 |

### 3. 反 AI 生造缩写与自然中文规范
为防止模型在版面受限或消除孤字时偷懒砍词（如把“剩余可飞时间”砍成“余时”、“体积测算”砍成“测容”、“法向量”砍成“法向”、“激光跟踪仪”砍成“跟踪仪”、“全角连字符”砍成“全角符”），技能内置 **三步处置优先级** 与 **双层检查**：
1. 空间不够或超过 `280` 字上限时，优先 **拆页为单主题页** 或 **删整条次要细节下沉讲者备注**，其次 **调宽容器**，再次 **用精炼完整的中文短句重述**（严禁靠缩小字号硬塞）；
2. 仅允许使用原稿已定义或行业公认标准缩写（如 `GPS`、`SLAM`、`MD5`、`API`、`JSON`），严禁生造易混淆术语（如用“双模”代指两类部署环境）及口语化汇报标题（如“拍什么板”“凭什么签字”“怎么不飘”“绝对安全”）；
3. `render_and_gate.py` 默认开启 `--min-font 14`、`--min-body-font 16`、`--max-hanzi 280`（表格页 `340`）、`--min-svgs 1` 与 `--check-copy`（传 `--strict-copy` 硬拦截生造词与非正式汇报语态），配合红笔审稿彻底根除拥挤小字与碎片电报腔。

### 4. 强制口语化逐字稿讲者备注
每页幻灯片均配套 **第一人称、自然口语、带视线引导与翻页过渡句** 的完整逐字稿（封面/封底约 `150–240` 字，正文页约 `300–480` 字），严禁写成 `1./2./3.` 或 `•` 提纲列表体。`pack_pptx.py` 内置 `check_verbatim_notes()` 检查器，支持通过 `--strict-verbatim` 自动拦截提纲体备注，确保拿起来即可直接脱稿汇报或配音。

---

## 🧭 五步设计工作室流程

1. **Phase I（唯一用户确认闸门）**：通读源稿完成 **Step 1（MECE 信息归属矩阵）+ Step 2（视觉语汇 Token）+ Step 3（逐页空间构图创意与去重检验）**，输出《设计简报》供用户确认。
2. **Phase II（精绘、门禁、审稿与交付）**：
   - **Step 4 自由画布精绘与组装**：编写独立 HTML+SVG 源码（遵守 `#capture-target` 尺寸锁死、`>= 16px` 正文 / `>= 14px` 基础字号、`<= 280` 汉字预算、防中段空洞 Flex 规则与零 Emoji 手绘 SVG），生成 `manifest.json`（含口语逐字稿）或模式 A 组装脚本。
   - **Step 5 打样贴墙与双重红笔审稿**：运行 `render_and_gate.py` 执行程序硬门禁 ➔ 用多模态看图逐张核查 6 项视觉红线与人话朗读检验 ➔ 运行 `pack_pptx.py` 打包并终验交付。

---

## 📂 技能包目录结构

```text
skills/slide-art-director/
├── SKILL.md                               # Agent 技能主规范与五步执行流程
├── README.md                              # 本文档（定位、特性与使用说明）
├── references/
│   ├── design-brief-template.md           # Phase I 《设计简报》模板与自检清单
│   ├── visual-grammar-and-critique.md     # 四套视觉 Token、反模板词典、防生造缩写与六查清单
│   └── hybrid-pptx-guide.md               # 模式 A 混合可编辑 PPTX 与模式 C 教材插图指南
└── scripts/
    ├── render_and_gate.py                 # Playwright 2K 渲染、溢出/小字/SVG/生造缩写门禁
    └── pack_pptx.py                       # PPTX 打包、纵横比畸变校验、逐字稿与禁用词终验
```

---

## 💬 智能体调用指南

### 1. 自然语言直接触发
- **正式汇报 / 甲方评审 PPTX**：
  > *“请调用 slide-art-director，基于 `docs/工程技术方案.ssot.md` 制作一套用于甲方评审的高审美幻灯片，先给我《设计简报》确认，每页讲者备注写成可直接口播的逐字稿。”*
- **混合可编辑 PPTX（模式 A）**：
  > *“下周要进行项目结题答辩，请使用 slide-art-director 按模式 A 制作混合精编 PPTX，核心架构图和边界图用 HTML+SVG 精绘，数据表和结论卡用原生可编辑元素。”*
- **教材 / 白皮书配图升级（模式 C）**：
  > *“请用 slide-art-director 通读第 4 章 Markdown，挑出最抽象的 3 个原理概念绘制风格统一的矢量信息插图，并生成回插代码。”*
- **后期局部定向修改**：
  > *“第 06 页太拥挤了，请把次要参数下沉到逐字稿，优化右侧图元间距并重新校验打包。”*

### 2. 斜杠命令调用
```bash
/slide-art-director @docs/工程技术方案.ssot.md 我想和甲方讨论这个方案，请帮我制作成精美的幻灯片
```

---

## 🚀 本地渲染门禁与打包 CLI 参考

### 环境前提
确保使用**系统 `python3`**（已安装 `playwright` 与 `Chromium` 缓存，以及 `python-pptx`；请勿使用 `uv run --with playwright` 以免浏览器版本错配）：
```bash
python3 -c "import pptx, playwright; print('OK')"
```

### 1. 2K 超采样渲染与四重硬门禁（含防生造缩写扫描）
```bash
python3 skills/slide-art-director/scripts/render_and_gate.py \
  --src .agents/scratch/my_deck/src \
  --out .agents/scratch/my_deck/figures \
  --width 1280 --height 720 --scale 2 \
  --min-font 14 --min-body-font 16 --min-svgs 1 \
  --max-hanzi 280 --table-max-hanzi 340 --warn-hanzi 240 --strict-copy \
  --report .agents/scratch/my_deck/gate_report.json
```
*注：若为模式 A 非 16:9 局部主图或模式 C 自定义画幅插图，请在 HTML 根节点设置 `data-width="<W>" data-height="<H>"`，并将 `--width 0 --height 0` 传入脚本。*

### 2. 模式 B 全幅图集打包与终验（含逐字稿与禁用词核查）
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py pack \
  --manifest .agents/scratch/my_deck/manifest.json \
  --figures-dir .agents/scratch/my_deck/figures \
  --out output/汇报演示_正式版.pptx \
  --min-note-chars 180 \
  --strict-verbatim \
  --audit-forbidden "内部代号,敏感词"
```

### 3. 任意 PPTX（模式 A / 模式 B 均适用）独立终验
```bash
python3 skills/slide-art-director/scripts/pack_pptx.py verify \
  --pptx output/汇报演示_正式版.pptx \
  --expected-slides 16 \
  --strict-verbatim
```

---

## 📜 开源协议

本项目脚本部分采用 **AGPL v3** 协议，技能文档遵循 **CC BY-NC-SA 4.0** 协议。
南昌大学 AI 赋能教学团队 (NCU-AI-Educators) 出品。
