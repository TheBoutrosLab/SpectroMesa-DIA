"""Link to the published analytical outputs of each SpectroMesa-DIA stage."""

from pathlib import Path
from typing import TypedDict
from urllib.parse import quote


MATRICES = (
    ("Protein groups", "pg_matrix", "Protein.Group"),
    ("Precursors", "pr_matrix", "Precursor.Id"),
    ("Stripped peptides", "stripped_peptide_matrix", "Stripped.Sequence"),
    ("Modified peptides", "modified_peptide_matrix", "Modified.Sequence"),
)

# Patterns are relative to a child pipeline's published directory. Some child
# pipelines also use output/ for files produced before their final results.
STAGE_OUTPUTS = {
    "convert-MSData-": (
        ("*/*/output/*.mzML", "Converted mzML"),
    ),
    "reconstruct-ProteomicMSMS-": (
        ("*/output/diaTracer/*.mzML", "Reconstructed mzML"),
    ),
    "search-ProteomicDIA-": (
        ("*/output/MSFragger/*_MSFragger.idXML", "Sample search identifications"),
        ("*/output/MSFragger/per_fraction/*.idXML", "Fraction search identifications"),
        ("*/output/MSFragger/*.pepXML", "MSFragger search results"),
        ("*/output/MSFragger/*.pin", "MSFragger PIN"),
    ),
    "search-ProteomicMSMS-": (
        ("*/OpenMS-*/output/*_MSFragger.idXML", "Sample search identifications"),
        ("*/OpenMS-*/output/*.mzTab", "Search identifications (mzTab)"),
        ("*/OpenMS-*/output/per_fraction/MSFragger/*.pepXML", "MSFragger search results"),
        ("*/OpenMS-*/output/per_fraction/MSFragger/*.idXML", "Fraction search identifications"),
    ),
    "validate-ProteomicPSM-": (
        ("*/OpenMS-*/output/*_filter.idXML", "Filtered identifications"),
        ("*/OpenMS-*/output/*_filter.mzTab", "Filtered identifications (mzTab)"),
        ("*/ProtLoom-*/output/*_filter.idXML", "Filtered identifications"),
        ("*/ProtLoom-*/output/*_filter.mzTab", "Filtered identifications (mzTab)"),
        ("*/ProtLoom-*/output/*_groups.tsv", "ProtLoom protein groups"),
        ("*/ProtLoom-*/output/*_peptides.tsv", "ProtLoom peptides"),
        ("*/ProtLoom-*/output/*_assignments.tsv", "ProtLoom peptide assignments"),
        ("*/ProtLoom-*/output/*_psm_fdr.tsv", "ProtLoom PSM FDR"),
        ("*/ProtLoom-*/output/*_protein_group_fdr.tsv", "ProtLoom protein-group FDR"),
        ("*/ProteinProphet/output/*-ProteinProphet.idXML", "ProteinProphet groups (idXML)"),
        ("*/ProteinProphet/output/*.protXML", "ProteinProphet groups (protXML)"),
        ("*/ProteinProphet/output/*-iProphet.pepXML", "iProphet identifications"),
        ("*/Fido/output/*-Fido.txt", "Fido results"),
        ("*/Fido/output/*-Fido-groups.json", "Fido protein groups"),
        ("*/Epifany/output/*-Epifany.idXML", "Epifany protein groups"),
        ("*/*/output/*-psm.tsv", "Cohort PSMs"),
        ("*/*/output/*-peptides.tsv", "Cohort peptides"),
        ("*/*/output/*-easypqp_export_summary.tsv", "EasyPQP export summary"),
    ),
    "generate-ProteomicSpectralLibrary-": (
        ("*/output/EasyPQP/*_library.tsv", "Spectral library"),
        ("*/output/EasyPQP/easypqp_*_reference_run.tsv", "EasyPQP reference run"),
        ("*/output/EasyPQP/easypqp_*_report.pdf", "EasyPQP calibration report"),
    ),
    "qc-ProteomicDIA-": (
        ("*/output/*_QC_metrics.tsv", "Consolidated QC metrics"),
        ("*/output/mzML/*/*/*_MS1_landscape.html", "MS1 landscape"),
        ("*/output/mzML/*/*/*_MS1_matrix.tsv", "MS1 landscape data"),
        ("*/output/mzML/*/*/*_MS1_matrix.json", "MS1 landscape metadata"),
        ("*/output/mzML/*/*/*_mzML_metrics.tsv", "Acquisition metrics"),
        ("*/output/search_idXML/*_metrics.tsv", "Search metrics"),
        ("*/output/filtered_idXML/*_metrics.tsv", "Validated identification metrics"),
        ("*/output/PSMFeatures/*/*/*_metrics.tsv", "PSM feature metrics"),
        ("*/output/ProteinGroups/*_metrics.tsv", "Protein inference metrics"),
        ("*/output/EasyPQP/*_metrics.tsv", "Spectral library metrics"),
        ("*/output/DIA-NN/*_metrics.tsv", "DIA-NN quantitation metrics"),
        ("*/output/OpenSWATH/*_metrics.tsv", "OpenSWATH quantitation metrics"),
    ),
}

QUANTITATION_TABLES = (
    ("tsv", "Detailed quantitation report"),
    ("parquet", "Detailed quantitation report (Parquet)"),
    ("gg_matrix.tsv", "Gene-group matrix"),
    ("unique_genes_matrix.tsv", "Unique gene matrix"),
    ("fraction_coverage.tsv", "Fraction coverage"),
    ("normalization.tsv", "Normalization factors"),
    ("selection_stats.tsv", "Feature selection statistics"),
    ("stats.tsv", "Quantitation statistics"),
)


class ReportFile(TypedDict):
    """Describe a published file and its link relative to the dashboard."""

    label: str
    path: str
    url: str
    bytes: int | None


def file_entry(label: str, location: Path | str, size: int | None = None) -> ReportFile:
    """Store the displayed path separately from its escaped relative link."""
    return {"label": label, "path": str(location), "url": quote(str(location)), "bytes": size}


def result_link(path: Path, root: Path, label: str) -> ReportFile:
    """Map a staged child pipeline file to its published path."""
    location = Path("main_workflow") / root.name / path.relative_to(root)
    return file_entry(label, location, path.stat().st_size)


def collect_stage_files(root: Path) -> list[ReportFile]:
    """List the final outputs published by one non-quantitation child pipeline."""
    for prefix, patterns in STAGE_OUTPUTS.items():
        if root.name.startswith(prefix):
            return [
                result_link(path, root, label)
                for pattern, label in patterns
                for path in sorted(root.glob(pattern))
                if path.is_file()
            ]
    return []


def collect_quantitation_files(root: Path, dataset: str, method: str) -> list[ReportFile]:
    """List the selected method's final tables, run mapping, and QC reports."""
    output = root / dataset / "output" / method
    tables = [
        (f"{dataset}-report.{suffix}.tsv", label) for label, suffix, _ in MATRICES
    ]
    tables.extend((f"{dataset}-report.{suffix}", label) for suffix, label in QUANTITATION_TABLES)
    tables.append(("acquisitions.tsv", "Quantitation acquisition mapping"))
    files = [
        result_link(output / name, root, label)
        for name, label in tables
        if (output / name).is_file()
    ]
    files.extend(
        result_link(path, root, "OpenSWATH QC report")
        for path in sorted((output / "diagnostics").glob("*.pdf"))
        if path.is_file()
    )
    return files
