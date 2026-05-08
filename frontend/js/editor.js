// CodeMirror 6 editor module
import { EditorView, basicSetup } from "codemirror";
import { EditorState } from "@codemirror/state";
import { python } from "@codemirror/lang-python";
import { javascript } from "@codemirror/lang-javascript";
import { oneDark } from "@codemirror/theme-one-dark";

let view = null;
let currentLang = "python";

const STARTERS = {
  python: `def solution():
    # Write your solution here
    pass
`,
  javascript: `/**
 * @param {number[]} nums
 * @return {number}
 */
var solution = function(nums) {
    // Write your solution here
};
`,
  java: `class Solution {
    public int solution() {
        // Write your solution here
        return 0;
    }
}
`,
  cpp: `class Solution {
public:
    int solution() {
        // Write your solution here
        return 0;
    }
};
`,
};

function getLangExtension(lang) {
  if (lang === "python") return python();
  if (lang === "javascript") return javascript({ jsx: false });
  // Java / C++ — fall back to JS highlighting (close enough for syntax)
  return javascript({ jsx: false });
}

function makeState(code, lang) {
  return EditorState.create({
    doc: code,
    extensions: [
      basicSetup,
      getLangExtension(lang),
      oneDark,
      EditorView.lineWrapping,
      EditorView.theme({
        "&": { height: "100%", background: "#0d1117" },
        ".cm-scroller": { overflow: "auto", height: "100%" },
        ".cm-content": { paddingBottom: "40px" },
        ".cm-focused": { outline: "none" },
        ".cm-gutters": { background: "#0d1117", borderRight: "1px solid #30363d" },
      }),
    ],
  });
}

export function initEditor(container) {
  view = new EditorView({
    state: makeState(STARTERS.python, "python"),
    parent: container,
  });
  // expose for non-module access (chat.js needs it)
  window.__editor = { getCode, setCode };
}

export function getCode() {
  return view?.state.doc.toString() ?? "";
}

export function setCode(code) {
  if (!view) return;
  view.dispatch({
    changes: { from: 0, to: view.state.doc.length, insert: code },
  });
}

export function setLanguage(lang) {
  if (!view) return;
  currentLang = lang;
  const existing = view.state.doc.toString();
  // Only reset to starter if still showing a starter (not user code)
  const isStarter = Object.values(STARTERS).some(s => existing.trim() === s.trim());
  const newCode = isStarter ? (STARTERS[lang] ?? STARTERS.python) : existing;
  view.setState(makeState(newCode, lang));
}

export function setTemplate(templateCode, lang) {
  currentLang = lang ?? currentLang;
  view.setState(makeState(templateCode || STARTERS[currentLang] || STARTERS.python, currentLang));
}

export function getCurrentLang() {
  return currentLang;
}
