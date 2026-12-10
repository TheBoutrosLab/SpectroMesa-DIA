import { initHelpMenu } from "./web/navigation.js";
import { initOverview } from "./web/overview.js";
import { initQualityControl } from "./web/quality-control.js";
import { initFiles } from "./web/files.js";
import { initResources } from "./web/resources.js";
import { observeChartSizes } from "./web/charts.js";

/** Display the original JSON text and offer it as an offline download. */
function initRunParameters(parameters) {
  if (parameters == null) {
    document.getElementById("parameters-unavailable").hidden = false;
    return;
  }
  document.getElementById("parameters-content").textContent = parameters;
  document.getElementById("parameters-json").hidden = false;
  const download = document.getElementById("download-parameters");
  download.href = URL.createObjectURL(new Blob([parameters], {type: "application/json"}));
  download.hidden = false;
}

/** Read the embedded report and initialize the dashboard once the page is ready. */
function initDashboard() {
  const report = JSON.parse(document.getElementById("dashboard-data").textContent);
  const {acquisitions, files, run} = report;
  const samples = [...new Set(acquisitions.map(row => row.sample))];
  // Link to the detailed report from the Overview.
  const reportSuffix = "/" + run.quantitation + "/" + run.dataset + "-report.tsv";
  const detailedReport = files.flatMap(group => group.files)
    .find(entry => entry.path.endsWith(reportSuffix));

  initHelpMenu();
  const selectSample = initQualityControl(report, samples);
  // An Overview bar click selects the corresponding QC sample before opening that tab.
  initOverview(report, samples, detailedReport, sample => {
    selectSample(sample);
    document.querySelector('.navbar a[href="#quality-control"]')?.click();
  });
  initFiles(files);
  initResources(report.resources, report.runtime);
  initRunParameters(report.parameters_json);
  observeChartSizes();
}

document.addEventListener("DOMContentLoaded", initDashboard);
