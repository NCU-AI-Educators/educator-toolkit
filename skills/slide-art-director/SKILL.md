---
name: slide-art-director
description: >-
  当用户需要制作正式场合高审美汇报 PPTX（项目验收、结题答辩、高层展示，支持原生可编辑文字表格与精绘矢量主图混合架构，或全幅 2K 信息图画册）、
  项目新成员培训与系统架构视觉图集，或为数字教材、专著与 Word 报告绘制高审美、画风统一的矢量信息插图时使用此技能。
  与适合实验室内部例会快速排版的 md2slide 不同，本技能采用「平面设计工作室五步流水线」，彻底去模板化，禁用千篇一律的共享卡片 CSS 壳子，
  通过单一设计简报闸门、按页定制的异构视觉范式、HTML+SVG 自由画布精绘，以及 Contact Sheet 贴墙审稿与全册纯文本通读，确保成品兼具高审美与工程精准度。
---

# slide-art-director —— 平面设计工作室型高审美汇报与插图技能

本技能定位为**正式场合精品视觉工坊**，核心思路是：**释放主模型的平面构图创意，仅用轻量程序锁住物理不溢出，把质量把关交给 Contact Sheet 全册贴墙看图与自然中文通读**。
- **日常内部例会 / 周会草稿 / Markdown 快速转讲义** → 请用 `md2slide`。
- **正式验收汇报 / 甲方评审 / 架构培训图集 / 数字教材插图** → 使用本技能 `slide-art-director`。

---

## 一、 核心设计准则（防止退化为呆板卡片）

1. **严禁共享卡片模板 CSS，按语义定制每页视觉范式**
   - **禁止**抽取全局 `.zone` / `.step-card` 共享样式表把整套 PPTX 变成“顶部彩条 + 右上胶囊 + 淡色大区套白卡片”的四方形阵列。
   - **要求**：共享的仅限于品牌色板、字体栈和页脚基准；每页独立成篇，按内容本质选择差异化构图（非对称深浅编辑版式、极细分割线杂志导览、手绘物理剖面/同心雷达/状态机/算法波形对比图、阶梯甘特时间轴、出版级三线表等），**相邻两页严禁使用相同版式骨架**。
2. **页内高内聚与单页自洽**
   - 每页只讲清楚一个不可分裂的核心结论，所有图元和文字必须共同回答主标题那个问题；不在角落硬贴无关细节。
   - 优先通过 **拆分专题页** 或 **把背景细节下沉至口语化讲者备注** 来控制版面呼吸感。
3. **废除硬字数截断与黑名单，守护自然中文**
   - **不设置** `<= 280` 汉字硬截断，也**不在**脚本中堆砌特定词黑名单（机械凑字数会直接诱发模型剪词生造简称）。
   - 全册文案、图元与讲者备注使用平实、庄重、完整的现代汉语工程表达，只使用原稿明确界定或行业公认缩写；遇到微调空间时，**删整条次要修饰语，绝不截尾造词**。
4. **单一合并《设计简报》确认闸门**
   - 将 **MECE 信息归属矩阵 + 视觉语汇 Token + 逐页异构创意提案** 合并为一份简明《设计简报》，等待用户确认后即一次性推进全册精绘，避免多轮对话导致口径漂移。
5. **物理底线交由脚本，审美与语义交由总监级全册审阅**
   - `render_and_gate.py` 仅作为**物理安全网**（锁死画布像素宽高、零横向/纵向溢出、可读底线字号 `--min-font 12.5`），同时导出全册纯文本 `--dump-copy` 和缩略图墙 `--contact-sheet`。
   - 渲染后必须执行 **Contact Sheet 贴墙审稿 ➔ 纯文本人话通读 ➔ 逐页高清大图细检**，对任何像“无图卡片网格”或压线/孤字的页面直接打回重绘。

---

## 二、 三大交付模式与选型

| 模式 | 名称 | 核心形态与编辑性 | 典型适用场景 | 详细规范 |
| :--- | :--- | :--- | :--- | :--- |
| **模式 A** | **混合精编 PPTX** | 外框、标题、三线表与结论要点用 `python-pptx` 原生绘制；仅架构、剖面、边界、状态机等核心主图用 HTML+SVG 精绘为 2K PNG 嵌入（纵横比严格锁死）。 | 会前仍可能临场微调数字或文案的答辩、政企验收 | [hybrid-pptx-guide.md](./references/hybrid-pptx-guide.md) |
| **模式 B** | **全幅信息图画册 PPTX** | `1280×720 @2x`（`2560×1440`）HTML+SVG 全幅自由精绘出图，全幅嵌入 16:9 PPTX 并配套完整逐字稿。 | 甲方技术方案评审画册、新成员培训图集、全景挂图 | [visual-grammar-and-critique.md](./references/visual-grammar-and-critique.md) |
| **模式 C** | **数字教材 / 专著独立插图** | 通读源稿挑选高认知门槛概念，输出画风统一的 2K PNG 与可维护 HTML 源码并回插 Markdown/Typst/Word。 | 数字教材配图升级、技术白皮书、专著图解 | [hybrid-pptx-guide.md](./references/hybrid-pptx-guide.md) |

---

## 三、 五步设计工作室执行流程

### Phase I：规划与提案（唯一用户确认闸门）

合并产出《设计简报》（结构模板见 [design-brief-template.md](./references/design-brief-template.md)）后暂停等待用户审阅确认：
1. **Step 1 编辑策划与信息减负**：通读源稿输出 MECE 信息归属矩阵，划定每页唯一核心结论、显式排除项、与前页衔接及下沉备注的细节，标注交付模式 `A/B/C`。
2. **Step 2 确立视觉语汇契约**：确定画布与表面色、品牌主色/语义色、中英字体栈与数字 `tabular-nums` 等轻量 Token（**只定画风口音，不写共享卡片 CSS**）。
3. **Step 3 逐页异构视觉创意提案**：写明每页的视觉隐喻、空间构图与矢量图元，列出整册构图序列确认相邻页零撞型。

### Phase II：精绘、全册贴墙审稿与打包交付

4. **Step 4 自由画布精绘与逐字稿编写**：
   - 在 `.agents/scratch/<topic>/src/` 逐页编写自包含 HTML+SVG（锁定 `#capture-target` 宽高与 `overflow: hidden`；禁 Emoji 代替 SVG 图标）。
   - 若为模式 B 全幅 PPTX，编制 `manifest.json`（格式 `{"width_in": 13.333333, "height_in": 7.5, "slides": [{"image": "...", "notes": "..."}]}`）；模式 A 按 [hybrid-pptx-guide.md](./references/hybrid-pptx-guide.md) 组装。
   - **讲者备注逐字稿要求（强制）**：第一人称面向具体听众、结合画布空间路径自然讲解、含承上启下翻页过渡、**严禁 `1./2./3.` 或 `•` 提纲列表体**；正文页约 `250–450` 字，封面/封底约 `150–250` 字，拿到手可直接脱稿演讲。

5. **Step 5 物理安全门禁、贴墙审稿与打包终验**：
   - **5.1 运行物理安全门禁与清样导出（必须使用系统 `python3`）**：
     ```bash
     python3 /Users/l.ylive.cn/.gemini/config/skills/slide-art-director/scripts/render_and_gate.py \
       --src <src_dir> \
       --out <figures_dir> \
       --width 1280 --height 720 --scale 2 \
       --dump-copy <scratch_dir>/copy_audit.txt \
       --contact-sheet <scratch_dir>/contact_sheet.png \
       --contact-cols 4 \
       --report <scratch_dir>/gate_report.json
     ```
     *注：脚本默认仅检查画布尺寸一致、零容器溢出/裁切及最小字号 `--min-font 12.5`，不限死总字数或强制加塞无用 SVG；模式 A/C 自定义画幅可设 `data-width`/`data-height` 并传 `--width 0 --height 0`。*
   - **5.2 工作室三重审稿闭环（不可跳过）**：
     1. **Contact Sheet 贴墙审稿**：第一时间用 `read_file` 打开 `<scratch_dir>/contact_sheet.png`，以设计总监视角一眼扫过整套幻灯片节奏——检查黑白留白对比、视觉多样性和相邻页差异；**若有任何一页退化为乏味的圆角白盒阵列，立即撕掉重画**。
     2. **全册纯文本人话通读**：`read_file` 通读 `<scratch_dir>/copy_audit.txt`，逐页默读排查是否存在截肢缩略词、词义歧义或非正式口语。
     3. **逐页高清大图纠偏**：`read_file` 查看每一张 2K PNG，对照 [visual-grammar-and-critique.md](./references/visual-grammar-and-critique.md) 清理线条穿字、图框重叠与行尾孤字，回改重渲直至全部 spotless。
   - **5.3 打包、OOXML 标准化与终验校验**：
     ```bash
     python3 /Users/l.ylive.cn/.gemini/config/skills/slide-art-director/scripts/pack_pptx.py pack \
       --manifest <scratch_dir>/manifest.json \
       --figures-dir <figures_dir> \
       --out <target_dir>/<deck>.pptx \
       --min-note-chars 180 \
       --strict-verbatim \
       --audit-forbidden "内部代号,拍板,必决,待锁,收口,兜底,打通"
     ```
     `pack` 保存后会自动执行 OOXML 与微信/移动端预览兼容性标准化（准确写回 `docProps/app.xml` 幻灯片计数与 16:9 标识、移除矛盾 `screen4x3`、补齐 `notesMasterIdLst` 与 `grpSpPr/a:xfrm` 并生成真实封面 `thumbnail.jpeg`）；`verify` 同步对上述元数据完整度做强门禁拦截。任意外部、模式 A 或既有 PPTX 亦可运行：
     ```bash
     # 独立终验（校验尺寸、备注、嵌图畸变、OOXML 元数据与禁用词）
     python3 /Users/l.ylive.cn/.gemini/config/skills/slide-art-director/scripts/pack_pptx.py verify --pptx <path> --expected-slides <N> --strict-verbatim

     # 无损修复既有 PPTX 的 OOXML 元数据与微信/移动端预览兼容性（保留全部图片与备注）
     python3 /Users/l.ylive.cn/.gemini/config/skills/slide-art-director/scripts/pack_pptx.py repair --pptx <path> --title "<演示标题>" --strict-verbatim
     ```

---

## 四、 工程与合规红线

1. **必须使用系统 `python3` 运行脚本**：严禁使用 `uv run --with playwright`（避免 Chromium 内核版本错配）。
2. **禁止丢弃内联 `<svg>` 的导出方式**：所有 HTML+SVG 必须在原生浏览器管线中完成渲染并保留 `.html` 源码供后续局部改稿。
3. **工作区整洁**：草稿 HTML、PNG、Contact Sheet 与校验日志统一写入 `.agents/scratch/<topic>/`，交付目录仅保留最终成品。
4. **对外交付合规**：面向外部汇报或公开出版的交付物，严禁在页面文案、表头、页眉及讲者备注中混入内部保密策略、战略切割声明、未公开代号或非公开人员信息。
