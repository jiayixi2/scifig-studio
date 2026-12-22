# SciFig Studio (`dsh-scifig-studio` v0.4.1)

**A Zero-Dependency Scientific Figure Composer, Deterministic Statistical Gatekeeper & Pre-Submission Linter Plugin for Bohrium Science Space**

[![Version](https://img.shields.io/badge/version-0.4.1-1F3864?style=flat-square)](./package.json)
[![CI](https://github.com/jiayixi2/scifig-studio/actions/workflows/ci.yml/badge.svg)](https://github.com/jiayixi2/scifig-studio/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-0F766E?style=flat-square)](./LICENSE)
[![Python](https://img.shields.io/badge/Python-3.12%20stdlib%20only-3776AB?style=flat-square)](./skills/quick-data-chart/scripts/stats_gatekeeper.py)
[![Platform](https://img.shields.io/badge/Host-Bohrium%20Science%20Space%20%7C%20Standalone%20Web-4B5563?style=flat-square)](./docs/bohrium-host-bridge.md)

> **Why SciFig Studio?**
> General-purpose LLMs routinely hallucinate p-values, misapply parametric tests to skewed small-sample biomedical data, render garbled labels in generated figures, and break journal column widths. **SciFig Studio** combines an intuitive, 100% offline visual workspace with **deterministic Python verification engines**—separating creative layout from exact statistical computation and journal compliance linting.

---

## System Architecture

```mermaid
flowchart LR
    A["User Inputs\n(CSV/TSV Tables, Sub-Figures,\nMethods / Pathway Text)"] --> B["scifig-router\n(Multi-Skill Agent Router)"]
    B --> C1["quick-data-chart\n(Data Visualization Skill)"]
    B --> C2["panel-composer\n(Multi-Panel Layout Skill)"]
    B --> C3["academic-diagram\n(Editable Vector Diagram Skill)"]

    C1 --> D1["data_auditor.py\n(LOD/BDL, Unit Normalization,\n96-Well Plate, IQR+MAD Outliers)"]
    D1 --> D2["stats_gatekeeper.py\n(939-LOC Pure-Python Exact Engine:\nShapiro-Francia, Levene, t/Welch,\nMann-Whitney, ANOVA/KW, p-Adjust)"]
    D2 --> D3["figure_spec_builder.py\n(Deterministic Spec & Source Data)"]

    C2 --> D4["figure_linter.py\n(6-Check Journal Compliance:\nNature/Science/Cell/Lancet)"]

    D3 --> E["Standalone Interactive Web Studio\n(ui/index.html + BohriumHostBridge v1)"]
    D4 --> E
    C3 --> E
    E --> F["Publication-Ready Exports\n(300 DPI PNG / Vector SVG /\nJoint Figure Legend / .scifig.json)"]
```

---

## Key Capabilities

### 1. Deterministic Statistical Gatekeeper (`skills/quick-data-chart/scripts/stats_gatekeeper.py` — 939 LOC)
A pure Python standard-library statistical engine guaranteeing **zero numeric hallucination**:
- **Exact Distribution Functions**: Pure-Python implementations of `norm_cdf`, Acklam's `norm_ppf` (error $< 1.15 \times 10^{-9}$), regularized incomplete Beta (`betainc`), incomplete Gamma (`gammaincc`), and exact two-sided `t`, `F`, and $\chi^2$ survival functions.
- **Automated Assumption & Method Selection**: Runs Shapiro-Francia normality checks and Levene's homogeneity-of-variance tests to automatically route between Student's *t*-test, Welch's *t*-test, Mann-Whitney *U*, Paired *t*, Wilcoxon Signed-Rank, One-Way ANOVA, Welch ANOVA, and Kruskal-Wallis tests—plus multiple-testing p-value adjustment and publication-ready Methods drafts.
- **Guardrail Validation**: Verified against **30 statistical trap blind-test cases (30/30 passed)** covering skewed distributions, unequal variances, small-sample dynamite plots, and improper outlier removal.

### 2. Biomedical Dirty-Table Auditor (`skills/quick-data-chart/scripts/data_auditor.py` — 362 LOC)
- Detects left-censored bioanalytical entries (`<LOD`, `<LOQ`, `ND`, `BDL`, `BLQ`).
- Parses and audits mixed physical/chemical units (`mg/L`, `ug/mL`, `μM`, `mmol/L`, `%`, `ppm`, `ppb`) and 96-well plate identifiers (`A1`–`H12`).
- Dual-method outlier diagnostics (**1.5× / 3× IQR** + **Modified Z-score / MAD**) with reproducible cleaning logs instead of silent deletion.

### 3. Pre-Submission Publication Figure Linter (`skills/panel-composer/scripts/figure_linter.py` — 235 LOC)
Scores and validates multi-panel figures across **6 objective journal criteria** (*Nature*, *Science*, *Cell*, *The Lancet*, and 16:9 Presentation presets):
1. Physical column width compliance (e.g., *Nature* single `89 mm` / double `183 mm`, *Cell* `174 mm`, *Science* `120 mm`)
2. Print export resolution ($\ge 300\text{ DPI}$)
3. Effective printed minimum font size ($\ge 5\text{ pt}$ floor, $\ge 7\text{ pt}$ recommended)
4. Colorblind safety (flags high-risk deuteranopia/protanopia red-green collisions)
5. Cross-panel font-family consistency
6. Statistical visual guardrails (flags small-sample dynamite bar plots without individual data points when $n \le 15$)

### 4. Interactive Multi-Panel Studio & Host Bridge (`ui/index.html` + `lib/client.js` + `docs/bohrium-host-bridge.md`)
- **Multi-Panel Composer (`Fig 1a/b/c/d`)**: Drag-and-drop PNG/JPG/SVG panels, unify journal grid geometry and Arial panel labels (`a, b, c` / `A, B, C`), export **300 DPI PNG / Vector SVG** and combined Figure Legends.
- **Text-to-Editable Vector Diagrams**: Converts step-by-step experimental/pathway syntax (`Title | Description`) into editable, zero-garbled-text SVG diagrams ready for insertion as `Fig 1a`.
- **Bidirectional Host Protocol (`BohriumHostBridge v1`)**: Connects natively to Bohrium Science Space (`window.bohrium` / `postMessage`) for workspace file I/O, `.scifig.json` versioned project snapshots, and agent follow-up triggers—gracefully degrading to 100% standalone offline mode in any local browser.

---

## Repository Structure

```text
scifig-studio/
├── package.json                  # DSH / Bohrium plugin manifest (v0.4.1, MIT)
├── cordis.patch.yml              # Host integration patch configuration
├── lib/
│   ├── index.js                  # Plugin entry point
│   └── client.js                 # Client-side bridge & lifecycle hooks
├── ui/
│   └── index.html                # Standalone 100% offline interactive studio UI
├── docs/
│   └── bohrium-host-bridge.md    # BohriumHostBridge v1 bidirectional protocol spec
└── skills/
    ├── scifig-router/SKILL.md    # Top-level multi-skill router
    ├── academic-diagram/SKILL.md # Editable vector pathway/workflow diagram skill
    ├── panel-composer/
    │   ├── SKILL.md
    │   └── scripts/figure_linter.py
    └── quick-data-chart/
        ├── SKILL.md
        └── scripts/
            ├── data_auditor.py
            ├── stats_gatekeeper.py
            └── figure_spec_builder.py
```

---

## Quick Start (Zero External Dependencies)

### Option 1: Launch the Interactive Studio Locally in Your Browser
No build step or `npm install` required:
```bash
git clone https://github.com/jiayixi2/scifig-studio.git
cd scifig-studio
open ui/index.html   # macOS (or open directly in Chrome / Edge / Safari)
```

### Option 2: Run the Deterministic Python Engines Directly
Requires only **Python 3.10+** (zero third-party packages):

```python
import sys
sys.path.insert(0, "skills/quick-data-chart/scripts")
sys.path.insert(0, "skills/panel-composer/scripts")

import stats_gatekeeper as sg
import figure_linter as fl

# 1. Run deterministic assumption checks + statistical test selection
report = sg.analyze_groups({
    "Control": [1.2, 1.4, 1.1, 1.5, 1.3, 1.2],
    "Treatment": [2.8, 3.1, 2.6, 3.4, 2.9, 3.0],
})
print(report["recommended_method"], "|", report["recommended_summary_metric"])
print(report["methods_draft"])

# 2. Lint a Nature double-column figure specification before submission
lint = fl.lint_figure({
    "journal_key": "nature_double",
    "width_mm": 183,
    "dpi": 300,
    "min_font_pt": 7,
    "colors": ["#0072B2", "#D55E00"],
    "chart_type": "bar_with_points",
    "min_group_n": 6,
})
print("Lint Score:", lint["score"], "| Overall:", lint["overall"])
```

### Option 3: Run the Automated Test Suite
```bash
python3 -m unittest discover -s tests -v
```

---

## License

MIT License — see [LICENSE](./LICENSE) for details.
