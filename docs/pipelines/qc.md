# Quality control

The QC pipeline brings together acquisition, identification, protein-grouping, library, and quantitation summaries. It also creates interactive MS1 peak maps to help you inspect the acquisitions.

![Quality control workflow](flowcharts/qc.svg)

[Open the original flowchart at full size](flowcharts/qc.svg).

## How it works

1. Extract acquisition metrics from mzML files or the original Bruker `.d` directories.
2. Summarize unfiltered search results, filtered identifications, and available MSBooster feature files.
3. Summarize the selected protein groups and the evidence exported for library generation.
4. Summarize the selected DIA-NN or OpenSWATH report and produce metric tables and Plotly MS1 peak maps.

This step reports what happened during the analysis; it does not change identification thresholds or quantitation results. Sample-level quantitation summaries and acquisition-level summaries describe different units when samples have multiple fractions.

OpenSWATH precursor counts and quantity distributions are reported per sample and fraction. Protein-group metrics count each group once per sample. DIA-NN metrics remain sample-level. The QC table records the engine in `source_process`.

## Inputs and outputs

SpectroMesa-DIA supplies all result files and manifests automatically. For Bruker data, the acquisition manifest retains both the reconstructed mzML used for search matching and the original `.d` path used for acquisition QC.

Outputs include QC TSV files and interactive HTML peak maps. The default QC image uses pyOpenMS `3.7.0` and streams spectra from original Bruker `.d` directories. Plotly is supplied by the configured MultiQC image. See [Understanding results](../results.md) for output locations.

## Parameter reference

Use the `qc_ProteomicDIA` block inside `params` in your run configuration. Values below describe this step as used by SpectroMesa-DIA. Settings marked automatically supplied do not need to be repeated.

### Software and containers

These defaults record the software environment. When replacing an image, check its compatibility with the workflow; a version label alone does not guarantee the required tools are installed.

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `docker_image_plotly` | Text | multiqc/multiqc:v1.35 | Container image used for plotly. Change only when using a compatible replacement image. |
| `pyopenms_version` | Text | 3.7.0 | Lab pyOpenMS container version |
| `docker_image_pyopenms` | Text | ghcr.io/theboutroslab/pyopenms:3.7.0 | Container image used for pyOpenMS. Use an image with streaming Bruker support for `.d` input. |

### MS1 figures

| Parameter | Type | Default | Meaning |
| --- | --- | --- | --- |
| `max_scans` | Integer | 350 | Maximum MS1 scans sampled per acquisition for the landscape. Use 0 to include every scan. |

### Automatically supplied settings

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `dataset_id` | Text | Shared dataset_id | Analysis name used to organize and name outputs. |
| `mzml_csv` | Path | Generated acquisition manifest | CSV with sample_name,fraction_id,path and optional acquisition_path (.mzML or Bruker .d); one row per sample/fraction pair |
| `search_idxml_csv` | Path | Generated search-result manifest | Metapipeline validation.csv with sample_name,search_engine,idXML |
| `filtered_idxml_csv` | Path | Generated filtered-identification manifest | CSV with sample_name,idXML for final filtered validation results |
| `psm_features_csv` | Path | Generated PSM-feature manifest | Optional sample_name,search_engine,route,fraction_id,path manifest for published MSBooster PIN or PSMFeatureExtractor idXML files |
| `inference_route` | Text | Selected validation protein-grouping method | ProteinProphet, Fido, or Epifany, matching the validation step. |
| `protein_groups` | Path | Protein groups from validation | Cohort idXML for ProteinProphet or EPIFANY, or the Fido groups JSON. |
| `library_tsv` | Path | Generated EasyPQP TSV | EasyPQP library TSV |
| `export_summary_tsv` | Path | Validation export summary | Validation EasyPQP export summary TSV |
| `quantitation_method` | Text | From quantitation | Identifies DIA-NN or OpenSWATH in the published metrics. |
| `quantitation_report` | Path | Final quantitation report | Cohort TSV published by the selected engine. |
| `output_dir` | Path | Assigned within the analysis output | Destination for this step. Set the shared output_dir for the complete analysis. |

### Computing and temporary files

The [shared parameter reference](../parameters.md#computing-and-temporary-files) describes CPU, memory, work-directory, and container-cache settings. This pipeline declares: `work_dir`, `base_resource_update`, `max_cpus`, `max_memory`, `min_cpus`, `min_memory`, `resource_allocation_profile_tag`, `ucla_cds`.

The tables were checked against the [individual pipeline configuration](https://github.com/TheBoutrosLab/pipeline-qc-ProteomicDIA/tree/v1.3.4/config) and the SpectroMesa-DIA settings that select this workflow.

## Related steps

[Overview](../overview.md) · [Shared parameters](../parameters.md) · [Configuring an analysis](../configuration.md)

## References

- [OpenMS 3 (2024)](https://doi.org/10.1038/s41592-024-02197-7).
