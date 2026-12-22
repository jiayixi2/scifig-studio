"""Publication-grade figure specification builder and Nature-style Source Data exporter."""

from __future__ import annotations

from typing import Any, Dict, List, Sequence

JOURNAL_PRESETS: Dict[str, Dict[str, Any]] = {
    "nature": {
        "name": "Nature Portfolio",
        "single_col_mm": 89,
        "double_col_mm": 183,
        "font_family": "Arial, Helvetica, sans-serif",
        "min_font_pt": 7,
        "dpi": 300,
        "palette": ["#E64B35", "#4DBBD5", "#00A087", "#3C5488", "#F39B7F", "#8491B4"],
        "line_width_pt": 1.0,
    },
    "science": {
        "name": "Science (AAAS)",
        "single_col_mm": 55,
        "double_col_mm": 120,
        "font_family": "Helvetica, Arial, sans-serif",
        "min_font_pt": 6,
        "dpi": 300,
        "palette": ["#3B4992", "#EE0000", "#008B45", "#631879", "#008280", "#BB0021"],
        "line_width_pt": 0.9,
    },
    "cell": {
        "name": "Cell Press",
        "single_col_mm": 85,
        "double_col_mm": 174,
        "font_family": "Arial, sans-serif",
        "min_font_pt": 7,
        "dpi": 300,
        "palette": ["#1F77B4", "#FF7F0E", "#2CA02C", "#D62728", "#9467BD", "#8C564B"],
        "line_width_pt": 1.0,
    },
    "lancet": {
        "name": "The Lancet",
        "single_col_mm": 75,
        "double_col_mm": 154,
        "font_family": "Arial, sans-serif",
        "min_font_pt": 7,
        "dpi": 300,
        "palette": ["#00468B", "#ED0000", "#42B540", "#0099B4", "#925E9F", "#FDAF91"],
        "line_width_pt": 1.0,
    },
    "okabe_ito": {
        "name": "Okabe-Ito Colorblind-Safe",
        "single_col_mm": 89,
        "double_col_mm": 183,
        "font_family": "Arial, Helvetica, sans-serif",
        "min_font_pt": 7,
        "dpi": 300,
        "palette": ["#0072B2", "#D55E00", "#009E73", "#CC79A7", "#E69F00", "#56B4E9"],
        "line_width_pt": 1.0,
    },
}


def build_figure_spec(
    raw_groups: Dict[str, Sequence[float]],
    stats_result: Dict[str, Any],
    journal: str = "nature",
    column_layout: str = "single",
    error_bar: str = "auto",
    show_points: str = "auto",
    y_label: str = "Measured Value",
    title: str = "Group Comparison",
) -> Dict[str, Any]:
    """Generate a deterministic, zero-token-editable publication figure JSON spec."""
    preset = JOURNAL_PRESETS.get(journal.lower(), JOURNAL_PRESETS["nature"])
    max_n = max((len(v) for v in raw_groups.values()), default=0)
    metric = stats_result.get("recommended_summary_metric", "mean_sd")

    # Guardrail: forbid dynamite plots (bar without points) for small samples n <= 15
    force_points = max_n <= 15
    points_enabled = True if (show_points == "auto" and force_points) or show_points is True else (show_points != False)
    guardrails_applied: List[str] = []
    if force_points:
        points_enabled = True
        guardrails_applied.append("small_sample_scatter_overlay_enforced")

    chart_type = "boxplot_with_points" if metric == "median_iqr" else "bar_with_points"
    if metric == "median_iqr":
        guardrails_applied.append("nonparametric_median_iqr_chart_enforced")

    resolved_err = ("iqr" if metric == "median_iqr" else "sd") if error_bar == "auto" else error_bar
    width_mm = preset["single_col_mm"] if column_layout == "single" else preset["double_col_mm"]

    # Deterministic legend bound directly to stats JSON
    summaries = stats_result.get("group_summaries", [])
    n_text = "; ".join(f"{s['group']}, n = {s['n']}" for s in summaries)
    err_label = {"sd": "mean ± SD", "sem": "mean ± SEM", "ci95": "mean ± 95% CI", "iqr": "median and IQR"}.get(
        resolved_err, resolved_err
    )
    omnibus = stats_result.get("omnibus_test", {})
    p_val = omnibus.get("p_value")
    p_str = "N/A" if p_val is None else ("p < 0.0001" if p_val < 0.0001 else f"p = {p_val:.4f}")

    legend = (
        f"Figure Legend: {title}. Individual data points are shown overlaid on {err_label} "
        f"({n_text}). Statistical analysis: {stats_result.get('recommended_method', 'N/A')} ({p_str})."
    )

    return {
        "schema_version": "1.0",
        "journal": journal.lower(),
        "journal_preset": preset,
        "width_mm": width_mm,
        "chart_type": chart_type,
        "error_bar": resolved_err,
        "show_individual_points": points_enabled,
        "guardrails_applied": guardrails_applied,
        "title": title,
        "y_label": y_label,
        "groups": summaries,
        "raw_data": {k: [float(x) for x in v] for k, v in raw_groups.items()},
        "annotations": stats_result.get("pairwise_tests", []),
        "figure_legend": legend,
    }


def export_source_data(
    panel_name: str,
    raw_groups: Dict[str, Sequence[float]],
    stats_result: Dict[str, Any],
) -> Dict[str, Any]:
    """Generate Nature-compliant Source Data structure ready for Excel/CSV serialization."""
    max_len = max((len(v) for v in raw_groups.values()), default=0)
    names = list(raw_groups.keys())
    rows = []
    for i in range(max_len):
        row = {"replicate_index": i + 1}
        for name in names:
            vals = raw_groups[name]
            row[name] = vals[i] if i < len(vals) else None
        rows.append(row)

    return {
        "panel": panel_name,
        "format": "Nature Portfolio Source Data",
        "raw_observations": rows,
        "group_summaries": stats_result.get("group_summaries", []),
        "statistical_tests": {
            "omnibus": stats_result.get("omnibus_test"),
            "pairwise": stats_result.get("pairwise_tests", []),
        },
    }
