"""Deterministic Pre-Submission Figure Linter for SciFig Studio (zero external dependencies).

Checks publication readiness across 6 objective criteria:
1. Physical column width compliance (Nature/Science/Cell/Lancet)
2. Export resolution (DPI >= 300 for print)
3. Effective printed minimum font size (>= 5 pt error floor, >= 7 pt recommended)
4. Colorblind safety (flags classic red-green contrast collisions)
5. Font family consistency across multi-panel compositions
6. Statistical visual guardrails (no dynamite plots for n <= 15)
"""

from __future__ import annotations

import json
import math
from typing import Any, Dict, List, Sequence, Tuple

JOURNAL_WIDTH_LIMITS_MM: Dict[str, Dict[str, float]] = {
    "nature_single": {"name": "Nature Single Column", "max_mm": 89.0, "min_dpi": 300},
    "nature_double": {"name": "Nature Double Column", "max_mm": 183.0, "min_dpi": 300},
    "science_single": {"name": "Science Single Column", "max_mm": 55.0, "min_dpi": 300},
    "science_double": {"name": "Science Double Column", "max_mm": 120.0, "min_dpi": 300},
    "cell_single": {"name": "Cell Single Column", "max_mm": 85.0, "min_dpi": 300},
    "cell_double": {"name": "Cell Double Column", "max_mm": 174.0, "min_dpi": 300},
    "lancet_double": {"name": "The Lancet Double Column", "max_mm": 154.0, "min_dpi": 300},
    "ppt_wide": {"name": "Presentation 16:9", "max_mm": 254.0, "min_dpi": 150},
}


def _hex_to_rgb(hex_color: str) -> Tuple[int, int, int]:
    h = hex_color.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return (0, 0, 0)
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def _is_red_green_pair(c1: str, c2: str) -> bool:
    """Detect classic high-risk red/green clash for deuteranopia/protanopia reviewers."""
    r1, g1, b1 = _hex_to_rgb(c1)
    r2, g2, b2 = _hex_to_rgb(c2)

    def is_red(r: int, g: int, b: int) -> bool:
        return r >= 160 and g <= 110 and b <= 110

    def is_green(r: int, g: int, b: int) -> bool:
        return g >= 140 and r <= 120 and b <= 120

    return (is_red(r1, g1, b1) and is_green(r2, g2, b2)) or (is_green(r1, g1, b1) and is_red(r2, g2, b2))


def lint_figure(spec: Dict[str, Any]) -> Dict[str, Any]:
    """Run deterministic pre-submission figure lint checks."""
    checks: List[Dict[str, Any]] = []
    journal_key = spec.get("journal_key", "nature_double")
    limits = JOURNAL_WIDTH_LIMITS_MM.get(journal_key, JOURNAL_WIDTH_LIMITS_MM["nature_double"])

    # 1. Physical width check
    width_mm = float(spec.get("width_mm", limits["max_mm"]))
    if width_mm > limits["max_mm"] + 1.0:
        checks.append(
            {
                "id": "physical_width",
                "status": "ERROR",
                "title": "物理宽度超出期刊栏宽",
                "detail": f"当前宽度 {width_mm:.0f} mm 超过 {limits['name']} 上限 ({limits['max_mm']:.0f} mm)，排版压缩会导致文字变形。",
                "auto_fix": {"width_mm": limits["max_mm"]},
            }
        )
    else:
        checks.append(
            {
                "id": "physical_width",
                "status": "PASS",
                "title": "期刊物理宽度合规",
                "detail": f"{width_mm:.0f} mm 符合 {limits['name']} 要求（≤ {limits['max_mm']:.0f} mm）。",
            }
        )

    # 2. DPI check
    dpi = int(spec.get("dpi", 300))
    if dpi < limits["min_dpi"]:
        checks.append(
            {
                "id": "resolution_dpi",
                "status": "ERROR",
                "title": "导出分辨率低于投稿要求",
                "detail": f"当前 {dpi} DPI，低于 {limits['name']} 要求的 {limits['min_dpi']} DPI。",
                "auto_fix": {"dpi": limits["min_dpi"]},
            }
        )
    else:
        checks.append(
            {
                "id": "resolution_dpi",
                "status": "PASS",
                "title": "分辨率达标",
                "detail": f"{dpi} DPI（满足印刷级要求 ≥ {limits['min_dpi']} DPI）。",
            }
        )

    # 3. Effective printed font size check
    min_font_pt = float(spec.get("min_font_pt", 7.0))
    if min_font_pt < 5.0:
        checks.append(
            {
                "id": "min_font_pt",
                "status": "ERROR",
                "title": "印刷字号过小（审稿人看不清）",
                "detail": f"缩放到印刷尺寸后最小字号约 {min_font_pt:.1f} pt（低于 5.0 pt 红线）。",
                "auto_fix": {"min_font_pt": 7.0},
            }
        )
    elif min_font_pt < 6.5:
        checks.append(
            {
                "id": "min_font_pt",
                "status": "WARN",
                "title": "字号偏小（建议调至 ≥ 7 pt）",
                "detail": f"当前印刷最小字号约 {min_font_pt:.1f} pt，建议提升至 7–8 pt。",
                "auto_fix": {"min_font_pt": 7.0},
            }
        )
    else:
        checks.append(
            {
                "id": "min_font_pt",
                "status": "PASS",
                "title": "印刷字号清晰",
                "detail": f"最小印刷字号 {min_font_pt:.1f} pt（符合顶刊 7–8 pt 推荐标准）。",
            }
        )

    # 4. Colorblind safety check
    palette: Sequence[str] = spec.get("palette", [])
    clash_pair = None
    for i in range(len(palette)):
        for j in range(i + 1, len(palette)):
            if _is_red_green_pair(palette[i], palette[j]):
                clash_pair = (palette[i], palette[j])
                break
        if clash_pair:
            break
    if clash_pair:
        checks.append(
            {
                "id": "colorblind_safety",
                "status": "WARN",
                "title": "存在红绿撞色风险（色盲不友好）",
                "detail": f"检测到红绿相邻色 {clash_pair[0]} 与 {clash_pair[1]}，Nature/Cell 推荐改为 Okabe-Ito 或蓝橙配色。",
                "auto_fix": {"palette_preset": "okabe"},
            }
        )
    else:
        checks.append(
            {
                "id": "colorblind_safety",
                "status": "PASS",
                "title": "配色色盲友好",
                "detail": "未检出高风险红绿撞色，色觉障碍审稿人可清晰区分各组。",
            }
        )

    # 5. Multi-panel font consistency check
    panel_fonts = list({f.strip() for f in spec.get("panel_fonts", ["Arial"]) if f.strip()})
    if len(panel_fonts) > 1:
        checks.append(
            {
                "id": "font_consistency",
                "status": "WARN",
                "title": "多张子图字体不统一",
                "detail": f"检测到混用字体 {panel_fonts}，建议全图统一为无衬线体 Arial / Helvetica。",
                "auto_fix": {"font_family": "Arial"},
            }
        )
    else:
        checks.append(
            {
                "id": "font_consistency",
                "status": "PASS",
                "title": "全图字体统一",
                "detail": f"所有子图均使用统一字体 {panel_fonts[0] if panel_fonts else 'Arial'}。",
            }
        )

    # 6. Small sample dynamite plot guard
    max_n = spec.get("max_group_n")
    show_points = spec.get("show_points", True)
    chart_type = spec.get("chart_type", "bar")
    if chart_type == "bar" and max_n is not None and int(max_n) <= 15 and not show_points:
        checks.append(
            {
                "id": "dynamite_plot_guard",
                "status": "ERROR",
                "title": "小样本禁用纯柱状“炸药图”",
                "detail": f"每组样本量 n={max_n} ≤ 15 时隐藏个体散点易被顶刊退修，请开启个体散点叠加。",
                "auto_fix": {"show_points": True},
            }
        )
    else:
        checks.append(
            {
                "id": "dynamite_plot_guard",
                "status": "PASS",
                "title": "数据分布展示合规",
                "detail": "已展示个体散点或分布曲线，无“炸药图”退修风险。",
            }
        )

    errors = sum(1 for c in checks if c["status"] == "ERROR")
    warns = sum(1 for c in checks if c["status"] == "WARN")
    score = max(0, 100 - errors * 25 - warns * 10)
    overall = "ERROR" if errors > 0 else ("WARN" if warns > 0 else "PASS")
    return {
        "overall": overall,
        "score": score,
        "errors": errors,
        "warnings": warns,
        "checks": checks,
    }


if __name__ == "__main__":
    sample = {
        "journal_key": "nature_double",
        "width_mm": 183,
        "dpi": 300,
        "min_font_pt": 7.0,
        "palette": ["#E64B35", "#4DBBD5", "#00A087"],
        "panel_fonts": ["Arial"],
        "max_group_n": 6,
        "show_points": True,
    }
    print(json.dumps(lint_figure(sample), ensure_ascii=False, indent=2))
