"""
core/visualization.py
---------------------
Advanced Visualization Engine supporting 10 chart types:
1. bar
2. horizontal_bar
3. line
4. area
5. histogram
6. pie
7. scatter
8. box
9. heatmap
10. correlation_matrix

Includes automatic chart recommendation, deterministic validation,
missing-value handling, crisp high-contrast analytics styling, and PNG export.
"""

from __future__ import annotations

import os
import uuid
import warnings as py_warnings
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from core.profiling import DatasetProfile, profile_dataset

SUPPORTED_CHART_TYPES = (
    "bar",
    "horizontal_bar",
    "line",
    "area",
    "histogram",
    "pie",
    "scatter",
    "box",
    "heatmap",
    "correlation_matrix",
)

# Multi-series palette matching the GlassDash emerald / sand / terracotta / teal / gold bars
_LIGHT_PALETTE = [
    "#4F9D7A", "#C8B58A", "#D48470", "#5BB5AF",
    "#C99B4E", "#6E9A7D", "#B87356", "#8A9486",
]
_DARK_PALETTE = [
    "#58B388", "#D8C7A0", "#DF8B78", "#66C4BE",
    "#D6A85A", "#77B28C", "#E0977B", "#9BB0A5",
]

_THEME_TOKENS = {
    "light": {
        "fig_bg": "#FFFFFF",
        "ax_bg": "#FAF9F5",
        "text": "#252820",
        "muted": "#777C70",
        "spine": "#DEDCD2",
        "grid": "#EAE7DE",
        "edge": "#FFFFFF",
        "palette": _LIGHT_PALETTE,
    },
    "dark": {
        "fig_bg": "#16231D",
        "ax_bg": "#131E19",
        "text": "#F1F5F2",
        "muted": "#9AA8A0",
        "spine": "#263830",
        "grid": "#203029",
        "edge": "#16231D",
        "palette": _DARK_PALETTE,
    },
}


@dataclass
class ChartSpec:
    """Configuration for generating a single chart."""

    chart_type: str
    title: str = ""
    x_col: Optional[str] = None
    y_col: Optional[str] = None
    color_col: Optional[str] = None
    aggregation: str = "sum"  # sum, mean, count, median
    top_n: int = 12
    bins: int = 20
    theme: str = "light"


@dataclass
class ChartArtifact:
    """Generated chart metadata and file path."""

    chart_type: str
    title: str
    path: str
    description: str = ""
    columns_used: List[str] = field(default_factory=list)


def _get_tokens(theme: str) -> Dict[str, Any]:
    return _THEME_TOKENS["dark"] if theme == "dark" else _THEME_TOKENS["light"]


def _apply_chart_style(fig: plt.Figure, ax: plt.Axes, theme: str = "light") -> Dict[str, Any]:
    """Apply warm editorial light or dark styling with accessible contrast."""
    tok = _get_tokens(theme)
    fig.patch.set_facecolor(tok["fig_bg"])
    ax.set_facecolor(tok["ax_bg"])
    ax.tick_params(colors=tok["muted"], labelsize=9)
    ax.xaxis.label.set_color(tok["text"])
    ax.yaxis.label.set_color(tok["text"])
    ax.title.set_color(tok["text"])
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("bottom", "left"):
        ax.spines[spine].set_color(tok["spine"])
    ax.grid(True, linestyle="--", linewidth=0.6, alpha=0.55, color=tok["grid"])
    ax.set_axisbelow(True)
    return tok


def _save_figure(fig: plt.Figure, output_dir: str, prefix: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    path = str(Path(output_dir) / f"{prefix}_{uuid.uuid4().hex[:8]}.png")
    fig.tight_layout()
    fig.savefig(path, dpi=140, facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return path


def _truncate_label(val: Any, max_len: int = 24) -> str:
    s = str(val)
    return s if len(s) <= max_len else s[: max_len - 3] + "..."


def _aggregate_xy(
    df: pd.DataFrame,
    x_col: str,
    y_col: Optional[str],
    agg: str,
    top_n: int,
) -> pd.Series:
    if y_col and y_col in df.columns and pd.api.types.is_numeric_dtype(df[y_col]):
        clean = df[[x_col, y_col]].dropna(subset=[x_col, y_col])
        if clean.empty:
            raise ValueError(f"No valid non-null pairs for '{x_col}' and '{y_col}'.")
        grouped = clean.groupby(x_col, observed=False)[y_col]
        if agg == "mean":
            s = grouped.mean()
        elif agg == "median":
            s = grouped.median()
        elif agg == "count":
            s = grouped.count()
        else:
            s = grouped.sum()
    else:
        clean = df[x_col].dropna()
        if clean.empty:
            raise ValueError(f"Column '{x_col}' contains only missing values.")
        s = clean.value_counts()

    return s.sort_values(ascending=False).head(top_n)


def render_chart(
    df: pd.DataFrame,
    spec: ChartSpec,
    output_dir: str,
) -> ChartArtifact:
    """
    Validate and render a single chart described by `spec` into `output_dir`.
    Raises ValueError on invalid inputs or insufficient data.
    """
    if df is None or df.empty:
        raise ValueError("Cannot render chart from an empty dataset.")
    ctype = spec.chart_type
    if ctype not in SUPPORTED_CHART_TYPES:
        raise ValueError(f"Unsupported chart type '{ctype}'. Supported: {', '.join(SUPPORTED_CHART_TYPES)}")

    # 1. BAR & 2. HORIZONTAL BAR
    if ctype in ("bar", "horizontal_bar"):
        if not spec.x_col or spec.x_col not in df.columns:
            raise ValueError("Bar chart requires a valid categorical/group column (x_col).")
        series = _aggregate_xy(df, spec.x_col, spec.y_col, spec.aggregation, spec.top_n)
        labels = [_truncate_label(k) for k in series.index]
        vals = series.values.astype(float)
        metric_label = f"{spec.aggregation}({spec.y_col})" if spec.y_col else "Count"
        title = spec.title or f"{metric_label} by {spec.x_col}"

        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        tok = _apply_chart_style(fig, ax, spec.theme)
        pal = tok["palette"]

        if ctype == "bar":
            bar_colors = [pal[i % len(pal)] for i in range(len(labels))]
            ax.bar(labels, vals, color=bar_colors, edgecolor="none", width=0.58)
            ax.set_xlabel(spec.x_col, fontsize=10)
            ax.set_ylabel(metric_label, fontsize=10)
            plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
            if float(np.nanmin(vals)) >= 0:
                ax.set_ylim(bottom=0)
        else:
            y_pos = np.arange(len(labels))
            bar_colors = [pal[i % len(pal)] for i in range(len(labels))][::-1]
            ax.barh(y_pos, vals[::-1], color=bar_colors, edgecolor="none", height=0.58)
            ax.set_yticks(y_pos)
            ax.set_yticklabels(labels[::-1])
            ax.set_xlabel(metric_label, fontsize=10)
            ax.set_ylabel(spec.x_col, fontsize=10)
            if float(np.nanmin(vals)) >= 0:
                ax.set_xlim(left=0)

        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        path = _save_figure(fig, output_dir, ctype)
        cols = [c for c in (spec.x_col, spec.y_col) if c]
        return ChartArtifact(ctype, title, path, f"{metric_label} across top {len(series)} categories of {spec.x_col}.", cols)

    # 3. LINE & 4. AREA
    if ctype in ("line", "area"):
        if not spec.x_col or spec.x_col not in df.columns:
            raise ValueError(f"{ctype.title()} chart requires a valid x_col.")
        if not spec.y_col or spec.y_col not in df.columns:
            raise ValueError(f"{ctype.title()} chart requires a valid numeric y_col.")
        if not pd.api.types.is_numeric_dtype(df[spec.y_col]):
            raise ValueError(f"Column '{spec.y_col}' must be numeric for a {ctype} chart.")

        work = df[[spec.x_col, spec.y_col]].dropna().copy()
        if work.empty:
            raise ValueError(f"No valid non-null rows for '{spec.x_col}' and '{spec.y_col}'.")

        # Try datetime sorting when x_col is date-like
        if not pd.api.types.is_numeric_dtype(work[spec.x_col].dtype):
            with py_warnings.catch_warnings():
                py_warnings.simplefilter("ignore", UserWarning)
                parsed_dt = pd.to_datetime(work[spec.x_col], errors="coerce", format="mixed")
            if parsed_dt.notna().mean() >= 0.8:
                work["_sort_key"] = parsed_dt
                work = work.dropna(subset=["_sort_key"])
                grouped = work.groupby("_sort_key", observed=False)[spec.y_col].agg(
                    spec.aggregation if spec.aggregation in ("sum", "mean", "median", "count") else "sum"
                ).sort_index()
                x_vals = grouped.index
                y_vals = grouped.values.astype(float)
            else:
                grouped = work.groupby(spec.x_col, observed=False)[spec.y_col].agg(
                    spec.aggregation if spec.aggregation in ("sum", "mean", "median", "count") else "sum"
                ).head(40)
                x_vals = [_truncate_label(k, 16) for k in grouped.index]
                y_vals = grouped.values.astype(float)
        else:
            grouped = work.groupby(spec.x_col, observed=False)[spec.y_col].agg(
                spec.aggregation if spec.aggregation in ("sum", "mean", "median", "count") else "sum"
            ).sort_index()
            x_vals = grouped.index
            y_vals = grouped.values.astype(float)

        title = spec.title or f"{spec.y_col} Trend over {spec.x_col}"
        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        tok = _apply_chart_style(fig, ax, spec.theme)
        pal = tok["palette"]

        color = pal[1] if ctype == "line" else pal[0]
        ax.plot(x_vals, y_vals, color=color, linewidth=2.2, marker="o", markersize=4)
        if ctype == "area":
            ax.fill_between(range(len(x_vals)) if not isinstance(x_vals, pd.DatetimeIndex) and not np.issubdtype(np.asarray(x_vals).dtype, np.number) else x_vals, y_vals, color=color, alpha=0.25)
            if float(np.nanmin(y_vals)) >= 0:
                ax.set_ylim(bottom=0)

        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        ax.set_xlabel(spec.x_col, fontsize=10)
        ax.set_ylabel(f"{spec.aggregation}({spec.y_col})", fontsize=10)
        fig.autofmt_xdate(rotation=25)
        path = _save_figure(fig, output_dir, ctype)
        return ChartArtifact(ctype, title, path, f"Trend of {spec.y_col} across {spec.x_col}.", [spec.x_col, spec.y_col])

    # 5. HISTOGRAM
    if ctype == "histogram":
        target = spec.x_col or spec.y_col
        if not target or target not in df.columns:
            raise ValueError("Histogram requires a valid numeric column.")
        series = pd.to_numeric(df[target], errors="coerce").dropna()
        if series.empty:
            raise ValueError(f"Column '{target}' has no numeric values to plot.")

        title = spec.title or f"Distribution of {target}"
        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        tok = _apply_chart_style(fig, ax, spec.theme)
        pal = tok["palette"]
        bins = min(max(5, spec.bins), max(5, int(series.nunique())))
        ax.hist(series.values, bins=bins, color=pal[0], edgecolor=tok["edge"], alpha=0.88)
        ax.axvline(float(series.mean()), color=pal[1], linestyle="--", linewidth=1.7, label=f"Mean: {series.mean():.2f}")
        ax.axvline(float(series.median()), color=pal[2], linestyle=":", linewidth=1.8, label=f"Median: {series.median():.2f}")
        ax.legend(facecolor=tok["fig_bg"], edgecolor=tok["spine"], labelcolor=tok["text"], fontsize=8.5)
        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        ax.set_xlabel(target, fontsize=10)
        ax.set_ylabel("Frequency", fontsize=10)
        path = _save_figure(fig, output_dir, "hist")
        return ChartArtifact(ctype, title, path, f"Frequency distribution of {target} (n={len(series):,}).", [target])

    # 6. PIE
    if ctype == "pie":
        if not spec.x_col or spec.x_col not in df.columns:
            raise ValueError("Pie chart requires a valid categorical column (x_col).")
        counts = df[spec.x_col].dropna().astype(str).value_counts()
        if counts.empty:
            raise ValueError(f"Column '{spec.x_col}' has no non-null values.")
        top_n = min(spec.top_n, 7)
        if len(counts) > top_n:
            top = counts.head(top_n - 1)
            other_sum = int(counts.iloc[top_n - 1 :].sum())
            top = pd.concat([top, pd.Series({"Other": other_sum})])
        else:
            top = counts

        title = spec.title or f"Share of {spec.x_col}"
        tok = _get_tokens(spec.theme)
        pal = tok["palette"]
        fig, ax = plt.subplots(figsize=(6.5, 5.2))
        fig.patch.set_facecolor(tok["fig_bg"])
        ax.set_facecolor(tok["fig_bg"])
        wedges, texts, autotexts = ax.pie(
            top.values,
            labels=[_truncate_label(k, 18) for k in top.index],
            autopct="%1.1f%%",
            startangle=90,
            colors=pal[: len(top)],
            textprops={"color": tok["text"], "fontsize": 9},
            wedgeprops={"edgecolor": tok["fig_bg"], "linewidth": 1.2},
        )
        for at in autotexts:
            at.set_color("#FAF9F5" if spec.theme == "light" else "#20231F")
            at.set_fontweight("bold")
            at.set_fontsize(8.5)
        ax.set_title(title, fontsize=12, fontweight="bold", color=tok["text"], pad=12)
        path = _save_figure(fig, output_dir, "pie")
        return ChartArtifact(ctype, title, path, f"Category share breakdown for {spec.x_col}.", [spec.x_col])

    # 7. SCATTER
    if ctype == "scatter":
        if not spec.x_col or not spec.y_col or spec.x_col not in df.columns or spec.y_col not in df.columns:
            raise ValueError("Scatter plot requires two valid numeric columns (x_col and y_col).")
        x_s = pd.to_numeric(df[spec.x_col], errors="coerce")
        y_s = pd.to_numeric(df[spec.y_col], errors="coerce")
        valid = pd.DataFrame({"x": x_s, "y": y_s}).dropna()
        if len(valid) < 2:
            raise ValueError("Scatter plot needs at least 2 valid numeric pairs.")
        # Downsample very large scatter clouds for crisp, fast rendering
        if len(valid) > 5000:
            valid = valid.sample(5000, random_state=42)

        title = spec.title or f"{spec.y_col} vs {spec.x_col}"
        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        tok = _apply_chart_style(fig, ax, spec.theme)
        pal = tok["palette"]
        ax.scatter(valid["x"], valid["y"], color=pal[1], alpha=0.72, edgecolors=tok["edge"], linewidths=0.4, s=36)
        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        ax.set_xlabel(spec.x_col, fontsize=10)
        ax.set_ylabel(spec.y_col, fontsize=10)
        path = _save_figure(fig, output_dir, "scatter")
        return ChartArtifact(ctype, title, path, f"Relationship between {spec.x_col} and {spec.y_col}.", [spec.x_col, spec.y_col])

    # 8. BOX PLOT
    if ctype == "box":
        target_num = spec.y_col or spec.x_col
        if not target_num or target_num not in df.columns:
            raise ValueError("Box plot requires a valid numeric column.")
        y_s = pd.to_numeric(df[target_num], errors="coerce")
        if y_s.dropna().empty:
            raise ValueError(f"Column '{target_num}' has no numeric values.")

        fig, ax = plt.subplots(figsize=(7.5, 4.4))
        tok = _apply_chart_style(fig, ax, spec.theme)
        pal = tok["palette"]

        if spec.x_col and spec.x_col != target_num and spec.x_col in df.columns:
            work = pd.DataFrame({"cat": df[spec.x_col].astype(str), "val": y_s}).dropna()
            top_cats = work["cat"].value_counts().head(8).index.tolist()
            work = work[work["cat"].isin(top_cats)]
            groups = [work.loc[work["cat"] == c, "val"].values for c in top_cats]
            bp = ax.boxplot(groups, tick_labels=[_truncate_label(c, 15) for c in top_cats], patch_artist=True)
            title = spec.title or f"{target_num} Distribution by {spec.x_col}"
            ax.set_xlabel(spec.x_col, fontsize=10)
            plt.setp(ax.get_xticklabels(), rotation=25, ha="right")
            cols = [spec.x_col, target_num]
        else:
            bp = ax.boxplot([y_s.dropna().values], tick_labels=[target_num], patch_artist=True)
            title = spec.title or f"Box Plot of {target_num}"
            cols = [target_num]

        for patch in bp["boxes"]:
            patch.set_facecolor(pal[0])
            patch.set_alpha(0.75)
            patch.set_edgecolor(tok["spine"])
        for med in bp["medians"]:
            med.set_color(pal[1])
            med.set_linewidth(2)
        for element in ("whiskers", "caps"):
            for item in bp[element]:
                item.set_color(tok["muted"])

        ax.set_ylabel(target_num, fontsize=10)
        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        path = _save_figure(fig, output_dir, "box")
        return ChartArtifact(ctype, title, path, f"Quartile and outlier spread for {target_num}.", cols)

    # 9. HEATMAP (2D categorical pivot)
    if ctype == "heatmap":
        if not spec.x_col or not spec.color_col or spec.x_col not in df.columns or spec.color_col not in df.columns:
            raise ValueError("Heatmap requires two categorical/grouping columns (x_col and color_col).")
        top_x = df[spec.x_col].dropna().astype(str).value_counts().head(10).index
        top_y = df[spec.color_col].dropna().astype(str).value_counts().head(10).index
        work = df.copy()
        work["_x"] = work[spec.x_col].astype(str)
        work["_y"] = work[spec.color_col].astype(str)
        work = work[work["_x"].isin(top_x) & work["_y"].isin(top_y)]

        if spec.y_col and spec.y_col in work.columns and pd.api.types.is_numeric_dtype(work[spec.y_col]):
            piv = work.pivot_table(index="_y", columns="_x", values=spec.y_col, aggfunc=spec.aggregation if spec.aggregation in ("sum", "mean", "median", "count") else "mean", fill_value=0)
            metric_label = f"{spec.aggregation}({spec.y_col})"
        else:
            piv = pd.crosstab(work["_y"], work["_x"])
            metric_label = "Record Count"

        if piv.empty:
            raise ValueError("Insufficient overlapping categories to generate heatmap.")

        title = spec.title or f"{metric_label}: {spec.color_col} vs {spec.x_col}"
        fig, ax = plt.subplots(figsize=(8.0, 5.0))
        tok = _apply_chart_style(fig, ax, spec.theme)
        ax.grid(False)
        im = ax.imshow(piv.values.astype(float), cmap="YlGnBu" if spec.theme == "dark" else "YlGn", aspect="auto")
        cbar = fig.colorbar(im, ax=ax)
        cbar.ax.tick_params(colors=tok["muted"], labelsize=8.5)
        ax.set_xticks(np.arange(piv.shape[1]))
        ax.set_xticklabels([_truncate_label(c, 14) for c in piv.columns], rotation=30, ha="right")
        ax.set_yticks(np.arange(piv.shape[0]))
        ax.set_yticklabels([_truncate_label(r, 16) for r in piv.index])
        ax.set_xlabel(spec.x_col, fontsize=10)
        ax.set_ylabel(spec.color_col, fontsize=10)
        ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
        path = _save_figure(fig, output_dir, "heatmap")
        cols = [c for c in (spec.x_col, spec.color_col, spec.y_col) if c]
        return ChartArtifact(ctype, title, path, f"2D intensity matrix of {metric_label}.", cols)

    # 10. CORRELATION MATRIX
    num_cols = [
        c for c in df.select_dtypes(include="number").columns
        if not pd.api.types.is_bool_dtype(df[c].dtype) and df[c].nunique(dropna=True) > 1
    ][:12]
    if len(num_cols) < 2:
        raise ValueError("Correlation matrix requires at least 2 variable numeric columns.")
    corr = df[num_cols].corr().fillna(0.0)
    title = spec.title or "Numeric Correlation Matrix"
    fig, ax = plt.subplots(figsize=(max(6.0, len(num_cols) * 0.75), max(5.0, len(num_cols) * 0.65)))
    tok = _apply_chart_style(fig, ax, spec.theme)
    ax.grid(False)
    im = ax.imshow(corr.values, cmap="BrBG", vmin=-1.0, vmax=1.0, aspect="auto")
    cbar = fig.colorbar(im, ax=ax)
    cbar.ax.tick_params(colors=tok["muted"], labelsize=8.5)
    ax.set_xticks(np.arange(len(num_cols)))
    ax.set_xticklabels([_truncate_label(c, 14) for c in num_cols], rotation=35, ha="right")
    ax.set_yticks(np.arange(len(num_cols)))
    ax.set_yticklabels([_truncate_label(c, 14) for c in num_cols])

    if len(num_cols) <= 10:
        for i in range(len(num_cols)):
            for j in range(len(num_cols)):
                val = corr.iloc[i, j]
                txt_color = "#0F172A" if abs(val) < 0.55 else "#FFFFFF"
                ax.text(j, i, f"{val:.2f}", ha="center", va="center", color=txt_color, fontsize=8, fontweight="bold")

    ax.set_title(title, fontsize=12, fontweight="bold", pad=10)
    path = _save_figure(fig, output_dir, "corr")
    return ChartArtifact("correlation_matrix", title, path, f"Pearson correlation matrix across {len(num_cols)} numeric columns.", num_cols)


def recommend_charts(
    df: pd.DataFrame,
    profile: Optional[DatasetProfile] = None,
    preferred_types: Optional[List[str]] = None,
    groupby_col: Optional[str] = None,
    metric_col: Optional[str] = None,
    theme: str = "light",
) -> List[ChartSpec]:
    """Automatically recommend sensible, non-redundant charts for a dataset."""
    prof = profile or profile_dataset(df)
    specs: List[ChartSpec] = []

    num_cols = [c for c in prof.numeric_columns if c not in prof.identifier_columns and c not in prof.constant_columns]
    cat_cols = [c for c in prof.categorical_columns if c not in prof.identifier_columns and c not in prof.constant_columns]
    dt_cols = list(prof.datetime_columns)

    primary_num = metric_col if (metric_col in num_cols) else (num_cols[0] if num_cols else None)
    # Pick a low-to-medium cardinality categorical column for readable charts
    best_cat = groupby_col if (groupby_col in cat_cols) else None
    if not best_cat and cat_cols:
        cat_sorted = sorted(
            (p for p in prof.column_profiles if p.name in cat_cols),
            key=lambda p: abs(p.unique_count - 7),
        )
        best_cat = cat_sorted[0].name if cat_sorted else cat_cols[0]

    requested = preferred_types or []
    for ctype in requested:
        if ctype not in SUPPORTED_CHART_TYPES:
            continue
        if ctype in ("bar", "horizontal_bar") and best_cat:
            specs.append(ChartSpec(ctype, x_col=best_cat, y_col=primary_num, aggregation="sum" if primary_num else "count"))
        elif ctype in ("line", "area") and dt_cols and primary_num:
            specs.append(ChartSpec(ctype, x_col=dt_cols[0], y_col=primary_num, aggregation="sum"))
        elif ctype == "histogram" and primary_num:
            specs.append(ChartSpec("histogram", x_col=primary_num))
        elif ctype == "pie" and best_cat:
            specs.append(ChartSpec("pie", x_col=best_cat))
        elif ctype == "scatter" and len(num_cols) >= 2:
            specs.append(ChartSpec("scatter", x_col=num_cols[0], y_col=num_cols[1]))
        elif ctype == "box" and primary_num:
            specs.append(ChartSpec("box", x_col=best_cat, y_col=primary_num))
        elif ctype == "heatmap" and len(cat_cols) >= 2:
            specs.append(ChartSpec("heatmap", x_col=cat_cols[0], color_col=cat_cols[1], y_col=primary_num))
        elif ctype == "correlation_matrix" and len(num_cols) >= 2:
            specs.append(ChartSpec("correlation_matrix"))

    for s in specs:
        s.theme = theme
    if specs:
        return specs[:4]

    # Automatic fallback recommendations when none requested
    if best_cat and primary_num:
        specs.append(ChartSpec("bar", x_col=best_cat, y_col=primary_num, aggregation="sum", theme=theme))
    elif best_cat:
        specs.append(ChartSpec("horizontal_bar", x_col=best_cat, aggregation="count", theme=theme))

    if dt_cols and primary_num:
        specs.append(ChartSpec("line", x_col=dt_cols[0], y_col=primary_num, aggregation="sum", theme=theme))
    elif primary_num:
        specs.append(ChartSpec("histogram", x_col=primary_num, theme=theme))

    if len(num_cols) >= 2:
        specs.append(ChartSpec("correlation_matrix", theme=theme))

    return specs[:4]

