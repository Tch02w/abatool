"use strict";
const query = document.querySelector("#query");
const results = document.querySelector("#results");
const matches = document.querySelector("#matches");
const toggle = document.querySelector("#toggle");
const contents = document.querySelector("#contents");
const home = document.querySelector("#home");
function showMenu(open) {
  contents.classList.toggle("open", open);
  toggle.setAttribute("aria-expanded", String(open));
}

function search() {
  const terms = query.value.trim().toLowerCase().split(/\s+/);
  results.hidden = !terms[0];
  matches.replaceChildren();
  if (results.hidden) return;
  showMenu(false);
  const hits = [];
  for (const [path, title, body] of manualSections) {
    const text = (title + " " + body).toLowerCase();
    if (!terms.every(term => text.includes(term))) continue;
    const score = terms.filter(term => title.toLowerCase().includes(term)).length;
    const index = body.toLowerCase().indexOf(terms[0]);
    hits.push({path, title, body, score, offset: Math.max(0, index - 30)});
  }
  hits.sort((a, b) => b.score - a.score);
  results.querySelector("[role=status]").textContent = hits.length
    ? "找到 " + hits.length + " 个章节" : "未找到相关章节，试试变量名或页面名称。";
  for (const {path, title, body, offset} of hits) {
    const link = document.createElement("a");
    link.href = new URL(path, home.href);
    link.textContent = title;
    const snippet = document.createElement("small");
    snippet.textContent = (offset ? "…" : "") + body.slice(offset, offset + 92)
      + (body.length > offset + 92 ? "…" : "");
    link.append(snippet);
    matches.append(link);
  }
  results.scrollTop = 0;
}
query.addEventListener("input", search);
query.addEventListener("focus", search);
toggle.addEventListener("click", () => showMenu(!contents.classList.contains("open")));
document.addEventListener("click", event => {
  if (!toggle.contains(event.target)) showMenu(false);
  if (event.target !== query) results.hidden = true;
});
document.addEventListener("focusin", event => {
  if (!event.target.closest("[role=search]")) results.hidden = true;
});
document.addEventListener("keydown", event => {
  if (event.isComposing) return;
  if (event.key === "/" && event.target !== query && !event.ctrlKey && !event.metaKey && !event.altKey) {
    event.preventDefault();
    query.focus();
    query.select();
    search();
  } else if (event.key === "Escape") {
    if (!results.hidden) {
      event.preventDefault();
      query.focus();
      results.hidden = true;
    }
    showMenu(false);
  } else if (event.target === query && event.key === "Enter" && !results.hidden) {
    matches.firstElementChild?.click();
  } else if (event.target === query && event.key === "ArrowDown") {
    event.preventDefault();
    if (results.hidden) search();
    matches.firstElementChild?.focus();
  } else if (matches.contains(event.target)) {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      event.target.nextElementSibling?.focus();
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      (event.target.previousElementSibling || query).focus();
    }
  }
});
