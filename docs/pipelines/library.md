# Spectral library generation

**EasyPQP** combines validated identification evidence and measured spectra into the library used by DIA-NN or OpenSWATH for quantitation. Protein labels come from the upstream grouping method.

![Spectral library generation workflow](flowcharts/library.svg)

[Open the original flowchart at full size](flowcharts/library.svg).

## How it works

1. Match each sample’s validated idXML to its mzML acquisitions. For samples with multiple fractions, OpenMS IDRipper separates the identification records by source acquisition.
2. Prepare an EasyPQP-compatible idXML using posterior error probabilities. For ranked DIA data, match each candidate to the PSM report by acquisition, scan and original MSFragger rank. Check its peptide and charge before extracting peaks.
3. Build the library using the accepted PSM and peptide reports from validation. These reports determine the accepted evidence and protein labels. When at least 50 precursors match the reference, EasyPQP uses cross-validation to choose how much to smooth the retention-time alignment curve.
4. Check that every library peptide appears in the accepted peptide report and has a protein ID. A failed check stops the workflow before DIA-NN or OpenSWATH runs.
5. For fractionated experiments, build a library for each `fraction_id` across samples, label its rows by fraction, and combine the checked libraries into one TSV for [quantitation](quantitation.md). OpenSWATH also retains the input fraction ID in single-fraction libraries so its report matches the QC acquisition manifest.

## Inputs and outputs

SpectroMesa-DIA supplies the required inputs automatically: mzML acquisitions, validated idXML files, and the cohort PSM and peptide reports. The main output is the EasyPQP TSV used by the next step, with a SHA-512 checksum. Optional intermediate files can help investigate a failed library build.

For diaPASEF data, the search pipeline fills missing ion mobility (`IM`) values from the reconstructed mzML. EasyPQP automatically reads `IM` from the validated idXML and writes `PrecursorIonMobility` to the library TSV.

Use the same `fraction_id` for corresponding fractions across samples. mzML basenames must be unique across the experiment and must not contain extra dots; see [Preparing inputs](../inputs.md).

!!! note "The score is selected for you"
    SpectroMesa-DIA sets `idxml_score_type` to `Posterior Error Probability` for the documented validation routes, and `easypqp_score_type` already defaults to `PEP`. Keep these aligned: a q-value and a posterior error probability have different meanings.

## Parameter reference

Use the `generate_ProteomicSpectralLibrary` block inside `params` in your run configuration. Values below describe this step as used by SpectroMesa-DIA. Settings marked automatically supplied do not need to be repeated.

### Analysis settings

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `rt_reference` | Path | Unset | Optional kit TSV with `modified_peptide`, `precursor_charge`, and `irt` columns. EasyPQP uses it for every fraction library. When omitted, EasyPQP selects a reference run. |
| `easypqp_score_type` | Text | PEP | Meaning of the selected score; use the exact score type required by EasyPQP. Choices: `PEP`, `q-value`. |
| `save_intermediate_files` | Boolean | false | Publish additional intermediate files for inspection. Final outputs and execution logs are retained independently. |

### Software and containers

These defaults record the software environment. When replacing an image, check its compatibility with the workflow; a version label alone does not guarantee the required tools are installed.

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `easypqp_version` | Text | 0.1.59 | EasyPQP container version |
| `docker_image_easypqp` | Text | ghcr.io/theboutroslab/easypqp:0.1.59 | Container image used for easypqp. Change only when using a compatible replacement image. |
| `openms_version` | Text | 3.5.0 | OpenMS version used for IDRipper |
| `docker_image_openms` | Text | ghcr.io/theboutroslab/openms-thirdparty:3.5.0 | Container image used for openms. Change only when using a compatible replacement image. |

### Automatically supplied settings

| Parameter | Type | Default / supplied value | Meaning |
| --- | --- | --- | --- |
| `dataset_id` | Text | Shared dataset_id | Analysis name used to organize and name outputs. |
| `mzml_csv` | Path | Generated mzML manifest | CSV with sample_name,fraction_id,mzML columns; one raw fraction per row |
| `idxml_csv` | Path | Generated validation-result manifest | CSV with sample_name,idXML columns; one merged identification file per sample |
| `fractionated` | Boolean | Set automatically | Group spectra by the input fraction ID for multi-fraction cohorts and for every OpenSWATH run. |
| `idxml_score_type` | Text | Posterior Error Probability | Read this primary score from validated idXML files. SpectroMesa-DIA selects Percolator posterior error probabilities automatically. |
| `psm_tsv` | Path | Accepted PSM report from validation | Cohort-level EasyPQP psm.tsv report |
| `peptide_tsv` | Path | Peptide and protein-group report from validation | Cohort-level EasyPQP peptide.tsv report |
| `output_dir` | Path | Assigned within the analysis output | Destination for this step. Set the shared output_dir for the complete analysis. |

### Computing and temporary files

The [shared parameter reference](../parameters.md#computing-and-temporary-files) describes CPU, memory, work-directory, and container-cache settings. This pipeline declares: `work_dir`, `apptainer_library`, `apptainer_cache`, `base_resource_update`, `resource_allocation_profile_tag`, `max_cpus`, `max_memory`, `min_cpus`, `min_memory`.

The tables were checked against the [individual pipeline configuration](https://github.com/TheBoutrosLab/pipeline-generate-ProteomicSpectralLibrary/tree/v1.2.2/config) and the SpectroMesa-DIA settings that select this workflow.

## Related steps

[Overview](../overview.md) · [Shared parameters](../parameters.md) · [Configuring an analysis](../configuration.md)

## References

- [OpenMS 3 (2024)](https://doi.org/10.1038/s41592-024-02197-7).
