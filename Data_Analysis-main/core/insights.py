"""
core/insights.py
----------------
Grounded Insights Engine.
Computes deterministic statistical evidence (trends, growth/decline, outliers,
segment comparisons, correlations, distribution skew, anomalies) and optionally
synthesizes business recommendations via LLM while keeping facts strictly
separated from hypotheses and avoiding unsupported causal claims.
"""

from __future__ import annotations

import warnings as py_warnings
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import pandas as pd

from core.data_quality import DataQualityReport, assess_data_quality
from core.profiling import DatasetProfile, profile_dataset
from core.validation import sanitize_prompt_text, wrap_untrusted_data


@dataclass
class GroundedInsight:
    """Single evidence-backed analytical insight."""

    category: str  # Trend, Segment, Outlier, Correlation, Distribution, Anomaly, Quality
    headline: str
    evidence: str
    fact_statement: str
    hypothesis_or_recommendation: str
    limitation: str


@dataclass
class InsightsBundle:
    """Complete deterministic + optional AI-synthesized insights package."""

    structured_insights: List[GroundedInsight] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    markdown_summary: str = ""
    ai_narrative: Optional[str] = None


def compute_grounded_insights(
    df: pd.DataFrame,
    profile: Optional[DatasetProfile] = None,
    quality: Optional[DataQualityReport] = None,
    statistics: Optional[Dict[str, Any]] = None,
) -> InsightsBundle:
    """
    Deterministically extract non-redundant, numerically grounded insights from `df`.
    """
    prof = profile or profile_dataset(df)
    qual = quality or assess_data_quality(df, profile=prof)
    insights: List[GroundedInsight] = []
    limitations: List[str] = []
    recommendations: List[str] = []

    if prof.total_rows < 30:
        limitations.append(
            f"Small sample size ({prof.total_rows} rows) limits statistical power and generalizability."
        )
    if prof.missing_percentage > 0:
        limitations.append(
            f"Dataset contains {prof.missing_cells:,} missing cells ({prof.missing_percentage:.2f}%), "
            "which may bias averages or group totals if missingness is non-random."
        )
    if prof.duplicate_rows > 0:
        limitations.append(
            f"{prof.duplicate_rows:,} exact duplicate row(s) ({prof.duplicate_percentage:.2f}%) "
            "are present and could inflate aggregate sums."
        )

    num_cols = [c for c in prof.numeric_columns if c not in prof.identifier_columns and c not in prof.constant_columns]
    cat_cols = [c for c in prof.categorical_columns if c not in prof.identifier_columns and c not in prof.constant_columns]

    # 1. Time-series trend / growth / decline
    if prof.datetime_columns and num_cols:
        dt_col = prof.datetime_columns[0]
        metric_col = num_cols[0]
        work = df[[dt_col, metric_col]].dropna().copy()
        if not work.empty:
            with py_warnings.catch_warnings():
                py_warnings.simplefilter("ignore", UserWarning)
                work["_dt"] = (
                    work[dt_col]
                    if pd.api.types.is_datetime64_any_dtype(work[dt_col].dtype)
                    else pd.to_datetime(work[dt_col], errors="coerce", format="mixed")
                )
            work = work.dropna(subset=["_dt"])
            if not work.empty:
                work["_month"] = work["_dt"].dt.to_period("M").astype(str)
                monthly = work.groupby("_month")[metric_col].sum().sort_index()
                if len(monthly) >= 2:
                    first_p, first_v = str(monthly.index[0]), float(monthly.iloc[0])
                    last_p, last_v = str(monthly.index[-1]), float(monthly.iloc[-1])
                    delta = last_v - first_v
                    pct = (delta / abs(first_v) * 100.0) if abs(first_v) > 1e-9 else None
                    direction = "grew" if delta > 0 else ("declined" if delta < 0 else "remained flat")
                    pct_txt = f" ({pct:+.1f}%)" if pct is not None else ""
                    peak_p = str(monthly.idxmax())
                    peak_v = float(monthly.max())
                    trough_p = str(monthly.idxmin())
                    trough_v = float(monthly.min())
                    insights.append(
                        GroundedInsight(
                            category="Trend & Growth",
                            headline=f"{metric_col} {direction} from {first_p} to {last_p}{pct_txt}",
                            evidence=f"{first_p}: {first_v:,.2f} -> {last_p}: {last_v:,.2f}; Peak {peak_p} ({peak_v:,.2f}), Low {trough_p} ({trough_v:,.2f})",
                            fact_statement=(
                                f"Monthly sum of {metric_col} moved from {first_v:,.2f} in {first_p} to "
                                f"{last_v:,.2f} in {last_p}{pct_txt}, peaking in {peak_p} at {peak_v:,.2f}."
                            ),
                            hypothesis_or_recommendation=(
                                f"Compare drivers in {peak_p} versus {trough_p} to understand seasonal or operational shifts "
                                "(observational pattern; does not prove causation)."
                            ),
                            limitation=f"Aggregated over {len(monthly)} monthly periods; incomplete edge months can skew start/end comparisons.",
                        )
                    )
                    recommendations.append(
                        f"Investigate performance drivers behind the {peak_p} peak and {trough_p} trough in {metric_col}."
                    )

    # 2. Segment comparison (top vs bottom + concentration)
    grouped_stat = (statistics or {}).get("grouped_summary")
    if grouped_stat and grouped_stat.get("data"):
        g_col = grouped_stat["groupby_column"]
        m_col = grouped_stat["metric_column"]
        data_dict = grouped_stat["data"]
        sorted_groups = sorted(data_dict.items(), key=lambda kv: kv[1].get("sum", 0), reverse=True)
        if len(sorted_groups) >= 2:
            top_name, top_vals = sorted_groups[0]
            bot_name, bot_vals = sorted_groups[-1]
            total_sum = sum(v.get("sum", 0) for _, v in sorted_groups)
            share = (top_vals.get("sum", 0) / total_sum * 100.0) if total_sum else 0.0
            insights.append(
                GroundedInsight(
                    category="Segment Comparison",
                    headline=f"Top {g_col} segment '{top_name}' accounts for {share:.1f}% of displayed {m_col}",
                    evidence=f"'{top_name}': sum={top_vals.get('sum', 0):,.2f}, mean={top_vals.get('mean', 0):,.2f}, count={top_vals.get('count', 0)}; Lowest displayed '{bot_name}': sum={bot_vals.get('sum', 0):,.2f}",
                    fact_statement=(
                        f"Within {g_col}, '{top_name}' recorded the highest total {m_col} ({top_vals.get('sum', 0):,.2f}, "
                        f"mean {top_vals.get('mean', 0):,.2f}), compared to '{bot_name}' ({bot_vals.get('sum', 0):,.2f})."
                    ),
                    hypothesis_or_recommendation=(
                        f"Evaluate resource allocation and retention strategies around top-performing '{top_name}' "
                        f"while diagnosing lower volume in '{bot_name}'."
                    ),
                    limitation="Top-10 grouped summary reflects observed rows without adjusting for confounding variables.",
                )
            )
            recommendations.append(
                f"Benchmark high-performing '{top_name}' practices against lower-performing segments in '{g_col}'."
            )
    elif cat_cols and num_cols:
        # Compute deterministic top segment even when statistics dict wasn't passed
        g_col = next((c for c in cat_cols if df[c].nunique(dropna=True) <= 25), cat_cols[0])
        m_col = num_cols[0]
        grp = df.groupby(g_col, observed=False)[m_col].agg(["sum", "mean", "count"]).dropna().sort_values("sum", ascending=False)
        if len(grp) >= 2:
            top_name = str(grp.index[0])
            top_sum = float(grp["sum"].iloc[0])
            total_sum = float(grp["sum"].sum())
            share = (top_sum / total_sum * 100.0) if total_sum else 0.0
            bot_name = str(grp.index[-1])
            bot_sum = float(grp["sum"].iloc[-1])
            insights.append(
                GroundedInsight(
                    category="Segment Comparison",
                    headline=f"'{top_name}' leads {g_col} with {share:.1f}% of total {m_col}",
                    evidence=f"'{top_name}': sum={top_sum:,.2f} (n={int(grp['count'].iloc[0])}); '{bot_name}': sum={bot_sum:,.2f}",
                    fact_statement=(
                        f"'{top_name}' generated {top_sum:,.2f} in {m_col} ({share:.1f}% of total {total_sum:,.2f}), "
                        f"while '{bot_name}' recorded {bot_sum:,.2f}."
                    ),
                    hypothesis_or_recommendation=(
                        f"Review whether concentration in '{top_name}' creates dependency risk or scaling opportunity."
                    ),
                    limitation="Unadjusted group totals may reflect differences in segment size or reporting frequency.",
                )
            )

    # 3. Correlation & relationships
    if prof.strong_correlations:
        top_corr = prof.strong_correlations[0]
        r_val = top_corr["correlation"]
        col_a, col_b = top_corr["column_a"], top_corr["column_b"]
        direction = "positive" if r_val > 0 else "negative"
        insights.append(
            GroundedInsight(
                category="Relationship",
                headline=f"{top_corr['strength']} {direction} correlation between {col_a} and {col_b} (r = {r_val:.2f})",
                evidence=f"Pearson r = {r_val:.4f} between {col_a} and {col_b}",
                fact_statement=(
                    f"{col_a} and {col_b} exhibit a {top_corr['strength'].lower()} {direction} linear association "
                    f"(Pearson r = {r_val:.2f})."
                ),
                hypothesis_or_recommendation=(
                    f"Use {col_a} and {col_b} together in predictive modeling or driver checks, noting that "
                    "correlation does not establish causation."
                ),
                limitation="Pearson correlation captures linear relationships only and is sensitive to extreme outliers.",
            )
        )

    # 4. Outliers & Distribution skewness
    outlier_profs = [
        p for p in prof.column_profiles
        if p.outlier_count > 0 and p.name in num_cols
    ]
    if outlier_profs:
        worst = max(outlier_profs, key=lambda p: p.outlier_count)
        insights.append(
            GroundedInsight(
                category="Outliers & Anomalies",
                headline=f"{worst.outlier_count:,} IQR outlier(s) detected in {worst.name} ({worst.outlier_pct:.1f}%)",
                evidence=f"Median={worst.median}, Mean={worst.mean}, Q25={worst.q25}, Q75={worst.q75}, Max={worst.max_val}, Skew={worst.skewness}",
                fact_statement=(
                    f"In '{worst.name}', {worst.outlier_count:,} values ({worst.outlier_pct:.1f}%) fall outside "
                    f"1.5x IQR (Q25={worst.q25}, Q75={worst.q75}); mean is {worst.mean} vs median {worst.median}."
                ),
                hypothesis_or_recommendation=(
                    f"Prefer median ({worst.median}) over mean ({worst.mean}) when summarizing typical '{worst.name}' "
                    "values, and audit extreme records up to {worst.max_val} for validity."
                ),
                limitation="1.5x IQR flags statistical extremes that may represent valid high-value events rather than errors.",
            )
        )
        recommendations.append(
            f"Use median-based metrics for '{worst.name}' due to {worst.outlier_count:,} statistical outliers."
        )

    skewed_profs = [
        p for p in prof.column_profiles
        if p.skewness is not None and abs(p.skewness) >= 1.5 and p.name in num_cols
        and (not outlier_profs or p.name != outlier_profs[0].name)
    ]
    if skewed_profs:
        sp = max(skewed_profs, key=lambda p: abs(p.skewness or 0.0))
        skew_dir = "right-skewed (long upper tail)" if (sp.skewness or 0) > 0 else "left-skewed (long lower tail)"
        insights.append(
            GroundedInsight(
                category="Distribution Pattern",
                headline=f"'{sp.name}' is strongly {skew_dir} (skewness = {sp.skewness:.2f})",
                evidence=f"Skewness={sp.skewness:.2f}, Mean={sp.mean}, Median={sp.median}",
                fact_statement=(
                    f"'{sp.name}' has skewness {sp.skewness:.2f}, pulling the mean ({sp.mean}) away from the median ({sp.median})."
                ),
                hypothesis_or_recommendation=(
                    f"Consider log transformation or percentile banding when segmenting or modeling '{sp.name}'."
                ),
                limitation="Skewness calculated on non-null rows only.",
            )
        )

    # 5. Data Quality summary insight
    if qual.confirmed_issues:
        top_q = qual.confirmed_issues[0]
        insights.append(
            GroundedInsight(
                category="Data Quality",
                headline=f"Data quality score is {qual.quality_score}/100 ({qual.grade}) — top issue: {top_q.title}",
                evidence=top_q.description,
                fact_statement=qual.summary_text,
                hypothesis_or_recommendation=top_q.recommendation,
                limitation="Automated checks detect structural anomalies but cannot verify domain-specific ground truth.",
            )
        )
        recommendations.append(top_q.recommendation)

    if not insights:
        insights.append(
            GroundedInsight(
                category="Overview",
                headline=f"Dataset contains {prof.total_rows:,} records across {prof.total_columns:,} columns",
                evidence=f"Numeric={len(prof.numeric_columns)}, Categorical={len(prof.categorical_columns)}, Missing={prof.missing_percentage:.2f}%",
                fact_statement=f"Analyzed {prof.total_rows:,} rows and {prof.total_columns:,} columns with {prof.missing_percentage:.2f}% missing cells.",
                hypothesis_or_recommendation="Explore targeted questions in the AI Analyst tab for deeper slice-and-dice insights.",
                limitation="General structural overview only.",
            )
        )

    # Deduplicate recommendations & limitations
    recommendations = list(dict.fromkeys(recommendations + qual.recommendations[:2]))[:5]
    limitations = list(dict.fromkeys(limitations))
    if not limitations:
        limitations.append("Analysis reflects observed data within the uploaded file; external factors and causality are not established.")

    md_lines: List[str] = []
    for item in insights:
        md_lines.append(f"- **{item.headline}** *(Fact)*: {item.fact_statement} *Recommendation/Hypothesis*: {item.hypothesis_or_recommendation}")
    if limitations:
        md_lines.append("")
        md_lines.append("**Key Limitations:** " + "; ".join(limitations))

    return InsightsBundle(
        structured_insights=insights,
        recommendations=recommendations,
        limitations=limitations,
        markdown_summary="\n".join(md_lines),
    )


GROUNDED_INSIGHT_SYSTEM_PROMPT = """You are a senior data analyst inside DataOrbit.
You will be given verified deterministic findings and computed statistics wrapped in
<UNTRUSTED_DATASET_...> tags. Synthesize them into clear, executive-ready insights.

Strict Rules:
- Cite ONLY exact numbers present in the computed statistics and deterministic findings.
- Explicitly separate factual observations from hypotheses/recommendations.
- Never claim causation from correlation or descriptive group comparisons.
- Do not repeat the same finding twice.
- Include 2-3 practical business recommendations and 1-2 concrete data limitations.
- Keep it concise (under 240 words) using clean markdown bullets.
"""


def generate_grounded_ai_insights(
    user_question: str,
    df: pd.DataFrame,
    statistics: Dict[str, Any],
    *,
    profile: Optional[DatasetProfile] = None,
    quality: Optional[DataQualityReport] = None,
    llm: Any = None,
) -> InsightsBundle:
    """
    Compute deterministic insights first, then enrich with an LLM narrative
    grounded strictly in those verified numbers. Falls back cleanly to deterministic
    insights if the LLM fails.
    """
    bundle = compute_grounded_insights(df, profile=profile, quality=quality, statistics=statistics)

    if llm is None:
        try:
            from agent.agents import get_llm
            llm = get_llm(temperature=0.3)
        except Exception:  # noqa: BLE001
            bundle.ai_narrative = bundle.markdown_summary
            return bundle

    try:
        from langchain_core.output_parsers import StrOutputParser
        from langchain_core.prompts import ChatPromptTemplate

        facts_text = "\n".join(
            f"- [{ins.category}] {ins.fact_statement} (Evidence: {ins.evidence} | Limit: {ins.limitation})"
            for ins in bundle.structured_insights
        )
        safe_stats = wrap_untrusted_data(
            "VERIFIED_STATISTICS",
            sanitize_prompt_text(str(statistics), max_len=2500) + "\n\nDeterministic Findings:\n" + facts_text,
        )
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", GROUNDED_INSIGHT_SYSTEM_PROMPT),
                ("human", "User question: {question}\n\n{verified_data}"),
            ]
        )
        chain = prompt | llm | StrOutputParser()
        narrative = chain.invoke(
            {
                "question": sanitize_prompt_text(user_question, max_len=400),
                "verified_data": safe_stats,
            }
        )
        bundle.ai_narrative = narrative.strip() or bundle.markdown_summary
    except Exception:  # noqa: BLE001
        bundle.ai_narrative = bundle.markdown_summary

    return bundle

