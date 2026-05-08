import { getPatterns } from "./api.js";

let patterns = [];

export async function initPatterns() {
  try {
    patterns = await getPatterns();
    renderPatternNav();
  } catch {
    // API might not be ready yet
  }

  document.getElementById("btn-patterns").addEventListener("click", () => {
    openPatternsModal();
  });
  document.getElementById("btn-close-patterns").addEventListener("click", () => {
    document.getElementById("patterns-modal").classList.remove("open");
  });
  document.getElementById("patterns-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) document.getElementById("patterns-modal").classList.remove("open");
  });
}

async function openPatternsModal() {
  if (!patterns.length) {
    patterns = await getPatterns().catch(() => []);
    renderPatternNav();
  }
  document.getElementById("patterns-modal").classList.add("open");
  if (patterns.length) selectPattern(patterns[0].key);
}

function renderPatternNav() {
  const nav = document.getElementById("pattern-nav");
  nav.innerHTML = "";
  patterns.forEach(p => {
    const btn = document.createElement("button");
    btn.className = "pattern-nav-item";
    btn.dataset.key = p.key;
    btn.innerHTML = `${p.emoji || "📌"} ${p.name}`;
    btn.addEventListener("click", () => selectPattern(p.key));
    nav.appendChild(btn);
  });
}

async function selectPattern(key) {
  // Update nav active state
  document.querySelectorAll(".pattern-nav-item").forEach(b => {
    b.classList.toggle("active", b.dataset.key === key);
  });

  // Fetch full pattern detail
  const detail = document.getElementById("pattern-detail");
  detail.innerHTML = `<div style="color:var(--text-muted);padding:20px">Loading...</div>`;

  try {
    const p = await import("./api.js").then(m => m.getPattern(key));
    renderPatternDetail(p);
  } catch {
    detail.innerHTML = `<div style="color:var(--danger)">Failed to load pattern.</div>`;
  }
}

function renderPatternDetail(p) {
  const template = p.template?.python || "";
  const whenItems = (p.when_to_use || []).map(w => `<li>${escapeHTML(w)}</li>`).join("");
  const examples = (p.examples || []).map(e =>
    `<span class="example-chip" title="Click to search">${escapeHTML(e)}</span>`
  ).join("");

  document.getElementById("pattern-detail").innerHTML = `
    <div class="pattern-detail">
      <h2>${p.emoji || ""} ${p.name}</h2>
      <div class="category">${p.category}</div>
      <p>${escapeHTML(p.description || "")}</p>

      ${p.complexity ? `
      <h3>Complexity</h3>
      <div class="complexity">
        <span>⏱ ${p.complexity.time}</span>
        <span>💾 ${p.complexity.space}</span>
      </div>` : ""}

      ${p.key_insight ? `
      <h3>Key Insight</h3>
      <p style="color:var(--warning)">${escapeHTML(p.key_insight)}</p>` : ""}

      ${whenItems ? `
      <h3>When to Use</h3>
      <ul>${whenItems}</ul>` : ""}

      ${template ? `
      <h3>Template (Python)</h3>
      <pre>${escapeHTML(template)}</pre>` : ""}

      ${examples ? `
      <h3>Classic Problems</h3>
      <div class="example-chips">${examples}</div>` : ""}
    </div>`;
}

function escapeHTML(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}
