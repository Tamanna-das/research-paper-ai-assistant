/**
 * Citation chips. Chips whose index the LLM explicitly cited are highlighted;
 * the rest are shown as "retrieved but not cited" context.
 */
export default function Sources({ sources, cited = [], grounded = true }) {
  if (!sources?.length) return null;
  const highlight = new Set(cited);
  return (
    <div className="sources">
      <span className="sources-label">Sources</span>
      <div className="chips">
        {sources.map((s) => (
          <span
            key={s.index}
            className={`chip chip-source ${highlight.has(s.index) ? 'cited' : ''}`}
            title={s.text_snippet}
          >
            [{s.index}] {s.file_name} · p. {s.page} · {s.score.toFixed(2)}
          </span>
        ))}
      </div>
    </div>
  );
}
