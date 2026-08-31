/**
 * Minimal fetch wrapper around the FastAPI backend.
 * The dev server proxies /api -> http://localhost:8000 (see vite.config.js),
 * so no absolute URLs are needed.
 */
const API_BASE = '/api';

async function request(path, options = {}) {
  let res;
  try {
    res = await fetch(API_BASE + path, options);
  } catch {
    throw new Error(
      'Cannot reach the backend. Is the FastAPI server running on port 8000?',
    );
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      if (typeof body.detail === 'string') detail = body.detail;
      else if (body.detail) detail = JSON.stringify(body.detail);
    } catch {
      /* non-JSON error body; keep statusText */
    }
    throw new Error(detail);
  }
  if (res.status === 204) return null;
  return res.json();
}

export const api = {
  health: () => request('/health'),

  documents: () => request('/documents'),
  upload: (file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('/documents/upload', { method: 'POST', body: fd });
  },
  deleteDocument: (id) => request(`/documents/${id}`, { method: 'DELETE' }),

  query: (question, sessionId) =>
    request('/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, session_id: sessionId ?? undefined }),
    }),

  sessions: () => request('/sessions'),
  createSession: () => request('/sessions', { method: 'POST' }),
  getSession: (id) => request(`/sessions/${id}`),
  deleteSession: (id) => request(`/sessions/${id}`, { method: 'DELETE' }),
};
