/* ═══════════════════════════════════════════════════════════
   API Client — All backend communication in one place
   ═══════════════════════════════════════════════════════════ */

const BASE = '';  // Proxied via Vite in dev

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options,
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `HTTP ${res.status}`);
  }

  return res.json();
}

export const api = {
  // Health & status
  health: () => request('/health'),
  providers: () => request('/api/providers'),

  // Tasks
  submitTask: (task, url, outputFormat = 'json') =>
    request('/api/tasks', {
      method: 'POST',
      body: JSON.stringify({ task, url, output_format: outputFormat }),
    }),

  getTask: (taskId) => request(`/api/tasks/${taskId}`),
  getResults: (taskId) => request(`/api/results/${taskId}`),
  listTasks: () => request('/api/tasks'),
};

export default api;
