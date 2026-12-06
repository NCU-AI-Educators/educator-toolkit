# AI 赋能教育者工具箱 (Educator Toolkit)

![License](https://img.shields.io/badge/license-AGPL%20v3-blue.svg)

## 项目简介
**Educator Toolkit** 是为 "AI 赋能软件开发" 课程配套的教学工具集。它包含了一系列开箱即用的 Prompt 模板、自动化脚本和 Workflow，旨在赋能教师高效备课、科研与教学。

## 资源目录
*   **🧩 VS Code Extensions**:
    *   **[Hawk's Styled Markdown Preview](https://marketplace.visualstudio.com/items?itemName=hawklee.md-styled-html-preview)**: 🦅 专为教育者设计的 Markdown 预览插件。支持学术风格排版、MathJax 公式、拼音标注、GitHub 风格提示块以及 **提词器模式**。支持一键导出为独立的 HTML 文件。
        [![Version](https://img.shields.io/visual-studio-marketplace/v/hawklee.md-styled-html-preview?style=flat-square&label=VS%20Code%20Marketplace)](https://marketplace.visualstudio.com/items?itemName=hawklee.md-styled-html-preview)
*   **🤖 Prompts**: 精选的系统级提示词库 (System Prompts)。
    *   `role-act-as-reviewer`: 模拟严厉的审稿人
    *   `role-socratic-tutor`: 苏格拉底式提问教学助手
*   **⛓️ Workflows**: ComfyUI 与 Dify 的工作流文件 (.json, .yml)。
    *   `text-to-poster`: 一键生成课程海报
    *   `summary-generator`: 课堂录音自动总结摘要
*   **🛠️ Scripts**: Python 效率脚本。
    *   `ppt-to-markdown`: 批量转换课件格式
    *   `canvas-migration`: 其它平台数据迁移工具
    *   `marp_to_multi_formats`: [一键生成备课资源](./marp_to_multi_formats/README.md) (讲义、逐字稿、教案)
    *   `NBP_watermark_remover`: [牛必配水印去除工具](./NBP_watermark_remover/README_Watermark_Remover.md)
    *   `md_to_styled_html`: [Markdown 阅读体验优化工具](./md_to_styled_html/README_CN.md) (生成排版精美、支持自动滚动的独立 HTML)
*   **🧠 Skills**: 专为 AI Coding Agent (Antigravity / Claude Code / Cursor 等) 打造的专业技能包。[查看总览说明](./skills/README.md)
    *   **[archify](./skills/archify/README.md)**: 现代系统架构、时序交互与工程图表可视化引擎。支持高维富交互 Web 探索与出版级纯净矢量（Clean SVG）导出。
    *   **[slide-art-director](./skills/slide-art-director/README.md)**: 平面设计工作室型高审美汇报与插图技能。通过全局 MECE 信息归属矩阵、单一《设计简报》确认闸门、反模板 HTML+SVG 自由画布精绘、纯物理零溢出门禁、Contact Sheet 缩略图墙审稿、正式工程语态通读与第一人称口语逐字稿闭环，交付模式 A（混合可编辑 PPTX）、模式 B（全幅 2K 信息图画册）或模式 C（数字教材独立矢量插图）。
    *   **[textbook-svg](./skills/textbook-svg/README.md)**: 面向高校教材、课程讲义（SSOT Markdown）、深度研究报告与学术论文的 **三轨制（Tri-Track）** 配图引擎。内置 Track A 极简纯 SVG 概念图（四大母版 + 印刷安全门禁）、Track B 880px 黄金窄画布高密度“1+N 总分图组”（彻底解决复杂大图缩印后字号过小问题）与 **Track C 顶刊论文机理与架构矢量主图**（支持 DOM-to-Pure-SVG 纯矢量、原生数学公式、学术语义色板与 PDF 印刷字号门禁）。
    *   **[figures4papers](./skills/figures4papers/README.md)**: 顶会/顶刊（*Nature Machine Intelligence* / *ICML* / *NeurIPS* / *CVPR*）学术论文定量实验数据科研制图技能（基于 Python/Matplotlib，内置动态紧凑缩放、独立图例画板、黑白打印安全纹理与版心字号门禁）。
    *   **[typst](./skills/typst/README.md)**: 基于单一事实源 (SSOT) 哲学的学术教材与工业出版级 Typst/PDF 编译器。支持 A4 双面印刷装订排版、科技三线表与 Kroki 算力集成。
    *   **[docx](./skills/docx/README.md)**: 出版级 Microsoft Word (`.docx`) 编译器。支持 A4 页面规范、Word 原生导航大纲、中文 2em 首行缩进、五色 Callout 卡片、跨页重复表头的科技三线表与上标尾注文献。
    *   **[markdown-cjk-spacer](./skills/markdown-cjk-spacer/README.md)**: 中文字符与 Markdown 行内格式串（加粗、斜体、行内代码等）盘古之白空格自动补全引擎，内置跨加粗防倒置误伤与代码块保护。
    *   **[lecture-ssot-to-master](./skills/lecture-ssot-to-master/SKILL.md)**: 基于 `*.ssot.md` 单一事实源讲义的后置主干流水线。自动清洗 SSOT 语态与格式、编译出版级 A4 双栏 PDF、构建五层结构（正文、逐字稿、对白、自学解释、教学设计）与高密度学术 SVG 插图，并一键衍生课堂演示 PPTX、学生自学讲义 PDF 及学习通导入格式练习题。

## 贡献指南
欢迎各位老师提交 Pull Request 分享您的教学工具！

## 关注与交流
欢迎关注南昌大学 AI 创新应用实验室（AIIA Lab@NCU）官方公众号，获取最新 AI 教学实践、工具链更新与前沿动态：

<p align="center">
  <img src="assets/wechat_promo_card.png" alt="南昌大学 AIIA Lab 官方公众号" width="460">
</p>

## 致谢 (Acknowledgements)
*   诚挚感谢 **刘晨博士（[Chen Liu](https://chenliu-1996.github.io/), Yale University）** 开源的 **[`ChenLiu-1996/figures4papers`](https://github.com/ChenLiu-1996/figures4papers)** 项目（涵盖 *Nature Machine Intelligence*、*ICML*、*NeurIPS*、*ECCV* 等顶刊顶会定量科研图表脚本、顶会语义色板与 `scientific-figure-making` 设计理论），为本工具箱的 [`skills/figures4papers`](./skills/figures4papers/README.md) 及 [`skills/textbook-svg`](./skills/textbook-svg/README.md) (Track C) 提供了宝贵的学术制图范式基础。
*   感谢 **[`Cocoon-AI/architecture-diagram-generator`](https://github.com/Cocoon-AI/architecture-diagram-generator)** 开源项目为 [`skills/archify`](./skills/archify/README.md) 提供的上游架构可视化灵感基础。

## 协议
*   本项目自有代码脚本默认采用 **AGPL v3** 协议，Prompt 文本与文档内容遵循 **CC BY-NC-SA 4.0** 协议。
*   [`skills/figures4papers/`](./skills/figures4papers/) 目录保留并遵循上游原项目的 **CC BY-NC 4.0** 协议（详见 [`skills/figures4papers/LICENSE`](./skills/figures4papers/LICENSE)）。
