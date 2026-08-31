import { useCallback, useEffect, useState } from 'react';
import { api } from './api';
import UploadPanel from './components/UploadPanel';
import DocumentList from './components/DocumentList';
import SessionList from './components/SessionList';
import ChatPanel from './components/ChatPanel';

export default function App() {
  const [health, setHealth] = useState(null);
  const [healthError, setHealthError] = useState(null);
  const [documents, setDocuments] = useState([]);
  const [sessions, setSessions] = useState([]);
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [pending, setPending] = useState(false);

  const refreshDocuments = useCallback(async () => {
    try {
      setDocuments(await api.documents());
    } catch {
      /* keep stale list on transient errors */
    }
  }, []);

  const refreshSessions = useCallback(async () => {
    try {
      setSessions(await api.sessions());
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        setHealth(await api.health());
      } catch (e) {
        setHealthError(e.message);
      }
      await refreshDocuments();
      await refreshSessions();
    })();
  }, [refreshDocuments, refreshSessions]);

  const newChat = useCallback(async () => {
    const s = await api.createSession();
    setSessionId(s.session_id);
    setMessages([]);
    refreshSessions();
  }, [refreshSessions]);

  const openSession = useCallback(async (id) => {
    try {
      const s = await api.getSession(id);
      setSessionId(id);
      setMessages(s.messages);
    } catch (e) {
      alert(e.message);
    }
  }, []);

  const removeSession = useCallback(
    async (id) => {
      try {
        await api.deleteSession(id);
      } catch {
        /* ignore */
      }
      if (id === sessionId) {
        setSessionId(null);
        setMessages([]);
      }
      refreshSessions();
    },
    [sessionId, refreshSessions],
  );

  const sendQuestion = useCallback(
    async (text) => {
      let sid = sessionId;
      if (!sid) {
        try {
          const s = await api.createSession();
          sid = s.session_id;
          setSessionId(sid);
        } catch {
          /* answer without persistence */
        }
      }
      setMessages((m) => [...m, { role: 'user', content: text }]);
      setPending(true);
      try {
        const res = await api.query(text, sid);
        setMessages((m) => [
          ...m,
          {
            role: 'assistant',
            content: res.answer,
            sources: res.sources,
            cited: res.cited_indices,
            grounded: res.grounded,
          },
        ]);
      } catch (e) {
        setMessages((m) => [
          ...m,
          { role: 'assistant', content: e.message, error: true, sources: [] },
        ]);
      } finally {
        setPending(false);
        if (sid) refreshSessions();
      }
    },
    [sessionId, refreshSessions],
  );

  const removeDocument = useCallback(
    async (id) => {
      try {
        await api.deleteDocument(id);
      } catch (e) {
        alert(e.message);
      }
      refreshDocuments();
    },
    [refreshDocuments],
  );

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <span className="brand-title">Research Paper AI Assistant</span>
          <span className="brand-sub">RAG · FastAPI · FAISS · LLM API</span>
        </div>
        {health && (
          <div className="status-chips">
            <span className="chip">
              {health.index.documents} papers · {health.index.chunks} chunks
            </span>
            <span className="chip">{health.llm_model}</span>
            <span className={`chip ${health.api_key_configured ? 'ok' : 'warn'}`}>
              {health.api_key_configured
                ? 'API key configured'
                : 'No API key — set OPENAI_API_KEY in .env'}
            </span>
          </div>
        )}
      </header>

      {healthError && (
        <div className="banner error">
          Backend unreachable: {healthError} — start it with{' '}
          <code>uvicorn app.main:app --port 8000</code> from the <code>backend/</code>{' '}
          directory.
        </div>
      )}

      <main className="layout">
        <aside className="sidebar">
          <UploadPanel onUploaded={refreshDocuments} disabled={Boolean(healthError)} />
          <DocumentList documents={documents} onRemove={removeDocument} />
          <SessionList
            sessions={sessions}
            activeId={sessionId}
            onOpen={openSession}
            onDelete={removeSession}
          />
        </aside>
        <section className="chat">
          <ChatPanel
            messages={messages}
            pending={pending}
            onSend={sendQuestion}
            onNewChat={newChat}
            disabled={Boolean(healthError) || documents.length === 0}
            emptyHint={
              documents.length === 0
                ? 'Upload a research paper (PDF) to start asking questions.'
                : 'Ask a question about your uploaded papers.'
            }
          />
        </section>
      </main>
    </div>
  );
}
