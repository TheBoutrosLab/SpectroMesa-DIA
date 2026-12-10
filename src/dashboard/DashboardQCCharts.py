"""Select QC metrics and prepare figures from the published QC percentiles."""

from __future__ import annotations

import re

import pandas as pd


PERCENTILES = ("p05", "p25", "p50", "p75", "p95")
ACQUISITION = "acquisition"
SEARCH = "raw_identification"
FEATURES = "psm_features"


def select_metrics(metrics: pd.DataFrame, layer: str) -> pd.DataFrame:
    """Select finite measurements, keeping each sample and fraction separate."""
    rows = metrics.loc[
        metrics["layer"].eq(layer)
        & metrics["sample_name"].ne("")
        & metrics["status"].eq("available")
    ].copy()
    rows["number"] = pd.to_numeric(rows["value"], errors="coerce")
    return rows.loc[rows["number"].notna() & rows["number"].abs().lt(float("inf"))]


def bar_series(
    rows: pd.DataFrame,
    metric: str,
    group: str = "all",
    name: str = "",
) -> dict[str, object]:
    """Make a series from one measured value per sample and fraction."""
    selected = rows.loc[rows["metric_name"].eq(metric) & rows["group"].eq(group)]
    points = []
    for (sample, fraction), values in selected.groupby(["sample_name", "fraction_id"], sort=False):
        numbers = values["number"].unique()
        if len(numbers) == 1:
            points.append({"sample": sample, "fraction": fraction, "value": float(numbers[0])})
    return {"name": name, "points": points}


def box_series(rows: pd.DataFrame, metric: str, group: str = "all") -> dict[str, object]:
    """Use the five published percentiles from a single source for each box."""
    names = [f"{metric}_{percentile}" for percentile in PERCENTILES]
    selected = rows.loc[rows["metric_name"].isin(names) & rows["group"].eq(group)]
    points = []
    acquisitions = selected.groupby(["sample_name", "fraction_id", "source_file"], sort=False)
    for key, values in acquisitions:
        sample, fraction, source = key
        if set(values["metric_name"]) != set(names) or values["metric_name"].duplicated().any():
            continue
        percentiles = values.set_index("metric_name").loc[names, "number"].tolist()
        points.append({
            "sample": sample,
            "fraction": fraction,
            "source": source.rsplit("/", 1)[-1],
            "percentiles": percentiles,
        })
    return {"name": group, "points": points}


def best_box(rows: pd.DataFrame, metric: str, group: str, unit: str) -> dict[str, object]:
    """Prepare one box series and its units, with an empty series when unavailable."""
    return {"type": "box", "unit": unit, "series": [box_series(rows, metric, group)]}


def missed_cleavage_series(rows: pd.DataFrame) -> list[dict[str, object]]:
    """Group published PSM counts by 0, 1, or at least 2 missed sites."""
    counts = rows.loc[rows["group"].eq("all")].copy()
    counts["missed"] = pd.to_numeric(counts["metric_name"].str.extract(
        r"^feature_missed_cleavages_(\d+)_psm_count$", expand=False
    ))
    counts = counts.dropna(subset=["missed"])
    counts["category"] = counts["missed"].clip(upper=2)
    by_acquisition = (
        counts.groupby(["sample_name", "fraction_id", "category"], sort=False)["number"]
        .sum().unstack(fill_value=0).reindex(columns=[0, 1, 2], fill_value=0)
    )
    return [
        {
            "name": label,
            "points": [
                {"sample": sample, "fraction": fraction, "value": float(value)}
                for (sample, fraction), value in by_acquisition[category].items()
            ],
        }
        for category, label in enumerate(("0", "1", "2+"))
    ]


def chart_data(metrics: pd.DataFrame) -> dict[str, dict[str, object]]:
    """Prepare the requested acquisition, search and feature QC plots."""
    acquisition = select_metrics(metrics, ACQUISITION)
    search = select_metrics(metrics, SEARCH)
    features = select_metrics(metrics, FEATURES)
    charts: dict[str, dict[str, object]] = {}
    bars = (
        ("duration", acquisition, "acquisition_duration", "min"),
        ("ms1-rate", acquisition, "ms1_scan_rate", "scans/s"),
        ("ms2-rate", acquisition, "ms2_scan_rate", "scans/s"),
        ("candidate-psms", search, "candidate_psm_count", "Candidate PSMs"),
    )
    for name, rows, metric, unit in bars:
        charts[name] = {"type": "bar", "unit": unit, "series": [bar_series(rows, metric)]}

    score_types = metrics.loc[
        metrics["layer"].eq(SEARCH)
        & metrics["metric_name"].eq("search_score_type")
        & metrics["status"].eq("available"),
        "value",
    ].unique()
    charts["tic"] = best_box(acquisition, "total_ion_current", "all", "Intensity")
    score_unit = score_types[0] if len(score_types) == 1 else "Search score"
    charts["score"] = best_box(search, "search_score", "all", score_unit)
    charts["delta-rt"] = best_box(features, "feature_delta_rt_loess_real_absolute", "target", "min")
    charts["delta-mass"] = best_box(features, "feature_mass_error_ppm_signed", "target", "ppm")
    charts["entropy"] = best_box(
        features,
        "feature_unweighted_spectral_entropy",
        "target",
        "Similarity",
    )

    charges: set[int] = set()
    for group in search.loc[search["metric_name"].eq("precursor_charge_count"), "group"]:
        match = re.fullmatch(r"all:z(\d+)", group)
        if match:
            charges.add(int(match[1]))
    charts["charge"] = {"type": "bar", "unit": "Top hits", "series": [
        bar_series(search, "precursor_charge_count", f"all:z{charge}", f"{charge}+")
        for charge in sorted(charges)
    ]}
    charts["cleavage"] = {"type": "bar", "unit": "PSMs", "series": [
        bar_series(
            features,
            f"feature_cleavage_specificity_{category}_psm_count",
            name=title,
        )
        for category, title in (("full", "Fully specific"), ("semi", "Semi-specific"),
                                ("none", "Non-specific"))
    ]}
    charts["missed-cleavages"] = {
        "type": "bar",
        "unit": "PSMs",
        "series": missed_cleavage_series(features),
    }
    return charts
