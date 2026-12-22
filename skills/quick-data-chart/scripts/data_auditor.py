"""Deterministic dirty-table auditor and reproducible cleaning logger (zero external dependencies)."""

from __future__ import annotations

import csv
import json
import math
import re
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

LOD_PATTERN = re.compile(r"^\s*(<\s*[\d\.]+|ND|N\.D\.|BDL|BLQ|<LOD|<LOQ)\s*$", re.IGNORECASE)
UNIT_VALUE_PATTERN = re.compile(
    r"^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(mg/L|ug/mL|μg/mL|ng/mL|g/L|mmol/L|uM|μM|nM|%|ppm|ppb)\s*$",
    re.IGNORECASE,
)
PLATE_WELL_PATTERN = re.compile(r"^[A-H](?:0?[1-9]|1[0-2])$")


def _try_float(val: Any) -> Optional[float]:
    if val is None:
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        if math.isnan(val) or math.isinf(val):
            return None
        return float(val)
    s = str(val).strip()
    if s == "" or s.lower() in {"na", "n/a", "nan", "null", "none", "-", "--"}:
        return None
    try:
        v = float(s.replace(",", ""))
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except ValueError:
        return None


def _percentile(sorted_vals: Sequence[float], p: float) -> float:
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("Empty sequence")
    if n == 1:
        return sorted_vals[0]
    idx = (n - 1) * p
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)


def detect_outliers(values: Sequence[float]) -> Dict[str, Any]:
    """Detect outliers via both 1.5x/3x IQR and Modified Z-score (MAD)."""
    if len(values) < 4:
        return {"iqr_indices": [], "extreme_iqr_indices": [], "mad_indices": [], "union_indices": []}
    s = sorted(values)
    q1 = _percentile(s, 0.25)
    q3 = _percentile(s, 0.75)
    iqr = q3 - q1
    med = statistics.median(s)
    abs_devs = [abs(v - med) for v in values]
    mad = statistics.median(abs_devs)

    iqr_idx, extreme_idx, mad_idx = [], [], []
    for i, v in enumerate(values):
        if iqr > 0:
            if v < q1 - 1.5 * iqr or v > q3 + 1.5 * iqr:
                iqr_idx.append(i)
            if v < q1 - 3.0 * iqr or v > q3 + 3.0 * iqr:
                extreme_idx.append(i)
        if mad > 0:
            mod_z = 0.6745 * (v - med) / mad
            if abs(mod_z) > 3.5:
                mad_idx.append(i)
        elif abs(v - med) > 0:
            # All other values identical except this one
            mad_idx.append(i)

    union_idx = sorted(set(iqr_idx) | set(mad_idx))
    return {
        "q1": round(q1, 6),
        "q3": round(q3, 6),
        "iqr": round(iqr, 6),
        "median": round(med, 6),
        "mad": round(mad, 6),
        "iqr_indices": iqr_idx,
        "extreme_iqr_indices": extreme_idx,
        "mad_indices": mad_idx,
        "union_indices": union_idx,
    }


def audit_table_rows(
    raw_rows: List[List[str]],
    id_column: Optional[str] = None,
    bio_rep_column: Optional[str] = None,
) -> Dict[str, Any]:
    """Audit raw tabular rows (including possible instrument header noise, LOD strings, units, outliers)."""
    issues: List[Dict[str, Any]] = []
    audit_log: List[Dict[str, Any]] = []
    now = datetime.now(timezone.utc).isoformat()

    if not raw_rows:
        return {
            "status": "ERROR",
            "issues": [{"code": "empty_table", "severity": "HIGH", "message": "输入数据表为空"}],
            "audit_log": [],
        }

    # 1. Detect instrument metadata prelude / multi-row header
    header_row_idx = 0
    for idx, row in enumerate(raw_rows[:8]):
        non_empty = [c.strip() for c in row if str(c).strip() != ""]
        if len(non_empty) >= 2:
            # Check if next row looks like sub-header (non-numeric strings) while later rows are numeric
            if idx + 1 < len(raw_rows):
                next_row = raw_rows[idx + 1]
                next_nums = sum(1 for c in next_row if _try_float(c) is not None)
                next_non_empty = sum(1 for c in next_row if str(c).strip() != "")
                if idx == 0 and len(non_empty) < len(next_row) and next_non_empty > len(non_empty):
                    continue
            header_row_idx = idx
            break

    if header_row_idx > 0:
        issues.append(
            {
                "code": "multi_header",
                "severity": "MEDIUM",
                "header_row_index": header_row_idx,
                "message": f"检测到前 {header_row_idx} 行为仪器/实验元信息或合并表头，建议从第 {header_row_idx + 1} 行起解析列名。",
            }
        )
        audit_log.append(
            {
                "timestamp": now,
                "action": "detect_metadata_prelude",
                "skipped_rows": header_row_idx,
                "reversible": True,
                "policy": "flagged_for_confirmation",
            }
        )

    headers = [str(c).strip() or f"col_{i}" for i, c in enumerate(raw_rows[header_row_idx])]
    data_rows = raw_rows[header_row_idx + 1 :]

    # Detect secondary unit/sub-header row right under main header
    if data_rows:
        first_data = data_rows[0]
        unit_hints = sum(
            1
            for c in first_data
            if str(c).strip().startswith("(")
            or any(u in str(c).lower() for u in ["mg/l", "ug/ml", "mmol", "unit", "mean", "rep"])
        )
        first_nums = sum(1 for c in first_data if _try_float(c) is not None)
        if unit_hints >= 1 and first_nums == 0 and len(data_rows) > 1:
            issues.append(
                {
                    "code": "multi_header",
                    "severity": "MEDIUM",
                    "sub_header_row": first_data,
                    "message": "检测到二级表头/单位行（紧跟列名行且无数值），解析数据前应合并到列名并记录单位。",
                }
            )
            data_rows = data_rows[1:]

    # 2. Detect 96-well plate matrix layout (Row labels A-H, Col labels 1-12)
    col_labels = [h.strip() for h in headers[1:]]
    row_labels = [str(r[0]).strip() for r in data_rows if r]
    if (
        len(col_labels) >= 6
        and all(c.isdigit() and 1 <= int(c) <= 12 for c in col_labels if c)
        and len(row_labels) >= 4
        and all(r in {"A", "B", "C", "D", "E", "F", "G", "H"} for r in row_labels)
    ):
        issues.append(
            {
                "code": "plate_matrix_layout",
                "severity": "MEDIUM",
                "message": "检测到 96 孔板矩阵布局（行 A-H × 列 1-12），需先映射孔板分组 Layout 并转换为 Tidy 长表。",
            }
        )

    # 3. Detect wide repeated-measures layout (e.g. T0, T1, T2 or Day0, Day7, Day14)
    time_cols = [h for h in headers if re.match(r"^(t|day|week|month|hr|h|pre|post)[\s_\-]?\d*$", h, re.I)]
    if len(time_cols) >= 3:
        issues.append(
            {
                "code": "wide_vs_long",
                "severity": "LOW",
                "columns": time_cols,
                "message": f"检测到多时间点宽表列 {time_cols}，建议转换为 Tidy 长表并按受试者 ID 启用重复测量/配对检验。",
            }
        )

    # 4. Per-column profiling: missingness, LOD strings, mixed units, outliers, zero variance
    col_profiles: Dict[str, Any] = {}
    for col_idx, col_name in enumerate(headers):
        col_vals = [r[col_idx] if col_idx < len(r) else "" for r in data_rows]
        nums: List[float] = []
        num_row_indices: List[int] = []
        missing_rows: List[int] = []
        lod_rows: List[Tuple[int, str]] = []
        unit_seen: Dict[str, int] = {}

        for r_idx, raw_v in enumerate(col_vals):
            s = str(raw_v).strip()
            if s == "" or s.lower() in {"na", "n/a", "nan", "null", "none", "-", "--"}:
                missing_rows.append(r_idx)
                continue
            if LOD_PATTERN.match(s):
                lod_rows.append((r_idx, s))
                continue
            um = UNIT_VALUE_PATTERN.match(s)
            if um:
                unit_key = um.group(2).lower().replace("μ", "u")
                unit_seen[unit_key] = unit_seen.get(unit_key, 0) + 1
                nums.append(float(um.group(1)))
                num_row_indices.append(r_idx)
                continue
            fv = _try_float(s)
            if fv is not None:
                nums.append(fv)
                num_row_indices.append(r_idx)

        if lod_rows:
            issues.append(
                {
                    "code": "lod_values",
                    "severity": "HIGH",
                    "column": col_name,
                    "count": len(lod_rows),
                    "examples": lod_rows[:5],
                    "message": f"列 `{col_name}` 含 {len(lod_rows)} 处低于检测限/ND 文本（如 {lod_rows[0][1]}），禁止静默丢弃，建议按学科规范采用 LOD/sqrt(2) 或左删失统计并写入审计日志。",
                }
            )

        if len(unit_seen) >= 2:
            issues.append(
                {
                    "code": "unit_mismatch",
                    "severity": "HIGH",
                    "column": col_name,
                    "units": unit_seen,
                    "message": f"列 `{col_name}` 存在混用单位 {unit_seen}，必须先完成量纲统一换算，否则数值统计无效。",
                }
            )

        if missing_rows:
            miss_rate = len(missing_rows) / max(len(data_rows), 1)
            issues.append(
                {
                    "code": "missing_values",
                    "severity": "MEDIUM" if miss_rate < 0.2 else "HIGH",
                    "column": col_name,
                    "count": len(missing_rows),
                    "rate": round(miss_rate, 4),
                    "row_indices": missing_rows,
                    "message": f"列 `{col_name}` 存在 {len(missing_rows)} 个缺失值（{miss_rate*100:.1f}%），禁止静默填补，需明确标注有效 n 或采用多重插补。",
                }
            )

        out_info = {}
        if len(nums) >= 4:
            if len(set(nums)) == 1:
                issues.append(
                    {
                        "code": "zero_variance",
                        "severity": "HIGH",
                        "column": col_name,
                        "value": nums[0],
                        "message": f"列 `{col_name}` 全部有效值恒为 {nums[0]}（零方差），不可直接代入参数检验。",
                    }
                )
            else:
                out_info = detect_outliers(nums)
                if out_info["union_indices"]:
                    orig_rows = [num_row_indices[i] for i in out_info["union_indices"]]
                    orig_vals = [nums[i] for i in out_info["union_indices"]]
                    issues.append(
                        {
                            "code": "outliers",
                            "severity": "MEDIUM",
                            "column": col_name,
                            "row_indices": orig_rows,
                            "values": orig_vals,
                            "policy": "retain_by_default_run_sensitivity",
                            "message": f"列 `{col_name}` 检出 {len(orig_rows)} 个疑似离群值 {orig_vals}（行 {orig_rows}）。遵循科研红线：默认保留并建议做含/不含离群值敏感性分析，除非有实验故障依据。",
                        }
                    )

        col_profiles[col_name] = {
            "numeric_count": len(nums),
            "missing_count": len(missing_rows),
            "lod_count": len(lod_rows),
            "units_detected": unit_seen,
            "outliers": out_info,
        }

    # 5. Check duplicate sample IDs / pseudoreplication
    if id_column and id_column in headers:
        id_idx = headers.index(id_column)
        ids = [str(r[id_idx]).strip() for r in data_rows if id_idx < len(r) and str(r[id_idx]).strip()]
        seen: Dict[str, int] = {}
        for sid in ids:
            seen[sid] = seen.get(sid, 0) + 1
        dups = {k: v for k, v in seen.items() if v > 1}
        if dups:
            issues.append(
                {
                    "code": "duplicate_ids",
                    "severity": "HIGH",
                    "column": id_column,
                    "duplicates": dups,
                    "message": f"样本 ID 列 `{id_column}` 存在重复条目（共 {len(dups)} 个 ID 重复），请核查是否为重复录入或技术重复混入生物学重复（伪重复）。",
                }
            )

    if bio_rep_column and bio_rep_column in headers:
        b_idx = headers.index(bio_rep_column)
        b_ids = [str(r[b_idx]).strip() for r in data_rows if b_idx < len(r) and str(r[b_idx]).strip()]
        if len(b_ids) > len(set(b_ids)):
            issues.append(
                {
                    "code": "pseudoreplication",
                    "severity": "HIGH",
                    "column": bio_rep_column,
                    "total_rows": len(b_ids),
                    "unique_biological_units": len(set(b_ids)),
                    "message": f"检测到伪重复风险：共 {len(b_ids)} 条观测记录，但仅来自 {len(set(b_ids))} 个独立生物学个体（`{bio_rep_column}`）。必须先按生物学个体聚合均值或改用线性混合效应模型，严禁将技术重复直接当独立样本做 t-test/ANOVA。",
                }
            )

    return {
        "status": "FLAGGED" if issues else "CLEAN",
        "row_count": len(data_rows),
        "headers": headers,
        "issue_codes": sorted({i["code"] for i in issues}),
        "issues": issues,
        "column_profiles": col_profiles,
        "audit_log": audit_log,
    }


def audit_csv_file(path: str | Path, **kwargs: Any) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return audit_table_rows(rows, **kwargs)


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python3 data_auditor.py <input.csv>")
        sys.exit(1)
    report = audit_csv_file(sys.argv[1])
    print(json.dumps(report, ensure_ascii=False, indent=2))
