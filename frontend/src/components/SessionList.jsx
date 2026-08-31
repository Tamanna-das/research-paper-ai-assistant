export default function SessionList({ sessions, activeId, onOpen, onDelete }) {
  return (
    <div className="panel">
      <h3>Chat history</h3>
      {sessions.length === 0 ? (
        <p className="muted">No conversations yet.</p>
      ) : (
        <ul className="session-list">
          {sessions.map((s) => (
            <li
              key={s.session_id}
              className={`session-row ${s.session_id === activeId ? 'active' : ''}`}
            >
              <button
                className="session-btn"
                title={s.preview}
                onClick={() => onOpen(s.session_id)}
              >
                {s.preview || 'New conversation'}
              </button>
              <button
                className="icon-btn danger"
                title="Delete conversation"
                onClick={() => onDelete(s.session_id)}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
