import { createElement, createLink } from "./dom.js";
import { describeStage } from "./workflow-stages.js";

const sizeNumber = new Intl.NumberFormat(undefined, {maximumFractionDigits: 1});

/** Build the path-copy button and offer manual selection if clipboard access fails. */
function createCopyPathButton(entry) {
  const button = createElement("button", "Copy path", "btn btn-sm btn-outline-secondary");
  button.type = "button";
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(entry.path);
      button.textContent = "Copied";
    } catch {
      button.textContent = "Select the path to copy";
    }
  });
  return button;
}

/** Format a stored byte count in binary units and omit missing sizes. */
function formatFileSize(bytes) {
  if (bytes == null) return "";
  let value = bytes;
  for (const unit of ["B", "KiB", "MiB", "GiB"]) {
    if (value < 1024 || unit === "GiB") return sizeNumber.format(value) + " " + unit;
    value /= 1024;
  }
}

/** Build a file row with its open link, download button, and expandable path. */
function createFileRow(entry, index) {
  const row = createElement("li", undefined, "file-row");
  const main = createElement("div", undefined, "file-main");
  const filename = entry.path.split("/").pop();
  const extension = filename.includes(".") ? filename.split(".").pop() : "";
  const icon = createElement("span", undefined, "file-icon");
  const glyph = createElement("i", undefined, "bi bi-file-earmark");
  icon.setAttribute("aria-hidden", "true");
  icon.append(glyph);

  const identity = createElement("div", undefined, "file-identity");
  const open = createLink(entry, entry.label);
  open.className = "file-name";
  const metadata = [
    entry.label !== filename ? filename : "",
    extension.toUpperCase(),
    formatFileSize(entry.bytes),
  ].filter(Boolean);
  identity.append(open, createElement("div", metadata.join(" · "), "file-meta"));
  main.append(icon, identity);

  const controls = createElement("div", undefined, "file-actions");
  const download = createLink(entry, "Download", true);
  download.className = "btn btn-sm btn-outline-secondary";
  const toggle = createElement("button", "Path", "btn btn-sm btn-outline-secondary");
  toggle.type = "button";
  toggle.setAttribute("aria-label", "Show path for " + entry.label);
  toggle.setAttribute("aria-expanded", "false");
  const location = createElement("div", undefined, "file-location");
  location.id = "file-location-" + index;
  location.hidden = true;
  // Associate the Path button with the panel it reveals for assistive technology.
  toggle.setAttribute("aria-controls", location.id);
  toggle.onclick = () => {
    location.hidden = !location.hidden;
    toggle.setAttribute("aria-expanded", String(!location.hidden));
    toggle.setAttribute("aria-label", (location.hidden ? "Show" : "Hide") + " path for " + entry.label);
  };
  location.append(createElement("code", entry.path), createCopyPathButton(entry));
  controls.append(download, toggle);
  row.append(main, controls, location);
  return row;
}

/** Show a compact page range with ellipses for skipped pages. */
function pageNumbers(page, totalPages) {
  if (totalPages <= 7) return Array.from({length: totalPages}, (_, index) => index + 1);
  if (page <= 4) return [1, 2, 3, 4, 5, null, totalPages];
  if (page >= totalPages - 3) {
    return [1, null, totalPages - 4, totalPages - 3, totalPages - 2, totalPages - 1, totalPages];
  }
  return [1, null, page - 1, page, page + 1, null, totalPages];
}

/** Build the stage-based file browser and retain its search and pagination state. */
export function initFiles(files) {
  const workflowGroups = files.filter(group => group.files.length).map(group => ({
    ...describeStage(group.name),
    entries: group.files,
  })).sort((a, b) => a.order - b.order);
  const groups = [
    {title: "All files", entries: workflowGroups.flatMap(group => group.entries)},
    ...workflowGroups,
  ];
  const stageNavigation = document.getElementById("file-stages");
  const searchInput = document.getElementById("file-search");
  const emptyMessage = document.getElementById("file-empty");
  const pagination = document.getElementById("file-pagination");
  const pageList = pagination.querySelector(".pagination");
  const stageButtons = [];
  const pageSize = 15;
  let selectedStage = 0;
  let page = 1;

  /** Create a page control and keep keyboard focus in the pager after navigation. */
  function createPageItem(text, label, targetPage, totalPages) {
    const item = createElement("li", undefined, "page-item");
    const button = createElement("button", text, "page-link");
    button.type = "button";
    button.disabled = targetPage < 1 || targetPage > totalPages;
    button.setAttribute("aria-label", label);
    if (targetPage === page) {
      item.classList.add("active");
      button.setAttribute("aria-current", "page");
    }
    button.onclick = () => {
      if (targetPage === page) return;
      page = targetPage;
      renderFiles();
      const sameControl = pageList.querySelector('[aria-label="' + label + '"]:not(:disabled)');
      const currentPage = pageList.querySelector('[aria-current="page"]');
      (sameControl || currentPage)?.focus({preventScroll: true});
    };
    item.append(button);
    return item;
  }

  /** Render numbered pagination only when the filtered results span multiple pages. */
  function renderPagination(totalPages) {
    pagination.hidden = totalPages < 2;
    if (pagination.hidden) {
      pageList.replaceChildren();
      return;
    }
    const numbers = pageNumbers(page, totalPages).map(number => {
      if (number !== null) return createPageItem(String(number), "Page " + number, number, totalPages);
      const gap = createElement("li", undefined, "page-item disabled");
      gap.setAttribute("aria-hidden", "true");
      gap.append(createElement("span", "…", "page-link"));
      return gap;
    });
    pageList.replaceChildren(
      createPageItem("‹", "Previous page", page - 1, totalPages),
      ...numbers,
      createPageItem("›", "Next page", page + 1, totalPages),
    );
  }

  /** Filter the selected stage and update the visible rows and page controls. */
  function renderFiles() {
    const group = groups[selectedStage];
    const query = searchInput.value.trim().toLowerCase();
    const entries = group.entries.filter(entry =>
      (entry.label + " " + entry.path).toLowerCase().includes(query)
    );
    const start = (page - 1) * pageSize;
    const end = Math.min(start + pageSize, entries.length);
    document.getElementById("file-stage-title").textContent = group.title;
    document.getElementById("file-count").textContent = entries.length > pageSize
      ? (start + 1) + "–" + end + " of " + entries.length + " files"
      : entries.length + (entries.length === 1 ? " file" : " files");
    document.getElementById("file-inventory").replaceChildren(...entries.slice(start, end).map(createFileRow));
    emptyMessage.hidden = Boolean(entries.length);
    emptyMessage.textContent = query ? "No files match this filter." : "No published files available.";
    renderPagination(Math.ceil(entries.length / pageSize));
    stageButtons.forEach((button, index) => button.setAttribute("aria-pressed", String(index === selectedStage)));
  }

  // Reset pagination on stage or search changes because the new result set may have fewer pages.
  groups.forEach((group, index) => {
    const button = createElement("button", undefined, "file-stage");
    button.type = "button";
    button.append(createElement("span", group.title), createElement("span", String(group.entries.length), "stage-count"));
    button.onclick = () => {
      selectedStage = index;
      page = 1;
      renderFiles();
    };
    stageButtons.push(button);
    stageNavigation.append(button);
  });
  searchInput.oninput = () => {
    page = 1;
    renderFiles();
  };
  renderFiles();
}
