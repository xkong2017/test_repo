// D3.js visualizations for data structures and algorithms
// Requires d3 loaded globally via CDN

const COLORS = {
  cell: "#21262d",
  cellStroke: "#444c56",
  highlight: "#1f3044",
  highlightStroke: "#58a6ff",
  pointer: { left: "#58a6ff", right: "#f85149", slow: "#3fb950", fast: "#d29922", current: "#b48eff" },
  visited: "#2d3748",
  node: "#21262d",
  nodeStroke: "#444c56",
  nodeHighlight: "#1f3044",
  edge: "#444c56",
  edgeHighlight: "#58a6ff",
  text: "#e6edf3",
  textMuted: "#8b949e",
};

let currentSteps = [];
let currentStep = 0;

// ── Public API ────────────────────────────────────────────────────────────────

export function getStepCount() { return currentSteps.length; }
export function getCurrentStep() { return currentStep; }

export function loadSteps(steps) {
  currentSteps = steps;
  currentStep = 0;
  renderStep();
  updateStepLabel();
}

export function stepForward() {
  if (currentStep < currentSteps.length - 1) {
    currentStep++;
    renderStep();
    updateStepLabel();
  }
}

export function stepBack() {
  if (currentStep > 0) {
    currentStep--;
    renderStep();
    updateStepLabel();
  }
}

export function renderFromInput(type, inputText) {
  try {
    const data = parseInput(type, inputText);
    const step = buildInitialStep(type, data);
    loadSteps([step]);
  } catch (e) {
    showError(e.message);
  }
}

// ── Rendering dispatcher ──────────────────────────────────────────────────────

function renderStep() {
  if (!currentSteps.length) return;
  const step = currentSteps[currentStep];
  const descEl = document.getElementById("viz-description");
  if (descEl) descEl.textContent = step.desc || "";

  const canvas = document.getElementById("viz-canvas");
  canvas.innerHTML = "";

  const type = step.type || "array";
  const w = canvas.clientWidth || 700;
  const h = Math.max(canvas.clientHeight || 350, 300);

  if (type === "array") renderArray(canvas, step, w, h);
  else if (type === "tree") renderTree(canvas, step, w, h);
  else if (type === "graph") renderGraph(canvas, step, w, h);
  else if (type === "linkedlist") renderLinkedList(canvas, step, w, h);
  else if (type === "stack") renderStack(canvas, step, w, h);
  else if (type === "matrix") renderMatrix(canvas, step, w, h);
}

function updateStepLabel() {
  const el = document.getElementById("viz-step-info");
  if (el) el.textContent = `Step ${currentStep + 1}/${currentSteps.length}`;
}

function svg(container, w, h) {
  return d3.select(container).append("svg")
    .attr("width", w).attr("height", h)
    .attr("viewBox", `0 0 ${w} ${h}`)
    .style("font-family", "JetBrains Mono, Consolas, monospace");
}

// ── Array Visualization ───────────────────────────────────────────────────────

function renderArray(container, step, w, h) {
  const arr = step.array || step.data || [];
  const pointers = step.pointers || {};   // { left: 0, right: 4, slow: 1, ... }
  const highlighted = new Set(step.highlight || []);

  const cellW = Math.min(60, Math.floor((w - 80) / Math.max(arr.length, 1)));
  const cellH = 44;
  const totalW = arr.length * cellW;
  const startX = Math.max(20, (w - totalW) / 2);
  const cellY = 80;

  const s = svg(container, w, h);
  const g = s.append("g");

  // Draw cells
  arr.forEach((val, i) => {
    const x = startX + i * cellW;
    const isHighlighted = highlighted.has(i);

    g.append("rect")
      .attr("x", x + 2).attr("y", cellY)
      .attr("width", cellW - 4).attr("height", cellH)
      .attr("rx", 4)
      .attr("fill", isHighlighted ? COLORS.highlight : COLORS.cell)
      .attr("stroke", isHighlighted ? COLORS.highlightStroke : COLORS.cellStroke)
      .attr("stroke-width", isHighlighted ? 2 : 1);

    g.append("text")
      .attr("x", x + cellW / 2).attr("y", cellY + cellH / 2 + 5)
      .attr("text-anchor", "middle")
      .attr("fill", COLORS.text)
      .attr("font-size", 13)
      .text(val);

    // Index label
    g.append("text")
      .attr("x", x + cellW / 2).attr("y", cellY + cellH + 16)
      .attr("text-anchor", "middle")
      .attr("fill", COLORS.textMuted)
      .attr("font-size", 10)
      .text(i);
  });

  // Draw pointers
  const pointerEntries = Object.entries(pointers);
  pointerEntries.forEach(([name, idx]) => {
    if (idx < 0 || idx >= arr.length) return;
    const color = COLORS.pointer[name] || "#b48eff";
    const x = startX + idx * cellW + cellW / 2;
    const py = cellY - 10;

    // Arrow
    g.append("polygon")
      .attr("points", `${x - 7},${py} ${x + 7},${py} ${x},${py + 10}`)
      .attr("fill", color);

    // Label
    g.append("text")
      .attr("x", x).attr("y", py - 4)
      .attr("text-anchor", "middle")
      .attr("fill", color)
      .attr("font-size", 11)
      .attr("font-weight", "600")
      .text(name);
  });

  // Window highlight (for sliding window)
  if (step.window) {
    const { start, end } = step.window;
    const wx = startX + start * cellW + 2;
    const ww = (end - start + 1) * cellW - 4;
    s.insert("rect", ":first-child")
      .attr("x", wx).attr("y", cellY - 4)
      .attr("width", ww).attr("height", cellH + 8)
      .attr("rx", 6)
      .attr("fill", "none")
      .attr("stroke", "#d29922")
      .attr("stroke-width", 2)
      .attr("stroke-dasharray", "6 3");
  }

  // Comparison annotation
  if (step.comparison) {
    s.append("text")
      .attr("x", w / 2).attr("y", cellY + cellH + 36)
      .attr("text-anchor", "middle")
      .attr("fill", "#d29922")
      .attr("font-size", 12)
      .text(step.comparison);
  }
}

// ── Binary Tree Visualization ─────────────────────────────────────────────────

function renderTree(container, step, w, h) {
  const root = step.root;
  if (!root) { showError("No tree data"); return; }

  const highlightVals = new Set(step.highlight_vals || []);
  const s = svg(container, w, h);

  function buildHierarchy(node) {
    if (!node) return null;
    return {
      data: node,
      children: [buildHierarchy(node.left), buildHierarchy(node.right)].filter(Boolean),
    };
  }

  const hierarchyRoot = d3.hierarchy(buildHierarchy(root));
  const treeLayout = d3.tree().size([w - 80, h - 100]);
  treeLayout(hierarchyRoot);

  const g = s.append("g").attr("transform", "translate(40, 40)");

  // Links
  g.selectAll("path.link")
    .data(hierarchyRoot.links())
    .enter().append("path")
    .attr("class", "link")
    .attr("d", d3.linkVertical().x(d => d.x).y(d => d.y))
    .attr("fill", "none")
    .attr("stroke", COLORS.edge)
    .attr("stroke-width", 1.5);

  // Nodes
  const nodeG = g.selectAll("g.node")
    .data(hierarchyRoot.descendants())
    .enter().append("g")
    .attr("class", "node")
    .attr("transform", d => `translate(${d.x},${d.y})`);

  const isHL = d => highlightVals.has(d.data.data?.val);

  nodeG.append("circle")
    .attr("r", 22)
    .attr("fill", d => isHL(d) ? COLORS.highlight : COLORS.node)
    .attr("stroke", d => isHL(d) ? COLORS.highlightStroke : COLORS.nodeStroke)
    .attr("stroke-width", d => isHL(d) ? 2 : 1);

  nodeG.append("text")
    .attr("text-anchor", "middle").attr("dy", "0.35em")
    .attr("fill", COLORS.text).attr("font-size", 13)
    .text(d => d.data.data?.val ?? "");
}

// ── Graph Visualization ───────────────────────────────────────────────────────

function renderGraph(container, step, w, h) {
  const nodes = (step.nodes || []).map(n =>
    typeof n === "object" ? { ...n } : { id: n, label: String(n) }
  );
  const rawEdges = step.edges || [];
  const links = rawEdges.map(e =>
    Array.isArray(e) ? { source: e[0], target: e[1] } : { ...e }
  );
  const visited = new Set(step.visited || []);
  const inQueue = new Set(step.queue || []);
  const hlEdges = new Set((step.highlighted_edges || []).map(e => `${e[0]}-${e[1]}`));

  const s = svg(container, w, h);

  const sim = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(links).id(d => d.id).distance(80))
    .force("charge", d3.forceManyBody().strength(-250))
    .force("center", d3.forceCenter(w / 2, h / 2))
    .force("collision", d3.forceCollide(35));

  const link = s.append("g")
    .selectAll("line").data(links).enter().append("line")
    .attr("stroke", d => hlEdges.has(`${d.source.id ?? d.source}-${d.target.id ?? d.target}`) ? COLORS.edgeHighlight : COLORS.edge)
    .attr("stroke-width", 2);

  const node = s.append("g")
    .selectAll("circle").data(nodes).enter().append("circle")
    .attr("r", 22)
    .attr("fill", d => visited.has(d.id) ? COLORS.visited : COLORS.node)
    .attr("stroke", d => inQueue.has(d.id) ? COLORS.pointer.fast : COLORS.nodeStroke)
    .attr("stroke-width", d => inQueue.has(d.id) ? 2.5 : 1.5);

  const label = s.append("g")
    .selectAll("text").data(nodes).enter().append("text")
    .attr("text-anchor", "middle").attr("dy", "0.35em")
    .attr("fill", COLORS.text).attr("font-size", 13)
    .attr("pointer-events", "none")
    .text(d => d.label ?? d.id);

  sim.on("tick", () => {
    link
      .attr("x1", d => d.source.x).attr("y1", d => d.source.y)
      .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
    node.attr("cx", d => d.x).attr("cy", d => d.y);
    label.attr("x", d => d.x).attr("y", d => d.y);
  });

  // Legend
  if (visited.size > 0 || inQueue.size > 0) {
    const legend = s.append("g").attr("transform", "translate(10, 10)");
    if (visited.size > 0) {
      legend.append("circle").attr("cx", 8).attr("cy", 8).attr("r", 6).attr("fill", COLORS.visited);
      legend.append("text").attr("x", 20).attr("y", 12).attr("fill", COLORS.textMuted).attr("font-size", 11).text("visited");
    }
    if (inQueue.size > 0) {
      legend.append("circle").attr("cx", 8).attr("cy", 26).attr("r", 6)
        .attr("fill", COLORS.node).attr("stroke", COLORS.pointer.fast).attr("stroke-width", 2);
      legend.append("text").attr("x", 20).attr("y", 30).attr("fill", COLORS.textMuted).attr("font-size", 11).text("in queue");
    }
  }
}

// ── Linked List Visualization ─────────────────────────────────────────────────

function renderLinkedList(container, step, w, h) {
  const nodes = step.nodes || [];
  const highlighted = new Set(step.highlight || []);
  const pointers = step.pointers || {};

  const nodeW = 60, nodeH = 40, arrowGap = 20;
  const spacing = nodeW + arrowGap;
  const totalW = nodes.length * spacing - arrowGap;
  const startX = Math.max(20, (w - totalW) / 2);
  const y = h / 2 - nodeH / 2;

  const s = svg(container, w, h);
  const g = s.append("g");

  nodes.forEach((val, i) => {
    const x = startX + i * spacing;
    const isHL = highlighted.has(i);

    // Node box
    g.append("rect")
      .attr("x", x).attr("y", y)
      .attr("width", nodeW).attr("height", nodeH).attr("rx", 4)
      .attr("fill", isHL ? COLORS.highlight : COLORS.cell)
      .attr("stroke", isHL ? COLORS.highlightStroke : COLORS.cellStroke)
      .attr("stroke-width", isHL ? 2 : 1);

    g.append("text")
      .attr("x", x + nodeW / 2 - 8).attr("y", y + nodeH / 2 + 5)
      .attr("text-anchor", "middle").attr("fill", COLORS.text).attr("font-size", 13)
      .text(val);

    // Next pointer divider
    g.append("line")
      .attr("x1", x + nodeW - 14).attr("y1", y + 4)
      .attr("x2", x + nodeW - 14).attr("y2", y + nodeH - 4)
      .attr("stroke", COLORS.cellStroke);

    // Arrow to next
    if (i < nodes.length - 1) {
      const ax = x + nodeW, ay = y + nodeH / 2;
      g.append("line")
        .attr("x1", ax).attr("y1", ay)
        .attr("x2", ax + arrowGap - 4).attr("y2", ay)
        .attr("stroke", COLORS.cellStroke).attr("stroke-width", 1.5)
        .attr("marker-end", "url(#arrow)");
    } else {
      g.append("text")
        .attr("x", x + nodeW + 6).attr("y", y + nodeH / 2 + 4)
        .attr("fill", COLORS.textMuted).attr("font-size", 11).text("null");
    }
  });

  // Arrow marker
  s.append("defs").append("marker")
    .attr("id", "arrow").attr("viewBox", "0 -5 10 10")
    .attr("refX", 8).attr("refY", 0)
    .attr("markerWidth", 6).attr("markerHeight", 6)
    .attr("orient", "auto")
    .append("path").attr("d", "M0,-5L10,0L0,5").attr("fill", COLORS.cellStroke);

  // Pointer labels
  Object.entries(pointers).forEach(([name, idx]) => {
    if (idx < 0 || idx >= nodes.length) return;
    const color = COLORS.pointer[name] || "#b48eff";
    const x = startX + idx * spacing + nodeW / 2;
    const py = y - 18;
    g.append("polygon")
      .attr("points", `${x - 6},${py} ${x + 6},${py} ${x},${py + 10}`)
      .attr("fill", color);
    g.append("text")
      .attr("x", x).attr("y", py - 4)
      .attr("text-anchor", "middle").attr("fill", color)
      .attr("font-size", 11).attr("font-weight", "600")
      .text(name);
  });
}

// ── Stack/Queue Visualization ─────────────────────────────────────────────────

function renderStack(container, step, w, h) {
  const items = step.items || [];
  const isQueue = step.viz_subtype === "queue";
  const highlighted = new Set(step.highlight || []);

  const cellH = 40, cellW = 140;
  const s = svg(container, w, h);

  if (isQueue) {
    // Horizontal queue
    const totalW = items.length * (cellW + 4);
    const startX = (w - totalW) / 2;
    const y = h / 2 - cellH / 2;

    items.forEach((val, i) => {
      const x = startX + i * (cellW + 4);
      s.append("rect")
        .attr("x", x).attr("y", y)
        .attr("width", cellW).attr("height", cellH).attr("rx", 4)
        .attr("fill", highlighted.has(i) ? COLORS.highlight : COLORS.cell)
        .attr("stroke", highlighted.has(i) ? COLORS.highlightStroke : COLORS.cellStroke);
      s.append("text")
        .attr("x", x + cellW / 2).attr("y", y + cellH / 2 + 5)
        .attr("text-anchor", "middle").attr("fill", COLORS.text).attr("font-size", 13)
        .text(val);
    });

    // Labels
    if (items.length) {
      s.append("text").attr("x", startX + cellW / 2).attr("y", y - 8)
        .attr("text-anchor", "middle").attr("fill", COLORS.pointer.left).attr("font-size", 11).text("front");
      const lastX = startX + (items.length - 1) * (cellW + 4) + cellW / 2;
      s.append("text").attr("x", lastX).attr("y", y - 8)
        .attr("text-anchor", "middle").attr("fill", COLORS.pointer.right).attr("font-size", 11).text("back");
    }
  } else {
    // Vertical stack
    const startY = 30;
    const stackX = (w - cellW) / 2;

    items.slice().reverse().forEach((val, ri) => {
      const i = items.length - 1 - ri;
      const y = startY + ri * (cellH + 4);
      s.append("rect")
        .attr("x", stackX).attr("y", y)
        .attr("width", cellW).attr("height", cellH).attr("rx", 4)
        .attr("fill", highlighted.has(i) ? COLORS.highlight : COLORS.cell)
        .attr("stroke", highlighted.has(i) ? COLORS.highlightStroke : COLORS.cellStroke);
      s.append("text")
        .attr("x", stackX + cellW / 2).attr("y", y + cellH / 2 + 5)
        .attr("text-anchor", "middle").attr("fill", COLORS.text).attr("font-size", 13)
        .text(val);

      if (ri === 0) {
        s.append("text").attr("x", stackX + cellW + 8).attr("y", y + cellH / 2 + 5)
          .attr("fill", COLORS.pointer.left).attr("font-size", 11).text("← top");
      }
    });
  }
}

// ── Matrix Visualization ──────────────────────────────────────────────────────

function renderMatrix(container, step, w, h) {
  const grid = step.grid || [];
  if (!grid.length) return;

  const rows = grid.length, cols = grid[0].length;
  const cellSize = Math.min(50, Math.floor(Math.min((w - 60) / cols, (h - 60) / rows)));
  const startX = (w - cols * cellSize) / 2;
  const startY = (h - rows * cellSize) / 2;

  const highlighted = new Set((step.highlight || []).map(([r, c]) => `${r},${c}`));

  const s = svg(container, w, h);
  const g = s.append("g");

  grid.forEach((row, r) => {
    row.forEach((val, c) => {
      const x = startX + c * cellSize;
      const y = startY + r * cellSize;
      const isHL = highlighted.has(`${r},${c}`);

      g.append("rect")
        .attr("x", x + 1).attr("y", y + 1)
        .attr("width", cellSize - 2).attr("height", cellSize - 2).attr("rx", 3)
        .attr("fill", isHL ? COLORS.highlight : val ? "#1a3a2a" : COLORS.cell)
        .attr("stroke", isHL ? COLORS.highlightStroke : COLORS.cellStroke)
        .attr("stroke-width", isHL ? 2 : 1);

      g.append("text")
        .attr("x", x + cellSize / 2).attr("y", y + cellSize / 2 + 5)
        .attr("text-anchor", "middle")
        .attr("fill", val ? COLORS.pointer.current : COLORS.textMuted)
        .attr("font-size", Math.max(10, cellSize / 4))
        .text(val);
    });
  });
}

// ── Input Parsing ─────────────────────────────────────────────────────────────

function parseInput(type, text) {
  const t = text.trim();
  if (type === "array") {
    const match = t.match(/\[([^\]]*)\]/);
    if (match) return match[1].split(",").map(s => s.trim()).filter(Boolean).map(Number);
    return t.split(/[\s,]+/).filter(Boolean).map(Number);
  }
  if (type === "tree") {
    // e.g. [1,2,3,null,4]
    const match = t.match(/\[([^\]]*)\]/);
    const vals = match
      ? match[1].split(",").map(s => s.trim() === "null" ? null : Number(s.trim()))
      : t.split(/[\s,]+/).map(s => s === "null" ? null : Number(s));
    return buildTreeFromArray(vals);
  }
  if (type === "graph") {
    // e.g. 0-1,1-2,2-3
    const edges = t.split(/[,\s]+/).map(e => e.split("-").map(Number)).filter(e => e.length === 2);
    const nodeSet = new Set(edges.flat());
    return { nodes: [...nodeSet].map(n => ({ id: n, label: String(n) })), edges };
  }
  if (type === "linkedlist") {
    const match = t.match(/\[([^\]]*)\]/);
    return match ? match[1].split(",").map(s => Number(s.trim())) : t.split(/[\s,]+/).map(Number);
  }
  if (type === "stack" || type === "queue") {
    const match = t.match(/\[([^\]]*)\]/);
    return match ? match[1].split(",").map(s => s.trim()) : t.split(/[\s,]+/);
  }
  if (type === "matrix") {
    // e.g. [[0,1],[1,0]]
    try { return JSON.parse(t); } catch { return [[0]]; }
  }
  return [];
}

function buildTreeFromArray(vals) {
  if (!vals.length || vals[0] === null) return null;
  const nodes = vals.map(v => v === null ? null : { val: v, left: null, right: null });
  for (let i = 0; i < nodes.length; i++) {
    if (!nodes[i]) continue;
    const l = 2 * i + 1, r = 2 * i + 2;
    if (l < nodes.length) nodes[i].left = nodes[l];
    if (r < nodes.length) nodes[i].right = nodes[r];
  }
  return nodes[0];
}

function buildInitialStep(type, data) {
  if (type === "array") return { type: "array", array: data, desc: `Array with ${data.length} elements` };
  if (type === "tree") return { type: "tree", root: data, desc: "Binary Tree" };
  if (type === "graph") return { type: "graph", ...data, desc: `Graph with ${data.nodes.length} nodes` };
  if (type === "linkedlist") return { type: "linkedlist", nodes: data, desc: `Linked list with ${data.length} nodes` };
  if (type === "stack") return { type: "stack", items: data, desc: "Stack (top at left)" };
  if (type === "queue") return { type: "stack", viz_subtype: "queue", items: data, desc: "Queue (front at left)" };
  if (type === "matrix") return { type: "matrix", grid: data, desc: `${data.length}×${data[0]?.length} matrix` };
  return { type: "array", array: [], desc: "Empty" };
}

function showError(msg) {
  const canvas = document.getElementById("viz-canvas");
  if (canvas) canvas.innerHTML = `<p style="color:#f85149;padding:20px">${msg}</p>`;
}

// ── Visualization step parser from LLM JSON output ───────────────────────────
export function tryParseVizSteps(text) {
  // Look for a JSON array in the LLM response
  const match = text.match(/```(?:json)?\s*(\[[\s\S]*?\])\s*```/);
  if (!match) return null;
  try {
    const steps = JSON.parse(match[1]);
    if (Array.isArray(steps) && steps.length) return steps;
  } catch { /* noop */ }
  return null;
}
