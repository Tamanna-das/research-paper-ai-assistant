import { useEffect, useRef, useState } from 'react';
import Sources from './Sources';

export default function ChatPanel({
  messages,
  pending,
  onSend,
  onNewChat,
  disabled,
  emptyHint,
}) {
  const [text, setText] = useState('');
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, pending]);

  const submit = () => {
    const t = text.trim();
    if (!t || pending || disabled) return;
    onSend(t);
    setText('');
  };

  return (
    <div className="chatpanel">
      <div className="chat-header">
        <span>Ask your papers</span>
        <button className="btn-ghost" onClick={onNewChat}>
          New chat
        </button>
      </div>

      <div className="chat-scroll">
        {messages.length === 0 && !pending && (
          <div className="chat-empty">{emptyHint || 'Ask a question about your papers.'}</div>
        )}

        {messages.map((m, i) => (
          <div key={i} className={`msg ${m.role} ${m.error ? 'error' : ''}`}>
            <div className="msg-role">{m.role === 'user' ? 'You' : 'Assistant'}</div>
            <div className="msg-content">{m.content}</div>
            {m.role === 'assistant' && !m.error && m.sources?.length > 0 && (
              <Sources sources={m.sources} cited={m.cited} grounded={m.grounded} />
            )}
            {m.role === 'assistant' && !m.error && m.grounded === false && (
              <div className="msg-note">
                No relevant passage was found, so the model was not asked to answer.
              </div>
            )}
          </div>
        ))}

        {pending && (
          <div className="msg assistant">
            <div className="msg-role">Assistant</div>
            <div className="typing">
              <span />
              <span />
              <span />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input">
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submit()}
          placeholder={
            disabled ? 'Upload a paper first' : 'Ask a question… (Enter to send)'
          }
          disabled={disabled || pending}
        />
        <button className="btn" onClick={submit} disabled={disabled || pending || !text.trim()}>
          Send
        </button>
      </div>
    </div>
  );
}
