#!/usr/bin/env python3
"""Collect published SpectroMesa-DIA results for the Quarto dashboard."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import TypedDict
from xml.etree.ElementTree import iterparse

import pandas as pd

from DashboardFiles import (
    MATRICES,
    ReportFile,
    collect_quantitation_files,
    collect_stage_files,
    file_entry,
    result_link,
)
from DashboardQCCharts import chart_data
from DashboardResourceUsage import collect_resources, collect_runtime


MODIFICATION = re.compile(r"\([^()]*\)|\[[^\[\]]*\]")


class Acquisition(TypedDict):
    """Identify a sample fraction using its published acquisition filename."""

    sample: str
    fraction: str
    file: str


class MS1Plot(ReportFile):
    """Associate a published MS1 landscape with its acquisition."""

    sample: str
    fraction: str


class MatrixSummary(TypedDict, total=False):
    """Store detection counts and availability for a quantitation matrix."""

    available: bool
    reason: str
    sample_count: int
    unique: int | None
    counts: dict[str, int]
    coverage: list[int]
    file: ReportFile


class RunMetadata(TypedDict):
    """Describe the run settings supplied by the Nextflow dashboard process."""

    dataset: str
    version: str
    quantitation: str
    peptide_psm_qvalue: float | None
    grouping: str
    vault: str


def read_table(path: Path, separator: str = "\t") -> pd.DataFrame:
    """Preserve text identifiers, including numeric sample and fraction IDs."""
    return pd.read_csv(path, sep=separator, dtype=str, keep_default_na=False)


def acquisition_rows(path: Path) -> list[Acquisition]:
    """Read the original cohort layout without exposing absolute input paths."""
    inputs = read_table(path, ",")
    return [
        {
            "sample": row.sample_name.strip(),
            "fraction": row.fraction_id.strip(),
            "file": Path(row.path.strip()).name,
        }
        for row in inputs.itertuples(index=False)
    ]


def strip_modifications(sequence: str) -> str:
    """Remove OpenMS modification annotations, including nested names."""
    while True:
        unmodified = MODIFICATION.sub("", sequence)
        if unmodified == sequence:
            return sequence.strip(".")
        sequence = unmodified


def search_peptide_count(
    stages: list[Path],
    dataset: str,
    acquisitions: list[Acquisition],
) -> int | None:
    """Count distinct unmodified sequences from all reported MSFragger hits."""
    search_dirs = [
        root for root in stages
        if root.name.startswith(("search-ProteomicDIA-", "search-ProteomicMSMS-"))
    ]
    if len(search_dirs) != 1:
        return None
    root = search_dirs[0]
    samples = {row["sample"] for row in acquisitions}
    if root.name.startswith("search-ProteomicMSMS-"):
        reports = [
            path for sample in sorted(samples)
            for path in (root / sample).glob(f"OpenMS-*/output/{sample}_MSFragger.idXML")
        ]
    else:
        output = root / dataset / "output" / "MSFragger"
        reports = [output / f"{sample}_MSFragger.idXML" for sample in sorted(samples)]
    if not reports or len(reports) != len(samples) or not all(path.is_file() for path in reports):
        return None

    sequences = set()
    for path in reports:
        for _, element in iterparse(path, events=("end",)):
            if element.tag == "PeptideHit":
                sequence = strip_modifications(element.get("sequence", ""))
                if sequence:
                    sequences.add(sequence)
            element.clear()
    return len(sequences)


def sample_columns(
    frame: pd.DataFrame,
    acquisitions: list[Acquisition],
    manifest: Path,
) -> dict[str, str]:
    """Resolve matrix column names against sample names and native run names."""
    samples = list(dict.fromkeys(row["sample"] for row in acquisitions))
    if not manifest.is_file():
        return {sample: sample for sample in samples if sample in frame}

    native = read_table(manifest)
    aliases: dict[str, set[str]] = {}
    for row in native[["sample_name", "acquisition"]].itertuples(index=False):
        for alias in (Path(row.acquisition).name, Path(row.acquisition).stem):
            aliases.setdefault(alias, set()).add(row.sample_name)

    matched: dict[str, str] = {}
    for column in frame:
        if column in samples:
            matched[column] = column
        elif len(aliases.get(Path(column).name, set())) == 1:
            matched[column] = next(iter(aliases[Path(column).name]))

    # Quantitation matrices have one quantity column per sample. Leave ambiguous
    # columns out of summaries instead of merging or renaming them arbitrarily.
    mapping = {}
    for sample in samples:
        columns = [column for column, name in matched.items() if name == sample]
        if len(columns) == 1:
            mapping[sample] = columns[0]
    return mapping


def summarize_matrix(frame: pd.DataFrame, entity: str, acquisitions: list[Acquisition],
    manifest: Path) -> MatrixSummary:
    """Summarize matrix presence without altering published quantities."""
    if entity not in frame:
        return {"available": False, "reason": f"Expected identifier column: {entity}"}

    mapping = sample_columns(
        frame.drop(columns=[entity, "Fraction.ID"], errors="ignore"),
        acquisitions,
        manifest,
    )
    quantities = frame[list(mapping.values())].apply(pd.to_numeric, errors="coerce")
    quantities.columns = list(mapping)
    has_id = frame[entity].str.strip().ne("")
    frame = frame.loc[has_id]
    quantities = quantities.loc[has_id]
    # Across fractions, a precursor is present if it has a quantity in any
    # fraction. Published matrix rows remain unchanged.
    detected = quantities.abs().lt(float("inf")).groupby(frame[entity], sort=False).any()
    coverage = detected.sum(axis="columns")
    total = int(coverage.gt(0).sum()) if mapping else None
    return {
        "available": True,
        "sample_count": len(mapping),
        "unique": total,
        "counts": detected.sum().astype(int).to_dict(),
        "coverage": [int(coverage.eq(i).sum()) for i in range(1, len(mapping) + 1)],
    }


def identification_counts(metrics: pd.DataFrame) -> dict[str, object]:
    """Extract cohort group and per-sample validated peptide counts for Overview."""
    counts = metrics.loc[metrics["status"].eq("available") & metrics["group"].eq("all")]
    group_values = counts.loc[
        counts["metric_name"].eq("protein_group_count") & counts["sample_name"].eq(""),
        "value",
    ]
    groups = pd.to_numeric(group_values, errors="coerce").dropna().unique()
    peptides = counts.loc[
        counts["layer"].eq("validated_identification")
        & counts["metric_name"].eq("distinct_peptide_count")
        & counts["sample_name"].ne("")
        & counts["fraction_id"].eq("")
    ]
    values = pd.to_numeric(peptides.set_index("sample_name")["value"], errors="coerce")
    return {
        "protein_groups": int(groups[0]) if len(groups) == 1 else None,
        "peptides_by_sample": values.dropna().astype(int).to_dict(),
    }


class DashboardPreparer:
    """Collect the data and final file links for one SpectroMesa-DIA run."""

    def __init__(self, inputs: argparse.Namespace) -> None:
        """Read the run metadata and resolve the published output paths."""
        self.inputs = inputs
        self.metadata: RunMetadata = json.loads(inputs.metadata.read_text(encoding="utf-8"))
        self.acquisitions = acquisition_rows(inputs.acquisitions)
        dataset = self.metadata["dataset"]
        self.quantitation_output: Path = (
            inputs.quantitation / dataset / "output" / self.metadata["quantitation"]
        )
        self.qc_summary: Path = inputs.qc / dataset / "output" / f"{dataset}_QC_metrics.tsv"

    def collect_matrices(self) -> tuple[list[MatrixSummary], int | None]:
        """Read the known quantitation matrices and count quantified peptides."""
        matrices: list[MatrixSummary] = []
        peptide_total = None
        dataset = self.metadata["dataset"]
        stripped = self.quantitation_output / f"{dataset}-report.stripped_peptide_matrix.tsv"
        manifest = self.quantitation_output / "acquisitions.tsv"
        quantitation_root = self.inputs.quantitation

        for label, suffix, entity in MATRICES:
            path = self.quantitation_output / f"{dataset}-report.{suffix}.tsv"
            if not path.is_file():
                continue
            frame = read_table(path)
            summary = summarize_matrix(
                frame,
                entity,
                self.acquisitions,
                manifest,
            )
            summary["file"] = result_link(path, quantitation_root, label)
            matrices.append(summary)
            if path == stripped:
                peptide_total = summary.get("unique")
            elif suffix == "pr_matrix" and not stripped.is_file():
                # Native DIA-NN can provide peptide counts through the precursor matrix.
                peptide_total = summarize_matrix(
                    frame,
                    "Stripped.Sequence",
                    self.acquisitions,
                    manifest,
                ).get("unique")
        return matrices, peptide_total

    def collect_qc(self) -> tuple[pd.DataFrame, list[MS1Plot]]:
        """Read consolidated QC metrics and link to the available MS1 landscapes."""
        columns = [
            "layer", "source_process", "sample_name", "fraction_id", "metric_name",
            "group", "value", "unit", "status", "source_file",
        ]
        metrics = pd.DataFrame(columns=columns)
        if self.qc_summary.is_file():
            metrics = read_table(self.qc_summary).reindex(columns=columns, fill_value="")
        qc_root = self.inputs.qc
        plots: list[MS1Plot] = []
        for acquisition in self.acquisitions:
            sample = acquisition["sample"]
            fraction = acquisition["fraction"]
            directory = self.qc_summary.parent / "mzML" / sample / fraction
            path = directory / f"{sample}_{fraction}_MS1_landscape.html"
            if path.is_file():
                plots.append({
                    "sample": sample,
                    "fraction": fraction,
                    **result_link(path, qc_root, "Open MS1 landscape"),
                })
        return metrics, plots

    def collect_files(self) -> list[dict[str, object]]:
        """List final deliverables for each child pipeline that ran."""
        groups: list[dict[str, object]] = []
        for root in self.inputs.stages:
            files = collect_stage_files(root)
            if files:
                groups.append({"name": root.name, "files": files})

        quantitation = self.inputs.quantitation
        quantitation_files = collect_quantitation_files(
            quantitation, self.metadata["dataset"], self.metadata["quantitation"]
        )
        if quantitation_files:
            groups.append({"name": quantitation.name, "files": quantitation_files})

        qc_files = collect_stage_files(self.inputs.qc)
        if qc_files:
            groups.append({"name": self.inputs.qc.name, "files": qc_files})

        vault = self.metadata["vault"]
        if vault:
            groups.append({
                "name": "ProteoVault",
                "files": [file_entry("ProteoVault database", vault)],
            })
        return groups

    def write(self, output: Path) -> None:
        """Write the embedded JSON payload consumed by the dashboard renderer."""
        matrices, quantified_peptides = self.collect_matrices()
        metrics, plots = self.collect_qc()
        peptides = read_table(self.inputs.peptides)["Peptide"].str.strip()
        parameter_path = self.inputs.parameters
        parameters_json = parameter_path.read_bytes().decode("utf-8") if parameter_path else None
        stage_roots = [*self.inputs.stages, self.inputs.quantitation, self.inputs.qc]
        search_peptides = search_peptide_count(
            self.inputs.stages,
            self.metadata["dataset"],
            self.acquisitions,
        )
        payload = {
            "run": self.metadata,
            "parameters_json": parameters_json,
            "acquisitions": self.acquisitions,
            "identifications": {
                "search_peptides": search_peptides,
                "peptides": int(peptides[peptides.ne("")].nunique()),
                **identification_counts(metrics),
            },
            "matrices": matrices,
            "quantified_peptides": quantified_peptides,
            "qc_charts": chart_data(metrics),
            "ms1_plots": plots,
            "resources": collect_resources(stage_roots),
            "runtime": collect_runtime(
                self.inputs.parent_trace,
                stage_roots,
                self.metadata["vault"],
            ),
            "files": self.collect_files(),
        }
        # Escape HTML delimiter characters before embedding JSON in a script tag.
        data = json.dumps(payload, ensure_ascii=True, allow_nan=False)
        output.write_text(data.replace("<", "\\u003c"), encoding="utf-8")


def parse_args() -> argparse.Namespace:
    """Parse the staged paths and optional trace and parameter snapshot."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", required=True, type=Path)
    parser.add_argument("--acquisitions", required=True, type=Path)
    parser.add_argument("--peptides", required=True, type=Path)
    parser.add_argument("--quantitation", required=True, type=Path)
    parser.add_argument("--qc", required=True, type=Path)
    parser.add_argument("--parameters", type=Path)
    parser.add_argument("--parent-trace", type=Path)
    parser.add_argument(
        "--stages",
        nargs="*",
        default=[],
        type=Path,
    )
    return parser.parse_args()


def main() -> None:
    """Prepare dashboard data from the staged pipeline inputs."""
    preparer = DashboardPreparer(parse_args())
    preparer.write(Path("dashboard-data.json"))


if __name__ == "__main__":
    main()
