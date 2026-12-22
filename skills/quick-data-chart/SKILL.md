---
name: quick-data-chart
description: 拖表一键出顶刊数据图。用户无需懂统计学名词，后台静默运行确定性统计守门员脚本防误用，前台一键切换 Nature/Science/Cell 配色与 SD/SEM，画完直接送入多图拼版。
---

# 数据快速出图 (`quick-data-chart`)

## 前台极简，后台硬核
- **前台零门槛**：上传 CSV/TSV 或贴入表格，直接出清晰数据图；提供一键切换 Nature/Science/Cell/Lancet 配色、SD/SEM、星号/精确 p 值，以及「+ 一键加入拼版」。
- **后台静默兜底**：调用同目录 `scripts/data_auditor.py` 与 `scripts/stats_gatekeeper.py` 自动检查异常值、正态性、方差齐性与样本量，用大白话提示“数据偏态已自动改用稳健非参数检验与箱线图”，严禁模型口算数字，小样本 `n <= 15` 强制叠散点。
- **一键导出**：单图 SVG + Nature Source Data CSV + 可粘贴 Methods 句子。
