import { streamLLM } from "./api.js";
import { getCode, getCurrentLang } from "./editor.js";
import { tryParseVizSteps, loadSteps } from "./visualizer.js";

let chatHistory = [];

// ── Markdown renderer (no external deps) ──────────────────────────────────────

function renderMd(text) {
  return text
    // Fenced code blocks
    .replace(/```(\w+)?\n([\s\S]*?)```/g, (_, lang, code) =>
      `<pre><code class="lang-${lang || 'text'}">${escapeHTML(code.trimEnd())}</code></pre>`)
    // Inline code
    .replace(/`([^`\n]+)`/g, (_, c) => `<code>${escapeHTML(c)}</code>`)
    // Bold
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    // Italic
    .replace(/\*(.+?)\*/g, "<em>$1</em>")
    // Headers
    .replace(/^### (.+)$/gm, "<h3>$1</h3>")
    .replace(/^## (.+)$/gm, "<h2>$1</h2>")
    .replace(/^# (.+)$/gm, "<h1>$1</h1>")
    // Blockquote
    .replace(/^> (.+)$/gm, "<blockquote>$1</blockquote>")
    // Unordered list items
    .replace(/^[\*\-] (.+)$/gm, "<li>$1</li>")
    // Ordered list items
    .replace(/^\d+\. (.+)$/gm, "<li>$1</li>")
    // Wrap consecutive <li> in <ul>
    .replace(/(<li>[\s\S]*?<\/li>)(\n<li>[\s\S]*?<\/li>)*/g, m => `<ul>${m}</ul>`)
    // Horizontal rule
    .replace(/^---+$/gm, "<hr>")
    // Paragraphs (blank-line separated)
    .replace(/\n\n+/g, "\n\n")
    .split("\n\n").map(block => {
      const b = block.trim();
      if (!b) return "";
      if (b.startsWith("<h") || b.startsWith("<pre") || b.startsWith("<ul") || b.startsWith("<blockquote") || b.startsWith("<hr")) return b;
      return `<p>${b.replace(/\n/g, "<br>")}</p>`;
    }).join("\n");
}

function escapeHTML(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

// ── Chat UI ───────────────────────────────────────────────────────────────────

export function initChat() {
  document.getElementById("btn-chat-send").addEventListener("click", handleSend);
  document.getElementById("chat-textarea").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); handleSend(); }
  });

  // Quick action buttons
  document.querySelectorAll(".quick-btn").forEach(btn => {
    btn.addEventListener("click", () => {
      const action = btn.dataset.action;
      triggerAction(action);
    });
  });

  // Listen for action events from problem panel buttons
  window.addEventListener("llm-action", e => {
    const { action, extra } = e.detail;
    triggerAction(action, extra);
  });
}

export function clearHistory() {
  chatHistory = [];
  document.getElementById("chat-messages").innerHTML = "";
}

async function handleSend() {
  const textarea = document.getElementById("chat-textarea");
  const text = textarea.value.trim();
  if (!text) return;
  textarea.value = "";
  textarea.style.height = "auto";

  appendUserMsg(text);
  chatHistory.push({ role: "user", content: text });

  const problem = window.__state?.currentProblem;
  await runStream({
    action: "chat",
    question: text,
    problem_description: problem?.description || "",
    code: getCode(),
    language: getCurrentLang(),
    model: getSelectedModel(),
    history: chatHistory.slice(-12),
  });
}

async function triggerAction(action, extra = {}) {
  const problem = window.__state?.currentProblem;
  if (!problem && action !== "chat") {
    appendAssistantMsg("Please load a problem first.");
    return;
  }

  const labelMap = {
    explain: "📖 Explain this problem",
    pattern: "🎯 Identify the pattern",
    hint: "💡 Give me a hint",
    review: "🔍 Review my code",
    visualize: "📊 Generate visualization steps",
    error: "⚠️ Analyze my error",
  };

  if (labelMap[action]) appendUserMsg(labelMap[action]);

  const payload = {
    action,
    problem_description: problem?.description || "",
    code: getCode(),
    language: getCurrentLang(),
    model: getSelectedModel(),
    pattern: problem?.pattern || "",
    ...extra,
  };

  const fullResponse = await runStream(payload);

  // After visualize action, try to parse and load steps
  if (action === "visualize" && fullResponse) {
    const steps = tryParseVizSteps(fullResponse);
    if (steps) {
      loadSteps(steps);
      // Switch to visualization tab
      document.querySelector('[data-tab="visualization"]')?.click();
    }
  }
}

async function runStream(payload) {
  const msgEl = appendAssistantMsg("");
  const contentEl = msgEl.querySelector(".msg-content");
  contentEl.classList.add("streaming-cursor");
  let full = "";

  try {
    for await (const token of streamLLM(payload)) {
      full += token;
      contentEl.innerHTML = renderMd(full);
      // Auto-scroll
      const container = document.getElementById("chat-messages");
      container.scrollTop = container.scrollHeight;
    }
  } catch (err) {
    if (err.message.includes("Failed to fetch") || err.message.includes("ECONNREFUSED")) {
      full = "**Cannot reach Ollama.** Please ensure Ollama is running:\n```bash\nollama serve\n```\nThen pull a model:\n```bash\nollama pull llama3.2\n```";
    } else {
      full += `\n\n**Error:** ${err.message}`;
    }
    contentEl.innerHTML = renderMd(full);
  } finally {
    contentEl.classList.remove("streaming-cursor");
  }

  if (payload.action === "chat") {
    chatHistory.push({ role: "assistant", content: full });
  }
  return full;
}

function appendUserMsg(text) {
  const el = document.createElement("div");
  el.className = "msg user";
  el.innerHTML = escapeHTML(text).replace(/\n/g, "<br>");
  document.getElementById("chat-messages").appendChild(el);
  scrollToBottom();
  return el;
}

function appendAssistantMsg(text) {
  const el = document.createElement("div");
  el.className = "msg assistant";
  el.innerHTML = `<div class="msg-content">${text ? renderMd(text) : ""}</div>`;
  document.getElementById("chat-messages").appendChild(el);
  scrollToBottom();
  return el;
}

function scrollToBottom() {
  const c = document.getElementById("chat-messages");
  c.scrollTop = c.scrollHeight;
}

function getSelectedModel() {
  return document.getElementById("model-select")?.value || "llama3.2";
}
