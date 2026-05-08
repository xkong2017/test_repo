import { getReviewDue, getReviewStats, submitReview } from "./api.js";
import { showToast } from "./app.js";

let reviewQueue = [];
let activeReviewProblemId = null;

export async function initReview() {
  await refreshReviewQueue();
  setupReviewModal();
}

export async function refreshReviewQueue() {
  try {
    reviewQueue = await getReviewDue();
    renderReviewList();
    updateReviewBadge();
  } catch {
    // silently ignore (Ollama might not be running yet)
  }
}

function renderReviewList() {
  const container = document.getElementById("review-list");
  container.innerHTML = "";

  if (!reviewQueue.length) {
    container.innerHTML = '<p style="color:var(--text-muted);font-size:12px;padding:2px 0">No reviews due 🎉</p>';
    return;
  }

  reviewQueue.slice(0, 8).forEach(card => {
    const el = document.createElement("div");
    el.className = "review-item";
    el.innerHTML = `
      <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${card.title}</span>
      <span class="diff-badge diff-${(card.difficulty || "unknown").toLowerCase()}">${card.difficulty || "?"}</span>`;
    el.style.cursor = "pointer";
    el.addEventListener("click", () => openReviewModal(card));
    container.appendChild(el);
  });

  if (reviewQueue.length > 8) {
    const more = document.createElement("p");
    more.style.cssText = "color:var(--text-muted);font-size:11px;padding:4px 6px;margin:0";
    more.textContent = `+${reviewQueue.length - 8} more`;
    container.appendChild(more);
  }
}

function updateReviewBadge() {
  const badge = document.getElementById("review-badge");
  if (reviewQueue.length > 0) {
    badge.textContent = reviewQueue.length;
    badge.classList.remove("hidden");
    badge.style.display = "";
  } else {
    badge.style.display = "none";
  }
}

function setupReviewModal() {
  // Build quality buttons
  const grid = document.getElementById("review-quality-grid");
  const qualities = [
    { q: 1, label: "Blackout", emoji: "💀" },
    { q: 2, label: "Wrong", emoji: "😓" },
    { q: 3, label: "Hard", emoji: "😤" },
    { q: 4, label: "Good", emoji: "😊" },
    { q: 5, label: "Easy", emoji: "🚀" },
  ];
  qualities.forEach(({ q, label, emoji }) => {
    const btn = document.createElement("button");
    btn.className = "quality-btn";
    btn.dataset.q = q;
    btn.innerHTML = `<span class="q-num">${emoji}</span><span class="q-label">${label}</span>`;
    btn.addEventListener("click", () => handleQualitySubmit(q));
    grid.appendChild(btn);
  });

  document.getElementById("btn-cancel-review").addEventListener("click", closeReviewModal);
  document.getElementById("review-modal").addEventListener("click", e => {
    if (e.target === e.currentTarget) closeReviewModal();
  });
}

function openReviewModal(card) {
  activeReviewProblemId = card.problem_id;
  document.getElementById("review-problem-title").textContent = card.title;
  document.getElementById("review-modal").classList.add("open");
}

function closeReviewModal() {
  document.getElementById("review-modal").classList.remove("open");
  activeReviewProblemId = null;
}

async function handleQualitySubmit(quality) {
  if (!activeReviewProblemId) return;
  try {
    const result = await submitReview(activeReviewProblemId, quality);
    closeReviewModal();
    const days = result.interval_days;
    const msg = quality >= 3
      ? `Next review in ${days} day${days === 1 ? "" : "s"} 📅`
      : "Requeued for review soon 🔄";
    showToast(msg, quality >= 3 ? "success" : "info");
    await refreshReviewQueue();
  } catch (e) {
    showToast(`Error: ${e.message}`, "error");
  }
}
