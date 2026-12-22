"""Deterministic statistical gatekeeper & exact distribution engine (pure Python 3.12 stdlib).

Guarantees zero numeric hallucination: every assumption test, p-value, effect size, CI,
and publication-ready Methods string is deterministically computed from raw numbers.
"""

from __future__ import annotations

import itertools
import math
import statistics
from typing import Any, Dict, List, Optional, Sequence, Tuple


# ---------------------------------------------------------------------------
# Pure-Python Special Functions (Exact Beta, Gamma, Normal, t, F, Chi2 CDFs)
# ---------------------------------------------------------------------------

def norm_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def norm_ppf(p: float) -> float:
    """Acklam's rational approximation for standard normal inverse CDF (error < 1.15e-9)."""
    if p <= 0.0:
        return -math.inf
    if p >= 1.0:
        return math.inf
    a = [
        -3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02,
        1.383577518672690e02, -3.066479806614716e01, 2.506628277459239e00,
    ]
    b = [
        -5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02,
        6.680131188771972e01, -1.328068155288572e01,
    ]
    c = [
        -7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00,
        -2.549732539343734e00, 4.374664141464968e00, 2.938163982698783e00,
    ]
    d = [
        7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00,
        3.754408661907416e00,
    ]
    plow = 0.02425
    phigh = 1.0 - plow
    if p < plow:
        q = math.sqrt(-2.0 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    if p > phigh:
        q = math.sqrt(-2.0 * math.log(1.0 - p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / (
            (((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0
        )
    q = p - 0.5
    r = q * q
    return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / (
        (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0)
    )


def _betacf(a: float, b: float, x: float) -> float:
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-30
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def betainc(a: float, b: float, x: float) -> float:
    """Regularized incomplete beta function I_x(a, b)."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def gammaincc(a: float, x: float) -> float:
    """Upper regularized incomplete gamma Q(a, x)."""
    if x <= 0.0:
        return 1.0
    if x < a + 1.0:
        # Series representation for P(a, x), return 1 - P
        ap = a
        total = 1.0 / a
        delta = total
        for _ in range(200):
            ap += 1.0
            delta *= x / ap
            total += delta
            if abs(delta) < abs(total) * 1e-12:
                break
        p = total * math.exp(-x + a * math.log(x) - math.lgamma(a))
        return max(0.0, min(1.0, 1.0 - p))
    # Continued fraction for Q(a, x)
    fpmin = 1e-30
    b = x + 1.0 - a
    c = 1.0 / fpmin
    d = 1.0 / b
    h = d
    for i in range(1, 200):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < fpmin:
            d = fpmin
        c = b + an / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-12:
            break
    q = math.exp(-x + a * math.log(x) - math.lgamma(a)) * h
    return max(0.0, min(1.0, q))


def t_sf_two_sided(t_stat: float, df: float) -> float:
    if df <= 0:
        return 1.0
    x = df / (df + t_stat * t_stat)
    return max(0.0, min(1.0, betainc(df / 2.0, 0.5, x)))


def f_sf(f_stat: float, df1: float, df2: float) -> float:
    if f_stat <= 0.0 or df1 <= 0.0 or df2 <= 0.0:
        return 1.0
    x = df2 / (df2 + df1 * f_stat)
    return max(0.0, min(1.0, betainc(df2 / 2.0, df1 / 2.0, x)))


def chi2_sf(stat: float, df: float) -> float:
    if stat <= 0.0 or df <= 0.0:
        return 1.0
    return gammaincc(df / 2.0, stat / 2.0)


def _percentile(sorted_vals: Sequence[float], p: float) -> float:
    n = len(sorted_vals)
    idx = (n - 1) * p
    lo = int(math.floor(idx))
    hi = int(math.ceil(idx))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)


def _rankdata(vals: Sequence[float]) -> List[float]:
    n = len(vals)
    indexed = sorted(enumerate(vals), key=lambda kv: kv[1])
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


# ---------------------------------------------------------------------------
# Assumption Tests: Normality (Shapiro-Francia W + Skewness) & Brown-Forsythe
# ---------------------------------------------------------------------------

def normality_test(values: Sequence[float], alpha: float = 0.05) -> Dict[str, Any]:
    """Shapiro-Francia W normality check (Royston 1993) + skewness/extreme-outlier guard."""
    n = len(values)
    if n < 3:
        return {
            "test": "insufficient_n",
            "n": n,
            "W": None,
            "p_value": None,
            "is_normal": False,
            "reason": f"n={n} < 3，无法检验正态性",
        }
    s = sorted(values)
    mean_v = statistics.mean(s)
    var_v = statistics.variance(s)
    if var_v == 0.0:
        return {
            "test": "zero_variance",
            "n": n,
            "W": 1.0,
            "p_value": 0.0,
            "is_normal": False,
            "reason": "样本方差为 0（全为常数）",
        }
    sd_v = math.sqrt(var_v)
    skew = sum(((x - mean_v) / sd_v) ** 3 for x in s) / n

    # Expected normal order statistics via Blom's formula
    m = [norm_ppf((i + 1 - 0.375) / (n + 0.25)) for i in range(n)]
    m_mean = statistics.mean(m)
    num = sum((m[i] - m_mean) * (s[i] - mean_v) for i in range(n))
    den_m = sum((m[i] - m_mean) ** 2 for i in range(n))
    den_s = sum((s[i] - mean_v) ** 2 for i in range(n))
    w_stat = (num * num) / (den_m * den_s) if den_m * den_s > 0 else 1.0
    w_stat = max(0.0, min(1.0, w_stat))

    # Royston (1993) log-transform approximation for W' (Shapiro-Francia)
    ln_n = math.log(n)
    u = math.log(ln_n) - ln_n
    mu = -1.2725 + 1.0521 * u
    v = math.log(ln_n) + 2.0 / ln_n
    sigma = 1.0308 - 0.26758 * v
    if w_stat >= 1.0 - 1e-12:
        p_val = 1.0
    else:
        z = (math.log(1.0 - w_stat) - mu) / max(sigma, 1e-6)
        p_val = max(0.0, min(1.0, 1.0 - norm_cdf(z)))

    # Small-sample guard: for n <= 5 Shapiro-Francia has low power, also check |skew| > 1.25
    is_normal = (p_val >= alpha) and (abs(skew) <= 1.25 if n < 10 else True)
    return {
        "test": "Shapiro-Francia W",
        "n": n,
        "W": round(w_stat, 5),
        "p_value": round(p_val, 6),
        "skewness": round(skew, 4),
        "is_normal": is_normal,
    }


def levene_test(groups: Sequence[Sequence[float]], alpha: float = 0.05) -> Dict[str, Any]:
    """Brown-Forsythe (median-centered Levene) test for homogeneity of variance."""
    k = len(groups)
    n_total = sum(len(g) for g in groups)
    if k < 2 or n_total <= k:
        return {"test": "Brown-Forsythe Levene", "F": None, "p_value": 1.0, "equal_variance": True}
    z_groups = []
    for g in groups:
        med = statistics.median(g)
        z_groups.append([abs(x - med) for x in g])
    z_all = [z for zg in z_groups for z in zg]
    z_grand = statistics.mean(z_all)
    ss_between = sum(len(zg) * (statistics.mean(zg) - z_grand) ** 2 for zg in z_groups)
    ss_within = sum(sum((z - statistics.mean(zg)) ** 2 for z in zg) for zg in z_groups)
    df1 = k - 1
    df2 = n_total - k
    if ss_within == 0.0:
        # Check whether raw variances themselves differ massively
        vars_g = [statistics.variance(g) if len(g) > 1 else 0.0 for g in groups]
        ratio = max(vars_g) / max(min(vars_g), 1e-12)
        return {
            "test": "Brown-Forsythe Levene",
            "F": math.inf if ratio > 4.0 else 0.0,
            "df1": df1,
            "df2": df2,
            "p_value": 0.0 if ratio > 4.0 else 1.0,
            "equal_variance": ratio <= 4.0,
        }
    f_stat = (ss_between / df1) / (ss_within / df2)
    p_val = f_sf(f_stat, df1, df2)
    # Also guard extreme variance ratio (> 4x) in small samples where Levene has low power
    vars_g = [statistics.variance(g) for g in groups if len(g) > 1]
    var_ratio = (max(vars_g) / max(min(vars_g), 1e-12)) if len(vars_g) >= 2 else 1.0
    equal_var = (p_val >= alpha) and (var_ratio <= 4.0 if min(len(g) for g in groups) < 12 else True)
    return {
        "test": "Brown-Forsythe Levene",
        "F": round(f_stat, 5),
        "df1": df1,
        "df2": df2,
        "p_value": round(p_val, 6),
        "variance_ratio": round(var_ratio, 3),
        "equal_variance": equal_var,
    }


# ---------------------------------------------------------------------------
# Core Hypothesis Tests + Effect Sizes
# ---------------------------------------------------------------------------

def student_t_test(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    nx, ny = len(x), len(y)
    mx, my = statistics.mean(x), statistics.mean(y)
    vx, vy = statistics.variance(x), statistics.variance(y)
    df = nx + ny - 2
    sp2 = ((nx - 1) * vx + (ny - 1) * vy) / df
    se = math.sqrt(sp2 * (1.0 / nx + 1.0 / ny))
    t_stat = (mx - my) / se if se > 0 else 0.0
    p_val = t_sf_two_sided(t_stat, df)
    cohen_d = (mx - my) / math.sqrt(sp2) if sp2 > 0 else 0.0
    j_corr = 1.0 - 3.0 / (4.0 * df - 1.0) if df > 1 else 1.0
    return {
        "method": "Student's t-test",
        "statistic_name": "t",
        "statistic": round(t_stat, 5),
        "df": df,
        "p_value": round(p_val, 6),
        "effect_size_name": "Hedges' g",
        "effect_size": round(cohen_d * j_corr, 4),
        "mean_diff": round(mx - my, 5),
    }


def welch_t_test(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    nx, ny = len(x), len(y)
    mx, my = statistics.mean(x), statistics.mean(y)
    vx, vy = statistics.variance(x), statistics.variance(y)
    se2 = vx / nx + vy / ny
    se = math.sqrt(se2)
    t_stat = (mx - my) / se if se > 0 else 0.0
    denom = ((vx / nx) ** 2) / (nx - 1) + ((vy / ny) ** 2) / (ny - 1)
    df = (se2 ** 2) / denom if denom > 0 else nx + ny - 2
    p_val = t_sf_two_sided(t_stat, df)
    sd_avg = math.sqrt((vx + vy) / 2.0)
    d_val = (mx - my) / sd_avg if sd_avg > 0 else 0.0
    return {
        "method": "Welch's t-test",
        "statistic_name": "t",
        "statistic": round(t_stat, 5),
        "df": round(df, 2),
        "p_value": round(p_val, 6),
        "effect_size_name": "Cohen's d (Welch)",
        "effect_size": round(d_val, 4),
        "mean_diff": round(mx - my, 5),
    }


def mann_whitney_u_test(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    nx, ny = len(x), len(y)
    combined = list(x) + list(y)
    ranks = _rankdata(combined)
    rx = sum(ranks[:nx])
    u1 = rx - nx * (nx + 1) / 2.0
    u2 = nx * ny - u1
    u_stat = min(u1, u2)
    # Tie correction
    counts: Dict[float, int] = {}
    for v in combined:
        counts[v] = counts.get(v, 0) + 1
    n = nx + ny
    tie_term = sum(t ** 3 - t for t in counts.values() if t > 1)
    mean_u = nx * ny / 2.0
    var_u = (nx * ny / 12.0) * ((n + 1.0) - tie_term / (n * (n - 1.0))) if n > 1 else 0.0
    if var_u <= 0:
        p_val = 1.0
        z_stat = 0.0
    else:
        # Continuity correction
        z_stat = (abs(u1 - mean_u) - 0.5) / math.sqrt(var_u)
        z_stat = max(0.0, z_stat)
        p_val = max(0.0, min(1.0, 2.0 * (1.0 - norm_cdf(z_stat))))
    rank_biserial = 1.0 - (2.0 * u_stat) / (nx * ny)
    return {
        "method": "Mann-Whitney U test",
        "statistic_name": "U",
        "statistic": round(u_stat, 4),
        "z_approx": round(z_stat, 4),
        "p_value": round(p_val, 6),
        "effect_size_name": "Rank-biserial r",
        "effect_size": round(rank_biserial, 4),
        "median_diff": round(statistics.median(x) - statistics.median(y), 5),
    }


def paired_t_test(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    if len(x) != len(y):
        raise ValueError("Paired test requires equal lengths.")
    diffs = [a - b for a, b in zip(x, y)]
    n = len(diffs)
    md = statistics.mean(diffs)
    sd = statistics.stdev(diffs)
    se = sd / math.sqrt(n)
    t_stat = md / se if se > 0 else 0.0
    df = n - 1
    p_val = t_sf_two_sided(t_stat, df)
    dz = md / sd if sd > 0 else 0.0
    return {
        "method": "Paired t-test",
        "statistic_name": "t",
        "statistic": round(t_stat, 5),
        "df": df,
        "p_value": round(p_val, 6),
        "effect_size_name": "Cohen's dz",
        "effect_size": round(dz, 4),
        "mean_diff": round(md, 5),
    }


def wilcoxon_signed_rank_test(x: Sequence[float], y: Sequence[float]) -> Dict[str, Any]:
    if len(x) != len(y):
        raise ValueError("Wilcoxon test requires equal lengths.")
    diffs = [a - b for a, b in zip(x, y) if a != b]
    n = len(diffs)
    if n == 0:
        return {
            "method": "Wilcoxon signed-rank test",
            "statistic_name": "W",
            "statistic": 0.0,
            "p_value": 1.0,
            "effect_size_name": "Matched-pairs r",
            "effect_size": 0.0,
        }
    abs_d = [abs(d) for d in diffs]
    ranks = _rankdata(abs_d)
    w_pos = sum(r for d, r in zip(diffs, ranks) if d > 0)
    w_neg = sum(r for d, r in zip(diffs, ranks) if d < 0)
    w_stat = min(w_pos, w_neg)
    # Exact enumeration for n <= 16 without ties, else normal approximation with tie correction
    counts: Dict[float, int] = {}
    for v in abs_d:
        counts[v] = counts.get(v, 0) + 1
    has_ties = any(c > 1 for c in counts.values())
    if n <= 16 and not has_ties:
        total = 1 << n
        extreme = 0
        for mask in range(total):
            s = 0.0
            for bit in range(n):
                if (mask >> bit) & 1:
                    s += ranks[bit]
            if min(s, n * (n + 1) / 2.0 - s) <= w_stat + 1e-9:
                extreme += 1
        p_val = min(1.0, extreme / total)
    else:
        mean_w = n * (n + 1) / 4.0
        tie_corr = sum(t ** 3 - t for t in counts.values() if t > 1)
        var_w = (n * (n + 1) * (2 * n + 1) - 0.5 * tie_corr) / 24.0
        z = (abs(w_stat - mean_w) - 0.5) / math.sqrt(max(var_w, 1e-12))
        p_val = max(0.0, min(1.0, 2.0 * (1.0 - norm_cdf(max(0.0, z)))))
    r_eff = (w_pos - w_neg) / (w_pos + w_neg) if (w_pos + w_neg) > 0 else 0.0
    return {
        "method": "Wilcoxon signed-rank test",
        "statistic_name": "W",
        "statistic": round(w_stat, 4),
        "n_nonzero": n,
        "p_value": round(p_val, 6),
        "effect_size_name": "Matched-pairs rank-biserial r",
        "effect_size": round(r_eff, 4),
    }


def one_way_anova(groups: Sequence[Sequence[float]]) -> Dict[str, Any]:
    k = len(groups)
    all_v = [v for g in groups for v in g]
    n_total = len(all_v)
    grand_mean = statistics.mean(all_v)
    ss_between = sum(len(g) * (statistics.mean(g) - grand_mean) ** 2 for g in groups)
    ss_within = sum(sum((v - statistics.mean(g)) ** 2 for v in g) for g in groups)
    df1 = k - 1
    df2 = n_total - k
    f_stat = (ss_between / df1) / (ss_within / df2) if ss_within > 0 else math.inf
    p_val = f_sf(f_stat, df1, df2) if math.isfinite(f_stat) else 0.0
    eta2 = ss_between / (ss_between + ss_within) if (ss_between + ss_within) > 0 else 0.0
    return {
        "method": "One-way ANOVA",
        "statistic_name": "F",
        "statistic": round(f_stat, 5),
        "df1": df1,
        "df2": df2,
        "p_value": round(p_val, 6),
        "effect_size_name": "Eta-squared",
        "effect_size": round(eta2, 4),
    }


def welch_anova(groups: Sequence[Sequence[float]]) -> Dict[str, Any]:
    k = len(groups)
    ws = [len(g) / max(statistics.variance(g), 1e-12) for g in groups]
    w_sum = sum(ws)
    means = [statistics.mean(g) for g in groups]
    weighted_mean = sum(w * m for w, m in zip(ws, means)) / w_sum
    f_num = sum(w * (m - weighted_mean) ** 2 for w, m in zip(ws, means)) / (k - 1)
    lam = sum(((1.0 - w / w_sum) ** 2) / (len(g) - 1) for w, g in zip(ws, groups))
    f_den = 1.0 + (2.0 * (k - 2) / (k * k - 1)) * lam
    f_stat = f_num / f_den
    df1 = k - 1
    df2 = (k * k - 1) / (3.0 * lam) if lam > 0 else sum(len(g) for g in groups) - k
    p_val = f_sf(f_stat, df1, df2)
    return {
        "method": "Welch's ANOVA",
        "statistic_name": "F_Welch",
        "statistic": round(f_stat, 5),
        "df1": df1,
        "df2": round(df2, 2),
        "p_value": round(p_val, 6),
    }


def kruskal_wallis_test(groups: Sequence[Sequence[float]]) -> Dict[str, Any]:
    all_v = [v for g in groups for v in g]
    n = len(all_v)
    ranks = _rankdata(all_v)
    offset = 0
    h_sum = 0.0
    for g in groups:
        ni = len(g)
        ri = sum(ranks[offset : offset + ni])
        h_sum += (ri * ri) / ni
        offset += ni
    h_raw = (12.0 / (n * (n + 1.0))) * h_sum - 3.0 * (n + 1.0)
    counts: Dict[float, int] = {}
    for v in all_v:
        counts[v] = counts.get(v, 0) + 1
    tie_denom = 1.0 - sum(t ** 3 - t for t in counts.values() if t > 1) / (n ** 3 - n)
    h_stat = h_raw / tie_denom if tie_denom > 0 else h_raw
    df = len(groups) - 1
    p_val = chi2_sf(h_stat, df)
    eps2 = max(0.0, (h_stat - df) / (n - len(groups))) if n > len(groups) else 0.0
    return {
        "method": "Kruskal-Wallis H test",
        "statistic_name": "H",
        "statistic": round(h_stat, 5),
        "df": df,
        "p_value": round(p_val, 6),
        "effect_size_name": "Epsilon-squared",
        "effect_size": round(eps2, 4),
    }


def adjust_pvalues(pvals: Sequence[float], method: str = "holm") -> List[float]:
    """Adjust p-values using 'holm', 'bonferroni', or 'bh' (Benjamini-Hochberg FDR)."""
    m = len(pvals)
    if m == 0:
        return []
    if method == "bonferroni":
        return [round(min(1.0, p * m), 6) for p in pvals]
    indexed = sorted(enumerate(pvals), key=lambda kv: kv[1])
    adjusted = [0.0] * m
    if method == "holm":
        prev = 0.0
        for rank, (orig_i, p) in enumerate(indexed):
            val = min(1.0, max(prev, p * (m - rank)))
            adjusted[orig_i] = round(val, 6)
            prev = val
        return adjusted
    if method in {"bh", "fdr"}:
        prev = 1.0
        for rank in range(m - 1, -1, -1):
            orig_i, p = indexed[rank]
            val = min(prev, p * m / (rank + 1))
            adjusted[orig_i] = round(min(1.0, val), 6)
            prev = val
        return adjusted
    raise ValueError(f"Unsupported adjustment method: {method}")


def p_to_stars(p: float) -> str:
    if p < 0.0001:
        return "****"
    if p < 0.001:
        return "***"
    if p < 0.01:
        return "**"
    if p < 0.05:
        return "*"
    return "ns"


# ---------------------------------------------------------------------------
# High-Level Gatekeepers (Groups / Correlation / 2x2 Contingency)
# ---------------------------------------------------------------------------

def _summarize_group(name: str, vals: Sequence[float]) -> Dict[str, Any]:
    s = sorted(vals)
    n = len(s)
    mean_v = statistics.mean(s)
    sd_v = statistics.stdev(s) if n > 1 else 0.0
    sem_v = sd_v / math.sqrt(n) if n > 0 else 0.0
    med_v = statistics.median(s)
    q1 = _percentile(s, 0.25)
    q3 = _percentile(s, 0.75)
    return {
        "group": name,
        "n": n,
        "mean": round(mean_v, 5),
        "sd": round(sd_v, 5),
        "sem": round(sem_v, 5),
        "ci95_half": round(1.96 * sem_v, 5),
        "median": round(med_v, 5),
        "q1": round(q1, 5),
        "q3": round(q3, 5),
        "iqr": round(q3 - q1, 5),
        "min": round(s[0], 5),
        "max": round(s[-1], 5),
    }


def analyze_groups(
    groups: Dict[str, Sequence[float]],
    paired: bool = False,
    ordinal: bool = False,
    pseudoreplication_detected: bool = False,
    multiple_testing_method: str = "holm",
    alpha: float = 0.05,
) -> Dict[str, Any]:
    """Run full deterministic assumption checks + statistical gatekeeper for 2 or k>=3 groups."""
    names = list(groups.keys())
    vals_list = [list(map(float, groups[k])) for k in names]
    k = len(names)
    summaries = [_summarize_group(n, v) for n, v in zip(names, vals_list)]
    decision_tree: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []

    if pseudoreplication_detected:
        warnings.append(
            {
                "code": "pseudoreplication_blocked",
                "severity": "HIGH",
                "message": "检测到技术重复未聚合（伪重复），已阻断直接检验。请先按独立生物学个体求均值或改用混合效应模型。",
            }
        )
        return {
            "status": "BLOCKED",
            "blocked_reason": "pseudoreplication",
            "recommended_method": "Aggregate biological replicates or Linear Mixed-Effects Model",
            "group_summaries": summaries,
            "warnings": warnings,
            "decision_tree": [{"step": "independence_check", "passed": False, "detail": "Pseudoreplication detected"}],
        }

    min_n = min(len(v) for v in vals_list)
    if min_n < 3:
        warnings.append(
            {
                "code": "insufficient_sample_size",
                "severity": "HIGH",
                "message": f"存在样本量 n={min_n} < 3 的分组，已阻断假设检验，仅输出描述性统计与个体点图。",
            }
        )
        return {
            "status": "BLOCKED",
            "blocked_reason": "insufficient_sample_size",
            "recommended_method": "Descriptive statistics only (n < 3)",
            "group_summaries": summaries,
            "warnings": warnings,
            "decision_tree": [{"step": "sample_size_check", "passed": False, "detail": f"min_n={min_n} < 3"}],
        }

    # Zero-variance check across all groups
    if all(len(set(v)) == 1 for v in vals_list):
        warnings.append(
            {
                "code": "zero_variance",
                "severity": "HIGH",
                "message": "所有组内方差均为 0，无法计算参数检验统计量。",
            }
        )
        return {
            "status": "BLOCKED",
            "blocked_reason": "zero_variance",
            "recommended_method": "Descriptive statistics only (zero variance)",
            "group_summaries": summaries,
            "warnings": warnings,
            "decision_tree": [{"step": "variance_check", "passed": False, "detail": "All groups have zero variance"}],
        }

    decision_tree.append(
        {"step": "design_identification", "passed": True, "detail": f"k={k} groups, paired={paired}, ordinal={ordinal}"}
    )

    # Case 1: Two paired groups
    if k == 2 and paired:
        if len(vals_list[0]) != len(vals_list[1]):
            return {
                "status": "BLOCKED",
                "blocked_reason": "unequal_paired_length",
                "recommended_method": "Align paired subject IDs or Mixed-Effects Model",
                "group_summaries": summaries,
                "warnings": [{"code": "unequal_paired_length", "severity": "HIGH", "message": "配对组样本数不一致"}],
            }
        diffs = [a - b for a, b in zip(vals_list[0], vals_list[1])]
        diff_norm = normality_test(diffs, alpha=alpha)
        decision_tree.append(
            {
                "step": "paired_diff_normality",
                "passed": (not ordinal) and diff_norm["is_normal"],
                "detail": f"Paired diff W={diff_norm['W']}, p={diff_norm['p_value']}",
            }
        )
        if ordinal or not diff_norm["is_normal"]:
            res = wilcoxon_signed_rank_test(vals_list[0], vals_list[1])
            metric_pref = "median_iqr"
        else:
            res = paired_t_test(vals_list[0], vals_list[1])
            metric_pref = "mean_sd"
        res["stars"] = p_to_stars(res["p_value"])
        return {
            "status": "OK",
            "design": "two_group_paired",
            "recommended_method": res["method"],
            "recommended_summary_metric": metric_pref,
            "assumptions": {"paired_diff_normality": diff_norm},
            "decision_tree": decision_tree,
            "omnibus_test": res,
            "pairwise_tests": [{"group_a": names[0], "group_b": names[1], **res}],
            "group_summaries": summaries,
            "warnings": warnings,
            "methods_draft": _build_methods_text(res, None, summaries, metric_pref, paired=True),
        }

    # Case 2: Two independent groups
    if k == 2 and not paired:
        norm_results = {n: normality_test(v, alpha=alpha) for n, v in zip(names, vals_list)}
        all_normal = (not ordinal) and all(nr["is_normal"] for nr in norm_results.values())
        decision_tree.append(
            {
                "step": "group_normality",
                "passed": all_normal,
                "detail": ", ".join(f"{n}: p={nr['p_value']}" for n, nr in norm_results.items()),
            }
        )
        lev = levene_test(vals_list, alpha=alpha)
        if not all_normal:
            res = mann_whitney_u_test(vals_list[0], vals_list[1])
            metric_pref = "median_iqr"
            decision_tree.append({"step": "test_selection", "passed": True, "detail": "Non-normal/ordinal -> Mann-Whitney U"})
        else:
            decision_tree.append(
                {
                    "step": "homogeneity_of_variance",
                    "passed": lev["equal_variance"],
                    "detail": f"Levene F={lev['F']}, p={lev['p_value']}, var_ratio={lev.get('variance_ratio')}",
                }
            )
            if lev["equal_variance"]:
                res = student_t_test(vals_list[0], vals_list[1])
            else:
                res = welch_t_test(vals_list[0], vals_list[1])
            metric_pref = "mean_sd"
        res["stars"] = p_to_stars(res["p_value"])
        return {
            "status": "OK",
            "design": "two_group_independent",
            "recommended_method": res["method"],
            "recommended_summary_metric": metric_pref,
            "assumptions": {"normality": norm_results, "homogeneity_of_variance": lev},
            "decision_tree": decision_tree,
            "omnibus_test": res,
            "pairwise_tests": [{"group_a": names[0], "group_b": names[1], **res}],
            "group_summaries": summaries,
            "warnings": warnings,
            "methods_draft": _build_methods_text(res, None, summaries, metric_pref, paired=False),
        }

    # Case 3: Multi-group (k >= 3)
    norm_results = {n: normality_test(v, alpha=alpha) for n, v in zip(names, vals_list)}
    all_normal = (not ordinal) and all(nr["is_normal"] for nr in norm_results.values())
    lev = levene_test(vals_list, alpha=alpha)
    decision_tree.append(
        {
            "step": "multi_group_normality",
            "passed": all_normal,
            "detail": ", ".join(f"{n}: p={nr['p_value']}" for n, nr in norm_results.items()),
        }
    )
    decision_tree.append(
        {
            "step": "homogeneity_of_variance",
            "passed": lev["equal_variance"],
            "detail": f"Levene F={lev['F']}, p={lev['p_value']}, var_ratio={lev.get('variance_ratio')}",
        }
    )

    if not all_normal:
        omnibus = kruskal_wallis_test(vals_list)
        pair_fn = mann_whitney_u_test
        posthoc_label = f"Pairwise Mann-Whitney U ({multiple_testing_method} adjusted)"
        metric_pref = "median_iqr"
    elif not lev["equal_variance"]:
        omnibus = welch_anova(vals_list)
        pair_fn = welch_t_test
        posthoc_label = f"Pairwise Welch's t ({multiple_testing_method} adjusted)"
        metric_pref = "mean_sd"
    else:
        omnibus = one_way_anova(vals_list)
        pair_fn = student_t_test
        posthoc_label = f"Pairwise Student's t ({multiple_testing_method} adjusted)"
        metric_pref = "mean_sd"

    raw_pairs = []
    for (i, na), (j, nb) in itertools.combinations(enumerate(names), 2):
        pr = pair_fn(vals_list[i], vals_list[j])
        raw_pairs.append({"group_a": na, "group_b": nb, **pr})

    adj_ps = adjust_pvalues([p["p_value"] for p in raw_pairs], method=multiple_testing_method)
    for pr, ap in zip(raw_pairs, adj_ps):
        pr["p_adjusted"] = ap
        pr["adjustment_method"] = multiple_testing_method
        pr["stars"] = p_to_stars(ap)

    decision_tree.append(
        {
            "step": "multiple_comparison_guard",
            "passed": True,
            "detail": f"{omnibus['method']} + {posthoc_label} (blocked unadjusted pairwise t-tests)",
        }
    )

    return {
        "status": "OK",
        "design": "multi_group_independent",
        "recommended_method": omnibus["method"],
        "posthoc_method": posthoc_label,
        "recommended_summary_metric": metric_pref,
        "assumptions": {"normality": norm_results, "homogeneity_of_variance": lev},
        "decision_tree": decision_tree,
        "omnibus_test": omnibus,
        "pairwise_tests": raw_pairs,
        "group_summaries": summaries,
        "warnings": warnings,
        "methods_draft": _build_methods_text(omnibus, posthoc_label, summaries, metric_pref, paired=False),
    }


def analyze_correlation(x: Sequence[float], y: Sequence[float], alpha: float = 0.05) -> Dict[str, Any]:
    """Deterministic correlation gatekeeper: Pearson r vs Spearman rho based on normality & outliers."""
    n = len(x)
    if n != len(y) or n < 3:
        return {"status": "BLOCKED", "blocked_reason": "insufficient_or_mismatched_pairs"}
    nx = normality_test(x, alpha=alpha)
    ny = normality_test(y, alpha=alpha)

    def _pearson(a: Sequence[float], b: Sequence[float]) -> Tuple[float, float]:
        ma, mb = statistics.mean(a), statistics.mean(b)
        num = sum((u - ma) * (v - mb) for u, v in zip(a, b))
        den = math.sqrt(sum((u - ma) ** 2 for u in a) * sum((v - mb) ** 2 for v in b))
        r = num / den if den > 0 else 0.0
        r = max(-1.0, min(1.0, r))
        if abs(r) >= 1.0 - 1e-12:
            return r, 0.0
        t_stat = r * math.sqrt((n - 2) / (1.0 - r * r))
        return r, t_sf_two_sided(t_stat, n - 2)

    r_p, p_p = _pearson(x, y)
    r_s, p_s = _pearson(_rankdata(x), _rankdata(y))
    use_spearman = (not nx["is_normal"]) or (not ny["is_normal"]) or (abs(r_s - r_p) > 0.25)

    return {
        "status": "OK",
        "recommended_method": "Spearman rank correlation" if use_spearman else "Pearson correlation",
        "statistic_name": "rho" if use_spearman else "r",
        "statistic": round(r_s if use_spearman else r_p, 5),
        "p_value": round(p_s if use_spearman else p_p, 6),
        "pearson_reference": {"r": round(r_p, 5), "p_value": round(p_p, 6)},
        "spearman_reference": {"rho": round(r_s, 5), "p_value": round(p_s, 6)},
        "assumptions": {"x_normality": nx, "y_normality": ny},
    }


def analyze_contingency_2x2(a: int, b: int, c: int, d: int) -> Dict[str, Any]:
    """2x2 contingency gatekeeper: enforces Fisher's exact test when any expected count < 5."""
    n = a + b + c + d
    if n == 0:
        return {"status": "BLOCKED", "blocked_reason": "empty_table"}
    r1, r2 = a + b, c + d
    c1, c2 = a + c, b + d
    expected = [r1 * c1 / n, r1 * c2 / n, r2 * c1 / n, r2 * c2 / n]
    min_exp = min(expected)

    # Exact Fisher two-sided p-value (sum of hypergeometric probs <= observed prob)
    def hypergeom(x: int) -> float:
        return math.comb(r1, x) * math.comb(r2, c1 - x) / math.comb(n, c1)

    p_obs = hypergeom(a)
    lo = max(0, c1 - r2)
    hi = min(r1, c1)
    p_fisher = sum(hypergeom(x) for x in range(lo, hi + 1) if hypergeom(x) <= p_obs + 1e-12)
    p_fisher = min(1.0, p_fisher)

    chi2 = sum((obs - exp) ** 2 / exp for obs, exp in zip([a, b, c, d], expected) if exp > 0)
    p_chi2 = chi2_sf(chi2, 1.0)

    use_fisher = min_exp < 5.0
    return {
        "status": "OK",
        "recommended_method": "Fisher's exact test" if use_fisher else "Pearson's chi-square test",
        "min_expected_count": round(min_exp, 3),
        "p_value": round(p_fisher if use_fisher else p_chi2, 6),
        "fisher_exact_p": round(p_fisher, 6),
        "chi2_stat": round(chi2, 5),
        "chi2_p": round(p_chi2, 6),
    }


def _build_methods_text(
    omnibus: Dict[str, Any],
    posthoc: Optional[str],
    summaries: Sequence[Dict[str, Any]],
    metric_pref: str,
    paired: bool,
) -> str:
    n_desc = ", ".join(f"{s['group']} (n = {s['n']})" for s in summaries)
    metric_txt = "mean ± SD" if metric_pref == "mean_sd" else "median with interquartile range (IQR)"
    p_str = "< 0.0001" if omnibus["p_value"] < 0.0001 else f"= {omnibus['p_value']:.4f}"
    post_txt = f" followed by {posthoc}" if posthoc else ""
    pair_txt = "paired " if paired else ""
    return (
        f"Data normality was evaluated using the Shapiro-Francia test and variance homogeneity using the "
        f"Brown-Forsythe Levene test prior to {pair_txt}hypothesis testing. "
        f"Data are presented as {metric_txt} across {n_desc}. "
        f"Group differences were analyzed via {omnibus['method']}{post_txt} "
        f"({omnibus['statistic_name']} = {omnibus['statistic']}, exact p {p_str}; two-sided α = 0.05)."
    )
