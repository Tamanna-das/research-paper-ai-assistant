export default function DocumentList({ documents, onRemove }) {
  return (
    <div className="panel">
      <h3>Papers ({documents.length})</h3>
      {documents.length === 0 ? (
        <p className="muted">No papers yet.</p>
      ) : (
        <ul className="doc-list">
          {documents.map((d) => (
            <li key={d.document_id} className="doc-row">
              <div className="doc-info">
                <div className="doc-name" title={d.file_name}>
                  {d.file_name}
                </div>
                <div className="doc-meta">
                  {d.pages} pages · {d.chunks} chunks ·{' '}
                  {new Date(d.created_at).toLocaleString()}
                </div>
              </div>
              <button
                className="icon-btn danger"
                title="Remove paper and its index"
                onClick={() => {
                  if (window.confirm(`Remove "${d.file_name}" and its index?`)) {
                    onRemove(d.document_id);
                  }
                }}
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
