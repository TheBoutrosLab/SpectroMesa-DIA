# DIA quantitation

Choose **DIA-NN** (default) or **OpenSWATH** with `params.quantitate_ProteomicDIA.quantitation_method`. Both use the EasyPQP library and the sample and fraction assignments from the acquisition CSV. Both send their final report to QC.

![DIA quantitation workflow](flowcharts/quantitation.svg)

[Open the original flowchart at full size](flowcharts/quantitation.svg).

## DIA-NN workflow

1. Prepare the EasyPQP TSV for DIA-NN, validating and expanding the fragment annotations without changing the source library.
2. Analyze all samples together for each fraction, using mzML acquisitions or the original Bruker `.d` directories.
3. For an unfractionated cohort, retain DIA-NN’s native report and quantitation matrices.
4. For a fractionated cohort, combine confident normalized precursor observations across fractions, sum repeated precursor quantities within each sample, and calculate sample-level protein-group quantities with `diann_maxlfq()` from the DIA-NN R package.

The fractionated calculation does not apply extra cross-fraction intensity scaling. Its protein-group quantities are calculated by the aggregation step and should not be described as DIA-NN’s native QuantUMS output.

## OpenSWATH workflow

!!! warning "OpenSWATH requires non-overlapping DIA isolation windows"
    If your acquisition used staggered, overlapping isolation windows, demultiplex the data with ProteoWizard in convert-MSData before running OpenSWATH. Add `--filter "demultiplex optimization=overlap_only"` to `params.convert_MSData.pwiz_extra_args` in your run configuration. If your mzML is already demultiplexed, skip this filter. See [MS data conversion](conversion.md#how-it-works).

OpenSWATH prepares assays and decoys per fraction and extracts chromatograms from each acquisition. PyProphet scores peak groups across the cohort and estimates peptide and protein confidence. For multiple samples, TRIC aligns features across samples within each fraction. A single sample uses direct feature selection. Both routes retain upstream protein groups.

For a deliberately uncalibrated full-gradient search, set `OpenSwathWorkflow.rt_extraction_window = -1.0`, `OpenSwathWorkflow.Calibration.auto_irt.enabled = false`, and `OpenSwathWorkflow.Scoring.Scores.use_rt_score = false`. See the [v2.0.2 OpenSWATH guide](https://github.com/TheBoutrosLab/pipeline-quantitate-ProteomicDIA/blob/v2.0.2/docs/openswath.md) for acquisition preparation, calibration, and selection details.

### Bruker diaPASEF input

The default lab OpenMS image requires DIA mzML. To quantify original timsTOF `.d` directories, select the official OpenMS tools image in your run configuration:

```groovy
params {
    quantitate_ProteomicDIA {
        quantitation_method = 'OpenSWATH'
        docker_image_openms = 'ghcr.io/openms/openms-tools:v3.6.0'
        openswath_supports_bruker = true
    }
}
```

The Linux/amd64 build of this tag lists `d` as an accepted input for `OpenSwathWorkflow`, confirming that its OpenTIMS reader is compiled in. The flag tells the pipeline to pass the original acquisition to that reader. [OpenMS 3.6.0 source](https://github.com/OpenMS/OpenMS/blob/v3.6.0/src/topp/OpenSwathWorkflow/OpenSwathWorkflow.cpp#L250-L258)

## Inputs and outputs

SpectroMesa-DIA supplies the acquisition manifest and the generated EasyPQP library. For Bruker data, quantitation uses the original `.d` acquisitions. The diaTracer pseudo-MS/MS files feed identification and library generation.

Outputs are the cohort report, precursor matrix, protein-group matrix, and quantitation logs. Final matrices contain one quantity column per `sample_name`, including experiments with multiple fractions. See [Understanding results](../results.md).

!!! important "DIA-NN protein inference"
    `no_prot_inf` already defaults to `true`. Leave it true: setting it to false allows DIA-NN to perform protein inference and changes the grouping strategy. No additional setting is needed to retain the upstream groups.

## DIA-NN settings

Place DIA-NN options in the quoted `'DIA-NN'` block inside `quantitate_ProteomicDIA`:

```groovy
params {
    quantitate_ProteomicDIA {
        'DIA-NN' {
            qvalue = 0.01
            matrix_qvalue = 0.01
        }
    }
}
```

The table lists every DIA-NN option set by this workflow. Additional version-compatible DIA-NN options can be supplied in the same block: underscores become hyphens, a true Boolean adds a flag, false omits it, and a list repeats the option. For example, `mass_acc = 10` adds `--mass-acc 10`.

The [DIA-NN command-line documentation](https://github.com/vdemichev/DiaNN#command-line-reference) describes additional flags; check that they exist in the DIA-NN version in your selected container. The workflow reserves `lib`, `fasta`, `f`, `dir`, `out`, `threads`, and `cfg`, so do not set them in this block. SpectroMesa-DIA supplies the library and acquisition paths automatically.

## Parameter reference

Use the `quantitate_ProteomicDIA` block inside `params` in your run configuration. Names beginning with `DIA-NN.` belong inside its nested `'DIA-NN'` block. Values below describe this step as used by SpectroMesa-DIA. Settings marked automatically supplied do not need to be repeated.

### Analysis settings

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `quantitation_method` | Text | `DIA-NN` | Select `DIA-NN` or `OpenSWATH` for the entire cohort. |
| `fasta` | Path | Not set | Optional source FASTA for standalone DIA-NN library workflows. Not required for the EasyPQP library supplied by SpectroMesa-DIA. |
| `copy_inputs_to_work` | Boolean | false | Copy staged acquisitions and reference files into the task work directory instead of symlinking them |

### DIA-NN options

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `DIA-NN.qvalue` | Number | 0.01 | Maximum precursor q-value in the main DIA-NN report. |
| `DIA-NN.matrix_qvalue` | Number | 0.01 | Q-value threshold for the quantitation matrices. |
| `DIA-NN.verbose` | Number | 1 | Diagnostic output level reported by DIA-NN. |
| `DIA-NN.matrices` | Boolean | true | Write precursor and protein-group quantitation matrices. |
| `DIA-NN.smart_profiling` | Boolean | true | Pass DIA-NN’s smart-profiling option for empirical spectral profiling. Its behavior depends on the bundled DIA-NN version. |
| `DIA-NN.no_quant_files` | Boolean | true | Do not write DIA-NN .quant cache files. Report tables and matrices are still produced. |
| `DIA-NN.peak_center` | Boolean | true | Pass the peak-center quantitation option used by the bundled DIA-NN workflow. |
| `DIA-NN.no_ifs_removal` | Boolean | true | Disable DIA-NN fragment interference correction. Already true in this workflow. |
| `DIA-NN.report_lib_info` | Boolean | true | Include library information in DIA-NN’s output report. |
| `DIA-NN.no_prot_inf` | Boolean | true | Disable DIA-NN protein inference. Already true; keep true to retain the groups supplied by ProteinProphet, Fido, or EPIFANY. |

### OpenSWATH settings

All entries below belong under `quantitate_ProteomicDIA`. Use the exact case shown. Optional file paths can be absolute or relative to the directory from which you launch SpectroMesa-DIA.

| Parameter | Default | Purpose |
| --- | --- | --- |
| `openswath_ini` | Unset | Base OpenSwathWorkflow INI. Explicit settings in the workflow block override it. |
| `openswath_calibrants` | Unset | Optional OpenSwathWorkflow transition list. End-to-end spike-in calibration is pending in SpectroMesa-DIA. [Track support](https://github.com/TheBoutrosLab/SpectroMesa-DIA/issues/47). |
| `openswath_rt_norm` | Unset | Shared RT transformation (.trafoXML), as an alternative to calibrants. Use only if it applies to all runs. |
| `openswath_windows` | Unset | TSV describing acquisition isolation windows. |
| `openswath_save_chromatograms` | false | Retain extracted chromatograms (.sqMass) in task work directories. |
| `openswath_supports_bruker` | false | Enable original Bruker input with a compatible OpenTIMS-enabled image. |
| `OpenSwathAssayGenerator`, `OpenSwathDecoyGenerator`, `OpenSwathWorkflow` | Native OpenMS defaults | Override the named tool's native options. Nested blocks map to INI subsections. |
| `PyProphet` | LDA for scoring | Supports `score`, `'infer-peptide'`, `'infer-protein'`, and `export` blocks. The default export retains alternative peak groups and decoys for feature selection. |
| `TRIC` | LocalMST, lowess | Alignment options include `max_rt_diff` (60), `fdr_cutoff` (0.01), `max_fdr_quality` (0.05), and `alignment_score` (0.0001). |
| `AggregateOpenSWATHQuantitation.qvalue` | 0.01 | Peak-group q-value cutoff for direct feature selection. TRIC can retain aligned measurements with weaker direct evidence. |
| `AggregateOpenSWATHQuantitation.peptide_qvalue`, `AggregateOpenSWATHQuantitation.protein_qvalue` | 0.01 each | Peptide and protein-group identity cutoffs. Global cutoffs apply to both selection routes. |
| `AggregateOpenSWATHQuantitation.normalization` | `none` | Choose `median` to scale positive measurements with one factor per biological sample across all its fractions. |

### Software and containers

These defaults record the software environment. When replacing an image, check its compatibility with the workflow; a version label alone does not guarantee the required tools are installed.

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `docker_image_pyopenms` | Text | ghcr.io/theboutroslab/pyopenms:3.5.0 | Container image used for pyopenms. Change only when using a compatible replacement image. |
| `docker_image_openms` | Text | ghcr.io/theboutroslab/openms:3.6.0 | OpenSWATH assay preparation and extraction. |
| `docker_image_pyprophet` | Text | ghcr.io/theboutroslab/pyprophet:3.0.15 | Peak-group scoring and peptide/protein confidence estimation. |
| `docker_image_msproteomicstools` | Text | ghcr.io/theboutroslab/msproteomicstools:0.11.0 | TRIC alignment. |
| `docker_image_fragpipe` | Text | fcyucn/fragpipe:24.0 | Container image used for fragpipe. Change only when using a compatible replacement image. |
| `docker_image_diann_rpackage` | Text | ghcr.io/theboutroslab/diann-rpackage:af538f6 | Container image used for diann_rpackage. Change only when using a compatible replacement image. |

### Automatically supplied settings

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `dataset_id` | Text | Shared dataset_id | Analysis name used to organize and name outputs. |
| `input_csv` | Path | Generated quantitation manifest | CSV requiring sample_name and path columns; extra columns are allowed; one acquisition per sample/fraction pair. Each sample must have the same set of fractions. |
| `library` | Path | Generated EasyPQP TSV | Both methods receive the generated TSV, including `fraction_id` for multi-fraction cohorts and every OpenSWATH run. |
| `output_dir` | Path | Assigned within the analysis output | Destination for this step. Set the shared output_dir for the complete analysis. |

### Computing and temporary files

The [shared parameter reference](../parameters.md#computing-and-temporary-files) describes CPU, memory, work-directory, and container-cache settings. This pipeline declares: `work_dir`, `apptainer_library`, `apptainer_cache`, `base_resource_update`, `resource_allocation_profile_tag`, `max_cpus`, `max_memory`, `min_cpus`, `min_memory`.

The tables were checked against the [individual pipeline configuration](https://github.com/TheBoutrosLab/pipeline-quantitate-ProteomicDIA/tree/v2.0.2/config) and the SpectroMesa-DIA settings that select this workflow.

## Related steps

[Overview](../overview.md) · [Shared parameters](../parameters.md) · [Configuring an analysis](../configuration.md)

## References

- [DIA-NN: neural networks and interference correction enable deep proteome coverage in high throughput (2020)](https://doi.org/10.1038/s41592-019-0638-x).
