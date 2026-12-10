import { createElement, createLink, setSelectOptions } from "./dom.js";
import { drawChart, plotGrid } from "./charts.js";
import { externalLink, externalLinks } from "./navigation.js";

const metricNumber = new Intl.NumberFormat(undefined, {maximumSignificantDigits: 5});

/** Format a summary value while keeping missing measurements distinct from zero. */
function formatMetric(value) {
  if (value === null || value === undefined || value === "") return "Unavailable";
  return typeof value === "number" ? metricNumber.format(value) : String(value);
}

/** Build a cohort summary tile with its label and optional qualifier. */
function metricTile(text, value, note) {
  const tile = createElement("div", undefined, "metric");
  tile.append(createElement("strong", formatMetric(value)), createElement("span", text));
  if (note) tile.append(createElement("small", note, "metric-note"));
  return tile;
}

/** Draw one vertical bar series for a sample metric or detection count. */
function drawColumnChart(element, names, values, units, xTitle = "") {
  const available = values.some(value => value !== null && value !== undefined);
  const trace = {
    x: names, y: values, type: "bar",
    hovertemplate: "%{x}<br>%{y:,.4~g}<extra></extra>",
  };
  return drawChart(element, available ? [trace] : [], {
    xaxis: {type: "category", automargin: true, title: xTitle},
    yaxis: {title: units, rangemode: "tozero", automargin: true, gridcolor: plotGrid},
  });
}

/** List the result matrices, detailed report, and optional ProteoVault database. */
function renderPrimaryResults(matrices, files, detailedReport) {
  const matrixLabels = {
    "Protein groups": "Protein-group matrix",
    "Precursors": "Precursor matrix",
    "Stripped peptides": "Stripped-peptide matrix",
    "Modified peptides": "Modified-peptide matrix",
  };
  const vault = files.find(group => group.name === "ProteoVault")?.files[0];
  const primaryResults = matrices.map(({file}) => ({
    file, label: matrixLabels[file.label] || file.label,
  }));
  if (detailedReport) primaryResults.push({file: detailedReport, label: "Detailed quantitation report"});
  if (vault) primaryResults.push({file: vault, label: "ProteoVault database"});

  const resultsList = document.getElementById("primary-results");
  for (const {file, label} of primaryResults) {
    const row = createElement("li", undefined, "primary-result");
    const identity = createElement("div", undefined, "primary-result-identity");
    const filename = file.path.split("/").pop();
    const open = createLink(file, filename);
    open.className = "primary-result-filename";
    identity.append(createElement("strong", label), open);

    const download = createLink(file, "Download", true);
    download.className = "btn btn-sm btn-outline-primary primary-download";
    download.setAttribute("aria-label", "Download " + label);
    const icon = createElement("i", undefined, "bi bi-download");
    icon.setAttribute("aria-hidden", "true");
    download.prepend(icon);
    const controls = createElement("div", undefined, "primary-result-actions");
    if (file === vault) controls.append(externalLink(externalLinks.proteovaultR));
    controls.append(download);
    row.append(identity, controls);
    resultsList.append(row);
  }
  if (!primaryResults.length) {
    resultsList.append(createElement("li", "No primary result files available.", "text-secondary"));
  }
}

/** Show cohort counts, sample plots, and the primary result downloads. */
export function initOverview(report, samples, detailedReport, onSampleClick) {
  const {run, identifications, matrices, quantified_peptides, files} = report;
  const protein = matrices.find(matrix => matrix.file.label === "Protein groups");

  document.getElementById("run-summary").append(createElement("h2", run.dataset));
  const cutoff = run.peptide_psm_qvalue;
  const metricsList = document.getElementById("run-metrics");
  const summary = [
    ["Samples", samples.length],
    ["Peptides reported by MSFragger", identifications.search_peptides],
    ["Identified peptides", identifications.peptides, cutoff == null ? "" : "PSM q ≤ " + formatMetric(cutoff)],
    ["Quantified peptides", quantified_peptides],
    ["Inferred protein groups", identifications.protein_groups],
    ["Quantified protein groups", protein?.unique],
  ];
  for (const [text, value, note] of summary) {
    metricsList.append(metricTile(text, value, note));
  }

  // Quantitation choices come from matrices with mapped samples. QC supplies validated peptide counts.
  const identified = identifications.peptides_by_sample;
  const metrics = [
    ...matrices.filter(matrix => matrix.available && matrix.sample_count)
      .map(matrix => ["Quantified " + matrix.file.label.toLowerCase(), matrix.counts]),
    ...(Object.keys(identified).length ? [["Distinct validated peptides (QC)", identified]] : []),
  ];
  const metricSelect = document.getElementById("overview-metric");
  const sampleCounts = document.getElementById("sample-counts");
  setSelectOptions(metricSelect, metrics.map(([text], index) => [index, text]));

  /** Redraw counts for the metric selected in the per-sample chart. */
  function updateSampleCounts() {
    const [text, counts] = metrics[Number(metricSelect.value)] || ["Entities", {}];
    return drawColumnChart(sampleCounts, samples, samples.map(sample => counts[sample]), text);
  }
  metricSelect.onchange = updateSampleCounts;
  const sampleChart = updateSampleCounts();

  // Prefer protein groups for detection coverage, with another mapped matrix as a fallback.
  const coverageMatrix = protein?.available && protein.sample_count
    ? protein : matrices.find(matrix => matrix.available && matrix.sample_count);
  const coverage = coverageMatrix?.coverage || [];
  drawColumnChart(
    document.getElementById("detection"),
    coverage.map((_, index) => String(index + 1)),
    coverage,
    coverageMatrix?.file.label || "Entities",
    "Samples with a quantity",
  );
  document.getElementById("coverage-caption").textContent = coverageMatrix
    ? coverageMatrix.file.label + " · " + coverageMatrix.sample_count + " samples mapped from the matrix"
    : "No quantitative sample columns could be mapped.";
  renderPrimaryResults(matrices, files, detailedReport);
  // The chart exposes its click event once Plotly finishes rendering.
  sampleChart?.then(chart => chart.on("plotly_click", event => onSampleClick(event.points[0].x)));
}
