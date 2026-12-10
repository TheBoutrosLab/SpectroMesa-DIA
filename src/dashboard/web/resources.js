import { setSelectOptions } from "./dom.js";
import { drawChart, plotGrid } from "./charts.js";
import { describeStage } from "./workflow-stages.js";

/** Set resource chart axes and preserve the supplied order of stages or processes. */
function resourceAxes(rows, unit) {
  return {
    margin: {l: 12, r: 16, t: 32, b: 48},
    xaxis: {title: unit, rangemode: "tozero", gridcolor: plotGrid},
    yaxis: {
      type: "category", autorange: "reversed", automargin: true,
      categoryorder: "array", categoryarray: rows,
      tickvals: rows,
      ticktext: rows.map(label => label.length > 24 ? label.slice(0, 12) + "…" + label.slice(-11) : label),
    },
  };
}

/** Draw stage runtime bars from the metapipeline trace. */
function renderRuntime(points) {
  const names = points.map(point => describeStage(point.name).title);
  const element = document.getElementById("resource-time");
  element.style.height = Math.max(230, 100 + names.length * 36) + "px";
  drawChart(element, points.length ? [{
    type: "bar", orientation: "h", y: names, x: points.map(point => point.seconds),
    hovertemplate: "%{y}<br>%{x:,.4~g} s<extra></extra>",
  }] : [], resourceAxes(names, "Execution time (s)"), "No metapipeline stage runtimes available.");
}

/** Draw task resource distributions from child traces for the current scope. */
function renderUsageChart(id, series, unit, order, stageLabels) {
  const label = name => stageLabels?.get(name) || name;
  // Each boxplot uses the minimum, 25th percentile, median, 75th percentile, and maximum.
  const traces = series.filter(([, points]) => points.length).map(([name, points]) => {
    const bounds = index => points.map(point => point.bounds[index]);
    return {
      name, type: "box", orientation: "h", boxpoints: false,
      y: points.map(point => label(point.name)),
      lowerfence: bounds(0), q1: bounds(1), median: bounds(2), q3: bounds(3), upperfence: bounds(4),
    };
  });
  // Keep the execution order and omit rows with no measurement for this chart.
  const measured = new Set(traces.flatMap(trace => trace.y));
  const rows = order.map(label).filter(name => measured.has(name));
  const element = document.getElementById(id);
  element.style.height = Math.max(230, 100 + rows.length * 36) + "px";
  drawChart(element, traces, {
    boxmode: "group",
    showlegend: series.length > 1,
    legend: {orientation: "h", x: 0, y: 1.02, yanchor: "bottom"},
    ...resourceAxes(rows, unit),
  });
}

/** Populate the stage selector and connect it to all four resource charts. */
export function initResources(resources, runtime) {
  const stages = Object.keys(resources.stages)
    .map(name => ({name, ...describeStage(name)}))
    .sort((first, second) => first.order - second.order);
  document.getElementById("resource-controls").hidden = !stages.length;
  const select = document.getElementById("resource-stage");
  const stageLabels = new Map(stages.map(({name, title}) => [name, title]));
  setSelectOptions(select, [["", "All stages"], ...stageLabels]);

  /** Update the grid for the selected child pipeline or for all stages. */
  function update() {
    const stage = select.value;
    const usage = resources.stages[stage];
    const data = usage?.distributions || resources.all;
    const labels = stage ? null : stageLabels;
    const order = usage?.order || [...stageLabels.keys()];
    renderUsageChart("resource-cpu", [["CPU", data["%cpu"]]], "Average CPU cores", order, labels);
    renderUsageChart("resource-memory", [["Peak RSS", data.peak_rss]], "Peak RSS (MiB)", order, labels);
    // The runtime panel uses child task distributions only when a stage is selected.
    if (usage) {
      renderUsageChart("resource-time", [["Runtime", data.realtime]], "Execution time (s)", order, labels);
    } else {
      renderRuntime(runtime);
    }
    renderUsageChart("resource-io", [["Read", data.rchar], ["Written", data.wchar]],
                     "Logical I/O (MiB)", order, labels);
  }
  select.onchange = update;
  update();
}
