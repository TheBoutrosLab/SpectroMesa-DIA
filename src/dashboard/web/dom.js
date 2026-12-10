/** Create a detached element with optional plain text and a CSS class string. */
export function createElement(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}

/** Replace a select's options with value and label pairs and disable it when empty. */
export function setSelectOptions(select, entries) {
  select.replaceChildren(...entries.map(([value, text]) => new Option(text, value)));
  select.disabled = entries.length === 0;
}

/** Create a link that either downloads the file or opens the URL in a new tab. */
export function createLink(entry, text, download = false) {
  const anchor = createElement("a", text);
  anchor.href = entry.url;
  if (download) {
    anchor.download = "";
  } else {
    anchor.target = "_blank";
    anchor.rel = "noopener";
  }
  return anchor;
}
