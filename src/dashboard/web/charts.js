import { createElement } from "./dom.js";

export const plotGrid = "#e7e8e4";
const theme = {
  colorway: ["#2b4565", "#b45e2b", "#687887", "#766386"],
  font: {family: "system-ui, sans-serif", size: 12, color: "#363636"},
  paper_bgcolor: "transparent",
  plot_bgcolor: "transparent",
  margin: {l: 56, r: 24, t: 12, b: 57},
  autosize: true,
};
const chartSettings = {responsive: true, displaylogo: false, displayModeBar: "hover"};

/** Update a Plotly chart and return its render promise when data are available. */
export function drawChart(element, traces, axes, emptyMessage = "No values available.") {
  if (!traces.length) {
    if (element.classList.contains("js-plotly-plot")) Plotly.purge(element);
    element.replaceChildren(createElement("p", emptyMessage, "text-secondary"));
    return;
  }
  return Plotly.react(element, traces, {...theme, ...axes}, chartSettings);
}

/** Resize charts when their cards change size or become visible. */
export function observeChartSizes() {
  const resize = new ResizeObserver(entries => {
    for (const {target} of entries) {
      const {clientWidth: width, clientHeight: height} = target;
      if (!width || !target.classList.contains("js-plotly-plot")) continue;
      if (target.matches(".qc-chart, .resource-chart")) {
        // Quarto tabs start hidden, so Plotly can initialize at its fallback width.
        if (target.layout.width !== width || target.layout.height !== height) {
          Plotly.relayout(target, {width, height, autosize: false});
        }
      } else {
        Plotly.Plots.resize(target);
      }
    }
  });
  document.querySelectorAll(".chart").forEach(element => resize.observe(element));
}
