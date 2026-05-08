// Thin API client — all fetch calls to the FastAPI backend

const BASE = "";

async function request(method, path, body = null) {
  const opts = {
    method,
    headers: body instanceof FormData ? {} : { "Content-Type": "application/json" },
    body: body instanceof FormData ? body : body ? JSON.stringify(body) : null,
  };
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }
  return res.json();
}

// ── Problems ──────────────────────────────────────────────────────────────────
export const listProblems = () => request("GET", "/api/problems/");
export const getProblem = (id) => request("GET", `/api/problems/${id}`);
export const deleteProblem = (id) => request("DELETE", `/api/problems/${id}`);
export const loadLeetCode = (number) => request("POST", "/api/problems/leetcode", { number });
export const loadCustom = (title, description, difficulty = "Unknown", tags = []) =>
  request("POST", "/api/problems/custom", { title, description, difficulty, tags });

export async function loadPDF(file, title = "Uploaded Problem") {
  const form = new FormData();
  form.append("file", file);
  form.append("title", title);
  const res = await fetch(`${BASE}/api/problems/pdf`, { method: "POST", body: form });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// ── Notes ─────────────────────────────────────────────────────────────────────
export const getNotes = (problemId) => request("GET", `/api/notes/${problemId}`);
export const saveNotes = (problemId, content) =>
  request("POST", `/api/notes/${problemId}`, { content });

// ── Review ────────────────────────────────────────────────────────────────────
export const getReviewDue = () => request("GET", "/api/review/due");
export const getReviewStats = () => request("GET", "/api/review/stats");
export const submitReview = (problemId, quality) =>
  request("POST", "/api/review/submit", { problem_id: problemId, quality });
export const addToReview = (problemId) =>
  request("POST", `/api/review/add/${problemId}`);
export const logError = (problemId, errorType, description) =>
  request("POST", "/api/review/errors", {
    problem_id: problemId,
    error_type: errorType,
    description,
  });
export const getErrors = (problemId) =>
  request("GET", `/api/review/errors/${problemId}`);

// ── Patterns ──────────────────────────────────────────────────────────────────
export const getPatterns = () => request("GET", "/api/patterns/");
export const getPattern = (key) => request("GET", `/api/patterns/${key}`);

// ── LLM ───────────────────────────────────────────────────────────────────────
export const getLLMModels = () => request("GET", "/api/llm/models");

/**
 * Stream an LLM response as an async generator of token strings.
 * @param {Object} payload - StreamRequest body
 * @yields {string} token chunks
 */
export async function* streamLLM(payload) {
  const res = await fetch(`${BASE}/api/llm/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || `HTTP ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop(); // keep incomplete last line
    for (const line of lines) {
      if (!line.startsWith("data: ")) continue;
      const data = line.slice(6).trim();
      if (data === "[DONE]") return;
      try {
        const parsed = JSON.parse(data);
        if (parsed.token) yield parsed.token;
      } catch {
        // skip malformed
      }
    }
  }
}
