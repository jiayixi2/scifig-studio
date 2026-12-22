---
name: scifig-router
description: SciFig Studio 总控路由。当用户在玻尔科学空间需要拼合多张论文子图（Fig 1a/b/c/d）、把 Excel/CSV 画成顶刊风格图表、或把文字/方法段落画成可编辑的流程图/机制图/技术路线图时自动触发。
---

# SciFig Studio 总控路由

面向全学科科研人员的低门槛出图与拼版工作台。前台说人话、一键操作；后台保留确定性代码校验，确保统计不出错、文字不乱码、导出直接符合顶刊尺寸。

## 场景路由

| 用户需求 | 路由至技能 | 核心能力 |
| :--- | :--- | :--- |
| 把多张散图（PNG/JPG/SVG）拼成 Fig 1a/b/c/d、统一字号和边距 | `panel-composer` | Nature/Cell/Science 单双栏网格拼版 + 300 DPI PNG / SVG 导出 + 联合图注 |
| 拖进实验 CSV/Excel 快速画柱状图/箱线图/散点图 | `quick-data-chart` | 后台静默运行确定性统计把关（防偏态/异方差误用）+ 顶刊配色 + Source Data |
| 把一段实验步骤、模型架构或信号通路画成清晰可改的矢量图 | `academic-diagram` | 纯矢量不乱码、文字可直接修改、一键送入拼版作为 Fig 1a |
