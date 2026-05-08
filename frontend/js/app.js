import { initEditor, setLanguage, setTemplate, getCurrentLang } from "./editor.js";
import { initChat, clearHistory } from "./chat.js";
import { initNotes, loadNotesForProblem, refreshErrorLog } from "./notes.js";
import { initReview, refreshReviewQueue } from "./review.js";
import { initPatterns } from "./patterns.js";
import { renderFromInput, stepForward, stepBack } from "./visualizer.js";
import {
  listProblems, loadLeetCode, loadCustom, loadPDF,
  getLLMModels, logError, addToReview,
} from "./api.js";

// ── Global State ──────────────────────────────────────────────────────────────
export const __state = { currentProblem: null };
window.__state = __state;

// ── Startup ───────────────────────────────────────────────────────────────────
async function init() {
  initEditor(document.getElementById("code-editor"));
  initChat();
  initNotes();
  await Promise.all([initReview(), initPatterns(), refreshProblemList()]);
  await checkOllamaStatus();
  setupTabs();
  setupEventListeners();
}

// ── Problem List ──────────────────────────────────────────────────────────────
async function refreshProblemList() {
  try {
    const problems = await listProblems();
    renderProblemList(problems);
  } catch { /* silently ignore during startup */ }
}

function renderProblemList(problems) {
  const container = document.getElementById("sidebar-problem-list");
  container.innerHTML = "";
  if (!problems.length) {
    container.innerHTML = '<p style="color:var(--text-muted);font-size:12px;padding:4px">No problems yet</p>';
    return;
  }
  problems.forEach(p => {
    const btn = document.createElement("button");
    btn.className = "problem-item";
    btn.dataset.id = p.id;
    const num = p.external_id ? `#${p.external_id} ` : "";
    const diff = p.difficulty ? ` [${p.difficulty[0]}]` : "";
    btn.textContent = `${num}${p.title}${diff}`;
    btn.title = p.title;
    btn.addEventListener("click", () => setCurrentProblem(p));
    container.appendChild(btn);
  });
}

// ── Current Problem ───────────────────────────────────────────────────────────
export async function setCurrentProblem(problem) {
  __state.currentProblem = problem;
  clearHistory();

  // Update problem header
  document.getElementById("problem-title").textContent = problem.title;

  const diffEl = document.getElementById("problem-difficulty");
  diffEl.textContent = problem.difficulty || "Unknown";
  const diffClass = { Easy: "diff-easy", Medium: "diff-medium", Hard: "diff-hard" }[problem.difficulty] || "diff-unknown";
  diffEl.className = `diff-badge ${diffClass}`;

  document.getElementById("problem-source").textContent =
    problem.source === "leetcode" ? `LC #${problem.external_id}` : problem.source;

  // Tags
  const tagsEl = document.getElementById("problem-tags");
  tagsEl.innerHTML = (problem.tags || [])
    .map(t => `<span class="tag-chip">${t}</span>`)
    .join("");

  // Show content
  document.getElementById("problem-content").innerHTML = problem.description || "";
  document.getElementById("problem-header").style.display = "";

  // Load code template for current language
  const lang = document.getElementById("lang-select")?.value || "python";
  const templates = problem.code_templates || {};
  if (templates.python || templates.javascript) {
    setTemplate(templates[lang] || templates.python || templates.javascript || "", lang);
  }

  // Switch to problem tab
  switchMainTab("problem");

  // Highlight active problem in sidebar
  document.querySelectorAll(".problem-item").forEach(btn => {
    btn.classList.toggle("active", Number(btn.dataset.id) === problem.id);
  });

  // Load notes and errors
  await loadNotesForProblem(problem.id);

  // Switch to problem tab if not already there
  document.getElementById("empty-state").style.display = "none";
}

// ── Tabs ──────────────────────────────────────────────────────────────────────
function setupTabs() {
  document.querySelectorAll("[data-tab]").forEach(btn => {
    if (btn.classList.contains("main-tab")) {
      btn.addEventListener("click", () => switchMainTab(btn.dataset.tab));
    } else if (btn.classList.contains("ai-tab")) {
      btn.addEventListener("click", () => switchAITab(btn.dataset.tab));
    }
  });
}

export function switchMainTab(tab) {
  document.querySelectorAll(".main-tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".main-tab-content").forEach(c => {
    c.classList.toggle("active", c.dataset.tab === tab);
  });
}

export function switchAITab(tab) {
  document.querySelectorAll(".ai-tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".ai-tab-content").forEach(c => {
    c.classList.toggle("active", c.dataset.tab === tab);
  });
}

// ── Event Listeners ───────────────────────────────────────────────────────────
function setupEventListeners() {
  // Load LeetCode problem
  document.getElementById("btn-load-lc").addEventListener("click", handleLoadLC);
  document.getElementById("lc-input").addEventListener("keydown", e => {
    if (e.key === "Enter") handleLoadLC();
  });

  // Load custom problem
  document.getElementById("btn-add-custom").addEventListener("click", () => {
    document.getElementById("custom-modal").classList.add("open");
  });
  document.getElementById("btn-cancel-custom").addEventListener("click", () => {
    document.getElementById("custom-modal").classList.remove("open");
  });
  document.getElementById("btn-submit-custom").addEventListener("click", handleLoadCustom);
  document.getElementById("custom-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) document.getElementById("custom-modal").classList.remove("open");
  });

  // PDF upload
  document.getElementById("pdf-input").addEventListener("change", handlePDFUpload);

  // Problem action buttons
  const actionBtnMap = {
    "btn-explain": "explain",
    "btn-pattern": "pattern",
    "btn-hint": "hint",
    "btn-review-code": "review",
    "btn-visualize": "visualize",
  };
  Object.entries(actionBtnMap).forEach(([id, action]) => {
    document.getElementById(id)?.addEventListener("click", () => {
      switchAITab("chat");
      window.dispatchEvent(new CustomEvent("llm-action", { detail: { action } }));
    });
  });

  // Add to review
  document.getElementById("btn-add-review")?.addEventListener("click", handleAddToReview);

  // Error log
  document.getElementById("btn-log-error")?.addEventListener("click", () => {
    document.getElementById("error-modal").classList.add("open");
  });
  document.getElementById("btn-cancel-error").addEventListener("click", () => {
    document.getElementById("error-modal").classList.remove("open");
  });
  document.getElementById("btn-submit-error").addEventListener("click", handleLogError);
  document.getElementById("error-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) document.getElementById("error-modal").classList.remove("open");
  });

  // Language switch
  document.getElementById("lang-select").addEventListener("change", e => {
    setLanguage(e.target.value);
  });

  // Visualization controls
  document.getElementById("btn-viz-render").addEventListener("click", handleVizRender);
  document.getElementById("btn-viz-prev").addEventListener("click", stepBack);
  document.getElementById("btn-viz-next").addEventListener("click", stepForward);
}

// ── Handlers ──────────────────────────────────────────────────────────────────
async function handleLoadLC() {
  const input = document.getElementById("lc-input");
  const num = parseInt(input.value);
  if (!num || num < 1) { showToast("Enter a valid LeetCode number", "error"); return; }

  const btn = document.getElementById("btn-load-lc");
  btn.disabled = true;
  btn.innerHTML = '<span class="loading-spinner"></span>';
  try {
    const problem = await loadLeetCode(num);
    input.value = "";
    await setCurrentProblem(problem);
    await refreshProblemList();
    showToast(`Loaded: ${problem.title}`, "success");
  } catch (e) {
    showToast(`Failed: ${e.message}`, "error");
  } finally {
    btn.disabled = false;
    btn.textContent = "Load";
  }
}

async function handleLoadCustom() {
  const title = document.getElementById("custom-title-input").value.trim();
  const desc = document.getElementById("custom-desc-input").value.trim();
  const diff = document.getElementById("custom-diff-select").value;
  if (!title || !desc) { showToast("Title and description are required", "error"); return; }

  try {
    const problem = await loadCustom(title, desc, diff);
    document.getElementById("custom-modal").classList.remove("open");
    document.getElementById("custom-title-input").value = "";
    document.getElementById("custom-desc-input").value = "";
    await setCurrentProblem(problem);
    await refreshProblemList();
    showToast("Problem added!", "success");
  } catch (e) {
    showToast(`Error: ${e.message}`, "error");
  }
}

async function handlePDFUpload(e) {
  const file = e.target.files[0];
  if (!file) return;
  const title = file.name.replace(".pdf", "");
  try {
    showToast("Parsing PDF...", "info");
    const problem = await loadPDF(file, title);
    await setCurrentProblem(problem);
    await refreshProblemList();
    showToast("PDF loaded!", "success");
  } catch (err) {
    showToast(`PDF error: ${err.message}`, "error");
  }
  e.target.value = "";
}

async function handleAddToReview() {
  if (!__state.currentProblem) return;
  try {
    await addToReview(__state.currentProblem.id);
    await refreshReviewQueue();
    showToast("Added to review queue", "success");
  } catch (e) {
    showToast(e.message, "error");
  }
}

async function handleLogError() {
  if (!__state.currentProblem) return;
  const type = document.getElementById("error-type-select").value;
  const desc = document.getElementById("error-desc-input").value.trim();
  if (!desc) { showToast("Please describe the error", "error"); return; }

  try {
    await logError(__state.currentProblem.id, type, desc);
    document.getElementById("error-modal").classList.remove("open");
    document.getElementById("error-desc-input").value = "";
    showToast("Error logged", "success");
    // Refresh error log in notes tab
    refreshErrorLog();
  } catch (e) {
    showToast(e.message, "error");
  }
}

function handleVizRender() {
  const type = document.getElementById("viz-type").value;
  const input = document.getElementById("viz-input").value.trim();
  if (!input && type !== "graph") {
    showToast("Enter data to visualize", "error"); return;
  }
  renderFromInput(type, input || "[]");
}

// ── Ollama Status ─────────────────────────────────────────────────────────────
async function checkOllamaStatus() {
  const statusEl = document.getElementById("ollama-status");
  const modelSelect = document.getElementById("model-select");
  try {
    const { running, models } = await getLLMModels();
    if (running && models.length) {
      statusEl.textContent = "● Ollama";
      statusEl.className = "ok";
      statusEl.title = models.join(", ");
      modelSelect.innerHTML = models.map(m => `<option value="${m}">${m}</option>`).join("");
    } else {
      statusEl.textContent = "○ Ollama";
      statusEl.className = "err";
      statusEl.title = "Ollama not running. Run: ollama serve";
    }
  } catch {
    statusEl.textContent = "○ Offline";
    statusEl.className = "err";
  }
}

// ── Toast notification ────────────────────────────────────────────────────────
let toastTimer = null;
export function showToast(message, type = "info") {
  const toast = document.getElementById("toast");
  toast.textContent = message;
  toast.className = `show ${type}`;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toast.classList.remove("show"), 3000);
}

// ── Boot ──────────────────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", init);
