"""Summarize stage runtime and child task resource measurements."""

from __future__ import annotations

import csv
import re
from collections.abc import Callable, Iterable, Iterator
from datetime import datetime
from pathlib import Path
from statistics import quantiles
from time import monotonic, sleep
from typing import NamedTuple


NUMBER = r"(?:\d+(?:\.\d+)?|\.\d+)"
DURATION_PART = re.compile(rf"({NUMBER})\s*(ms|[dhms])")
DURATION_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1, "ms": 0.001}
BYTE_UNITS = {"B": 0, "KB": 1, "MB": 2, "GB": 3, "TB": 4, "PB": 5}
MIB = 1024 ** 2
STAGE_PROCESSES = {
    "convert-MSData-": "call_convert_msdata",
    "reconstruct-ProteomicMSMS-": "call_reconstruct_msms",
    "search-ProteomicDIA-": "call_search_dia",
    "search-ProteomicMSMS-": "call_search_msms",
    "validate-ProteomicPSM-": "call_validate_psm",
    "generate-ProteomicSpectralLibrary-": "call_spectral_library",
    "quantitate-ProteomicDIA-": "call_quantitate_dia",
    "qc-ProteomicDIA-": "call_qc_dia",
}


class TraceTask(NamedTuple):
    """Hold a task's process, status, start time, and parsed measurements."""

    process: str
    status: str
    start: float
    values: dict[str, float | None]


def duration_seconds(value: str) -> float | None:
    """Convert either formatted Nextflow duration or raw milliseconds."""
    if re.fullmatch(NUMBER, value):
        return float(value) / 1000
    parts = DURATION_PART.findall(value)
    if not parts or DURATION_PART.sub("", value).strip():
        return None
    return sum(float(amount) * DURATION_UNITS[unit] for amount, unit in parts)


def mebibytes(value: str) -> float | None:
    """Convert formatted Nextflow sizes or raw byte counts to MiB."""
    match = re.fullmatch(rf"({NUMBER})\s*([KMGTPE]?I?B)?", value.upper())
    if not match:
        return None
    amount, unit = match.groups()
    power = BYTE_UNITS.get((unit or "B").replace("I", ""))
    return float(amount) * 1024 ** power / MIB if power is not None else None


def cpu_cores(value: str) -> float | None:
    """Use one core as the equivalent of 100 percent CPU."""
    value = value.removesuffix("%")
    return float(value) / 100 if re.fullmatch(NUMBER, value) else None


RESOURCE_METRICS: dict[str, Callable[[str], float | None]] = {
    "%cpu": cpu_cores,
    "peak_rss": mebibytes,
    "rchar": mebibytes,
    "wchar": mebibytes,
}
TRACE_METRICS = {**RESOURCE_METRICS, "realtime": duration_seconds}


def trace_rows(path: Path | None) -> Iterator[tuple[str, dict[str, str | None]]]:
    """Yield task records with their process name and without the task tag."""
    if path is None or not path.is_file():
        return
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            name = row.get("process") or re.sub(r"\s+\(.*\)$", "", row.get("name") or "")
            if name and row.get("status"):
                yield name, row


def task_start(row: dict[str, str | None]) -> float:
    """Use the task start timestamp when available and submission time otherwise."""
    for field in ("start", "submit"):
        value = (row.get(field) or "").strip()
        if value and value != "-":
            if value.isdigit():
                return int(value) / 1000
            try:
                return datetime.fromisoformat(value).timestamp()
            except ValueError:
                continue
    return float("inf")


def collect_runtime(
    path: Path | None,
    roots: list[Path],
    vault: str,
) -> list[dict[str, str | float]]:
    """Read elapsed execution time for each analysis stage from the live parent trace."""
    stages = {
        process: prefix
        for prefix, process in STAGE_PROCESSES.items()
        if any(root.name.startswith(prefix) for root in roots)
    }
    if vault:
        stages["build_proteovault"] = "ProteoVault"
    if not stages or path is None or not path.is_file():
        return []

    # Nextflow flushes completed task rows asynchronously. The last stage output
    # can reach the dashboard before its trace row, so briefly wait for that row.
    deadline = monotonic() + 5
    while True:
        rows = [(name.rsplit(":", 1)[-1], row) for name, row in trace_rows(path)]
        recorded = {name for name, row in rows if row["status"] in {"COMPLETED", "CACHED"}}
        if recorded.issuperset(stages) or monotonic() >= deadline:
            break
        sleep(0.1)

    seconds_by_stage: dict[str, float] = {}
    for name, row in sorted(rows, key=lambda item: task_start(item[1])):
        if name in stages and row["status"] != "CACHED":
            seconds = duration_seconds((row.get("realtime") or "").strip())
            if seconds is not None:
                stage = stages[name]
                seconds_by_stage[stage] = seconds_by_stage.get(stage, 0) + seconds
    return [{"name": name, "seconds": seconds} for name, seconds in seconds_by_stage.items()]


def trace_tasks(root: Path) -> Iterator[TraceTask]:
    """Read task status and measured values from the published traces."""
    for path in sorted(root.glob("**/nextflow-log/trace.txt")):
        for process, row in trace_rows(path):
            values = {
                key: parse((row.get(key) or "").strip()) for key, parse in TRACE_METRICS.items()
            }
            yield TraceTask(process, row["status"] or "", task_start(row), values)


def values_for(tasks: list[TraceTask], key: str) -> list[float]:
    """Get reported measurements, excluding task results reused from cache."""
    measurements = []
    for task in tasks:
        value = task.values[key]
        if task.status != "CACHED" and value is not None:
            measurements.append(value)
    return measurements


def distributions(
    groups: dict[str, list[TraceTask]],
    metrics: Iterable[str],
) -> dict[str, list[dict[str, object]]]:
    """Store five-number summaries for plotting the tasks in each group."""
    result: dict[str, list[dict[str, object]]] = {}
    for key in metrics:
        points = []
        for label, tasks in groups.items():
            values = values_for(tasks, key)
            if values:
                quartiles = quantiles(values, method="inclusive") if len(values) > 1 else values * 3
                points.append({"name": label, "bounds": [min(values), *quartiles, max(values)]})
        result[key] = points
    return result


def collect_resources(roots: list[Path]) -> dict[str, object]:
    """Build cohort-wide stage summaries and within-stage process summaries."""
    stages: dict[str, list[TraceTask]] = {}
    stage_usage: dict[str, object] = {}
    for root in roots:
        tasks = list(trace_tasks(root))
        if not tasks:
            continue
        stages[root.name] = tasks
        processes: dict[str, list[TraceTask]] = {}
        for task in sorted(tasks, key=lambda item: (item.status == "CACHED", item.start)):
            processes.setdefault(task.process, []).append(task)
        stage_usage[root.name] = {
            "order": list(processes),
            "distributions": distributions(processes, TRACE_METRICS),
        }
    return {"all": distributions(stages, RESOURCE_METRICS), "stages": stage_usage}
