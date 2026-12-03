/**
 * SRE RAG Agent — Web Terminal ESM Enhancement (v4.1)
 * Adds localStorage command history (ArrowUp / ArrowDown) and Tab autocomplete
 * in capture phase before dashboard.js clears #terminal-input on Enter.
 */

const HISTORY_STORAGE_KEY = 'sre_terminal_history_v41';
const MAX_HISTORY_ITEMS = 50;
const AUTOCOMPLETE_COMMANDS = [
  'kubectl get pods',
  'kubectl describe pod ',
  'kubectl logs ',
  'kubectl top pods',
  'kubectl rollout undo ',
  'helm list',
  'helm rollback ',
  'argocd app list',
  'argocd app get ',
  'argocd app rollback ',
  'argocd app sync ',
  'clear',
  'help',
];

function loadHistory() {
  try {
    const raw = window.localStorage.getItem(HISTORY_STORAGE_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return Array.isArray(parsed) ? parsed.filter((item) => typeof item === 'string') : [];
  } catch {
    return [];
  }
}

function saveHistory(history) {
  try {
    window.localStorage.setItem(
      HISTORY_STORAGE_KEY,
      JSON.stringify(history.slice(-MAX_HISTORY_ITEMS))
    );
  } catch {
    // Ignore storage quota / private mode failures
  }
}

export function initTerminal() {
  const inputEl = document.getElementById('terminal-input');
  if (!inputEl) {
    console.log('[Terminal Module] Initialized (headless)');
    return;
  }

  let history = loadHistory();
  let cursor = history.length;

  inputEl.addEventListener(
    'keydown',
    (e) => {
      if (e.key === 'Enter') {
        const cmd = inputEl.value.trim();
        if (cmd) {
          if (history[history.length - 1] !== cmd) {
            history.push(cmd);
            if (history.length > MAX_HISTORY_ITEMS) {
              history = history.slice(-MAX_HISTORY_ITEMS);
            }
            saveHistory(history);
          }
          cursor = history.length;
        }
        return;
      }

      if (e.key === 'ArrowUp') {
        if (!history.length) return;
        e.preventDefault();
        cursor = Math.max(0, cursor - 1);
        inputEl.value = history[cursor] || '';
        return;
      }

      if (e.key === 'ArrowDown') {
        if (!history.length) return;
        e.preventDefault();
        cursor = Math.min(history.length, cursor + 1);
        inputEl.value = cursor < history.length ? history[cursor] : '';
        return;
      }

      if (e.key === 'Tab') {
        const current = inputEl.value;
        if (!current) return;
        const match = AUTOCOMPLETE_COMMANDS.find((candidate) => candidate.startsWith(current));
        if (match) {
          e.preventDefault();
          inputEl.value = match;
        }
      }
    },
    true
  );

  console.log('[Terminal Module] Initialized v4.1 (history + Tab autocomplete)');
}
