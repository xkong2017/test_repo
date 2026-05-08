import { getNotes, saveNotes, getErrors, logError } from "./api.js";
import { showToast } from "./app.js";

let currentProblemId = null;
let saveTimer = null;

export function initNotes() {
  document.getElementById("btn-save-notes").addEventListener("click", handleSave);

  // Auto-save on typing with debounce
  document.getElementById("notes-textarea").addEventListener("input", () => {
    clearTimeout(saveTimer);
    saveTimer = setTimeout(() => {
      if (currentProblemId) handleSave(true); // silent save
    }, 2000);
  });
}

export async function loadNotesForProblem(problemId) {
  currentProblemId = problemId;
  try {
    const data = await getNotes(problemId);
    document.getElementById("notes-textarea").value = data.content || "";
    await loadErrorLog(problemId);
  } catch {
    document.getElementById("notes-textarea").value = "";
  }
}

async function handleSave(silent = false) {
  if (!currentProblemId) return;
  const content = document.getElementById("notes-textarea").value;
  try {
    await saveNotes(currentProblemId, content);
    if (!silent) showToast("Notes saved", "success");
  } catch {
    if (!silent) showToast("Failed to save notes", "error");
  }
}

async function loadErrorLog(problemId) {
  const container = document.getElementById("error-log-list");
  container.innerHTML = "";
  try {
    const errors = await getErrors(problemId);
    if (!errors.length) {
      container.innerHTML = '<p style="color:var(--text-muted);font-size:12px">No errors logged yet</p>';
      return;
    }
    errors.forEach(e => {
      const el = document.createElement("div");
      el.className = "error-item";
      const date = new Date(e.created_at).toLocaleDateString();
      el.innerHTML = `
        <div class="err-type">${e.error_type.replace("_", " ")} — ${date}</div>
        <div class="err-desc">${escapeHTML(e.description)}</div>`;
      container.appendChild(el);
    });
  } catch {
    // silently ignore
  }
}

export function refreshErrorLog() {
  if (currentProblemId) loadErrorLog(currentProblemId);
}

function escapeHTML(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
