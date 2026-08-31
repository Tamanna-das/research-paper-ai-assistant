import { useRef, useState } from 'react';
import { api } from '../api';

const MAX_BYTES = 10 * 1024 * 1024;

export default function UploadPanel({ onUploaded, disabled }) {
  const [file, setFile] = useState(null);
  const [dragOver, setDragOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);
  const inputRef = useRef(null);

  const chooseFile = (f) => {
    setError(null);
    setSuccess(null);
    if (!f) return;
    if (!f.name.toLowerCase().endsWith('.pdf')) {
      setError('Please choose a PDF file.');
      return;
    }
    if (f.size > MAX_BYTES) {
      setError('File is larger than 10 MB.');
      return;
    }
    setFile(f);
  };

  const submit = async () => {
    if (!file || uploading) return;
    setUploading(true);
    setError(null);
    setSuccess(null);
    try {
      const doc = await api.upload(file);
      setSuccess(
        `"${doc.file_name}" is ready — ${doc.pages} pages, ${doc.chunks} chunks indexed.`,
      );
      setFile(null);
      if (inputRef.current) inputRef.current.value = '';
      if (onUploaded) onUploaded();
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="panel">
      <h3>Upload a paper</h3>
      <div
        className={`dropzone ${dragOver ? 'dragover' : ''}`}
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setDragOver(false);
          chooseFile(e.dataTransfer.files?.[0]);
        }}
        onClick={() => {
          if (!disabled) inputRef.current?.click();
        }}
      >
        {file ? (
          <span className="dropzone-file">{file.name}</span>
        ) : (
          <span>Drop a PDF here or click to browse</span>
        )}
        <input
          ref={inputRef}
          type="file"
          accept="application/pdf,.pdf"
          hidden
          onChange={(e) => chooseFile(e.target.files?.[0])}
        />
      </div>
      <div className="upload-actions">
        <button className="btn" onClick={submit} disabled={!file || uploading || disabled}>
          {uploading ? 'Processing…' : 'Upload & index'}
        </button>
        {uploading && <span className="spinner" aria-label="processing" />}
      </div>
      {error && <p className="inline-error">{error}</p>}
      {success && <p className="inline-success">{success}</p>}
      <p className="muted small">
        .pdf only · max 10 MB · scanned (image-only) PDFs are not supported.
      </p>
    </div>
  );
}
