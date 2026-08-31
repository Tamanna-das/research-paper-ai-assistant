# Research Paper AI Assistant

A full-stack **RAG (Retrieval-Augmented Generation)** application: upload research-paper PDFs, ask questions in natural language, and get answers **grounded in the paper with page-level citations**.

Built to demonstrate a complete, production-style GenAI engineering workflow: PDF ingestion → chunking → embeddings → vector search (FAISS) → grounded LLM prompting → cited answers, behind a typed REST API and a React UI.

---

## Overview

| | |
|---|---|
| **Frontend** | React 18 + Vite (plain CSS, native `fetch`) |
| **Backend** | Python 3.11+ / FastAPI (Pydantic validation, auto `/docs`) |
| **RAG pipeline** | pypdf → LangChain recursive chunking → OpenAI embeddings → FAISS |
| **LLM** | OpenAI API (`gpt-4o-mini`), temperature 0.2 |
| **State** | Built-in JSON store by default; **optional MongoDB** (chat history + document registry) |
| **Tests** | pytest API test suite — **runs with no API key and no network** |

## Problem Statement

Researchers read many papers, and specific questions ("What was the sample size?", "Which baseline did they compare against?") normally require manually re-scanning a PDF. A general-purpose LLM does not know your paper and will confidently hallucinate.

This application fixes that: it retrieves the actual passages from *your* PDF and forces the LLM to answer only from them — and it shows the page each claim comes from, so a human can verify any answer in seconds.

## Features

- PDF upload (drag & drop), with extension/size validation (`.pdf`, ≤ 10 MB)
- Honest error handling: corrupted PDFs, empty PDFs, and **scanned (image-only) PDFs** each get a clear, specific error (OCR is a documented limitation, not a silent failure)
- Per-page chunking (~900 chars, 100 overlap) with page metadata preserved for citations
- OpenAI `text-embedding-3-small` embeddings (1536-d) stored in an in-process **FAISS** index, persisted to disk
- Top-k semantic search with a **relevance threshold**: if nothing is relevant, the app *refuses to answer* instead of letting the model guess (primary anti-hallucination mechanism)
- Grounded system prompt with inline `[1] [2]` citation instructions and an untrusted-context (prompt-injection) guard
- Answers rendered with **source chips** (file · page · score); cited sources highlighted
- Chat sessions with persisted history (JSON by default, optional MongoDB); follow-up context is passed to the LLM
- Document list with delete (removes the document's chunks from the index)
- `/api/health`, auto-generated OpenAPI docs at `/docs`, typed request/response models
- pytest suite (23 tests) covering uploads, edge cases, retrieval ranking, grounded vs. refused answers, LLM failure mapping, and session persistence

## Architecture

```mermaid
flowchart TD
  U([Researcher]) --> FE[React + Vite UI]
  FE -->|POST /api/documents/upload (multipart)| API[FastAPI backend]
  FE -->|POST /api/query (JSON)| API
  API --> ING[Ingestion: pypdf extraction → cleaning → chunking with page metadata]
  ING --> EMB[OpenAI embeddings — 1536-d vectors]
  EMB --> FAISS[(FAISS index + chunk metadata, persisted to disk)]
  API --> QEMB[Embed question — same model]
  QEMB --> FAISS
  FAISS --> RET[Top-k cosine search + relevance threshold]
  RET --> PROMPT[Prompt builder: system rules + numbered context + question]
  PROMPT --> LLM[LLM API (gpt-4o-mini, temp 0.2)]
  LLM --> RESP[Answer + [1] citations → sources: file + page]
  RESP --> FE
  API -. optional .-> MONGO[(MongoDB: document registry, sessions, messages)]
```

[SVG version](docs/architecture.svg) · [Original blueprint](docs/00-project-blueprint.md)

**Layering (backend):** `app/api/` (HTTP only) → `app/services/` (RAG orchestration) → `app/rag/` (swap-able components: extractor, cleaner, chunker, embedder, vector store, prompt builder, LLM client) + `app/storage/` (JSON or MongoDB state). Swapping FAISS → Chroma/Pinecone or OpenAI → another provider touches a single file.

## Tech Stack — and Why

| Layer | Choice | Why |
|---|---|---|
| Frontend | React 18 + Vite | Vite is the modern scaffold (CRA is deprecated); no CSS framework keeps focus on the AI engineering |
| HTTP client | Native `fetch` | No extra dependency for a same-origin app (Vite dev proxy handles CORS) |
| Backend | FastAPI | Async, Pydantic validation, auto-generated `/docs`; the entire AI ecosystem is Python |
| PDF | pypdf | Pure Python, zero system deps, **per-page** extraction (required for page citations) |
| Chunking | LangChain `RecursiveCharacterTextSplitter` | Industry standard; splits on paragraph → sentence → word boundaries |
| Embeddings | OpenAI `text-embedding-3-small` | ~$0.02/1M tokens — a 30-page paper costs a fraction of a cent; same model embeds docs and questions |
| LLM | OpenAI `gpt-4o-mini` | ~$0.001/question; strong enough for grounded single-paper QA; low temperature for determinism |
| Vector DB | FAISS (`faiss-cpu`) | In-process, zero infrastructure, fast. Driven directly (not via a wrapper) so index internals are visible: `IndexFlatIP` over L2-normalized vectors ⇒ inner product = cosine similarity |
| App state | JSON (default) / MongoDB (optional) | Owns application state (doc registry, chat sessions) — deliberately separate from FAISS, which owns vectors + chunk text |
| Testing | pytest + FastAPI TestClient | API-level tests with deterministic fakes; no key, no network needed |

## RAG Pipeline

1. **Extract** — pypdf reads the PDF page by page (page numbers preserved).
2. **Clean** — normalize ligatures, soft hyphens, hyphenated line breaks, whitespace.
3. **Chunk** — per-page recursive splitting (~900 chars, 100 overlap). Every chunk carries `{doc_id, file_name, page, chunk_index}`.
4. **Embed** — OpenAI `text-embedding-3-small` → 1536-d vectors (batched, 64/request).
5. **Index** — L2-normalize → add to FAISS `IndexFlatIP`; index + metadata persisted to `data/index/`.
6. **Retrieve** — embed the question (same model), top-k cosine search (fetches 3×k candidates), drop chunks below `SIMILARITY_THRESHOLD`, keep top-k.
7. **Ground** — if nothing survives the threshold → return a refusal **without calling the LLM**. Otherwise build the prompt: system rules + numbered context blocks + (recent turns for follow-ups) + question.
8. **Generate** — `gpt-4o-mini`, temp 0.2; the model must cite `[1]…[k]`.
9. **Trace** — parse `[n]` markers, map them through chunk metadata to `file_name + page`, return as `sources[]`.

## System Workflow (one question, end to end)

```
1. User types "How many participants were in the study?"
2. React POSTs /api/query {question, session_id}
3. Backend embeds the question                      (1 API call, ~300-800 ms)
4. FAISS top-k cosine search                        (local, low single-digit ms)
5. Threshold filter → 4 relevant chunks w/ metadata (local, μs)
6. Prompt built: system rules + [1]…[4] context + question
7. LLM call, temp 0.2                               (1 API call, ~1-3 s)
8. "[1]" in answer → mapped to (paper.pdf, page 3)
9. JSON returned: {answer, grounded, sources[], cited_indices, model}
10. React renders answer + source chips; turn is appended to the session
```

## Project Structure

```
research-paper-ai-assistant/
├── assets/
│   └── sample_paper.pdf          # Fictional demo paper (try the app in 60 seconds)
├── backend/
│   ├── app/
│   │   ├── api/routes.py         # HTTP endpoints (thin: parse/validate only)
│   │   ├── config.py             # Settings from env (.env)
│   │   ├── errors.py             # Typed errors → HTTP status codes
│   │   ├── main.py               # App factory, CORS, exception handlers
│   │   ├── rag/                  # extractor, cleaner, chunker, embedder,
│   │   │                         # vector_store (FAISS), prompt_builder, llm_client
│   │   ├── schemas.py            # Pydantic request/response models
│   │   ├── services/rag_service.py  # Ingestion + query orchestration
│   │   └── storage/              # state_store (ABC) + json_store + mongo_store
│   └── tests/
│       ├── conftest.py            # Fakes: deterministic embedder + canned LLM
│       ├── fixtures/              # Generated PDFs (valid/empty/corrupted/2nd paper)
│       ├── test_health.py
│       ├── test_upload.py         # Valid, wrong type, empty, oversized, scanned,
│       │                          # corrupted, no-key (503), delete, multi-doc
│       ├── test_retrieval.py      # Ranking, cross-document search, metadata
│       └── test_query.py          # Grounded answer, refusal, 502 mapping, history
├── data/                           # Runtime data (gitignored): uploads/, index/, state/
├── docs/
│   ├── 00-project-blueprint.md
│   ├── architecture.svg
│   └── INTERVIEW_NOTES.md         # How to explain every component in an interview
├── frontend/
│   ├── src/
│   │   ├── App.jsx                # State + layout
│   │   ├── api.js                 # fetch wrapper
│   │   ├── components/            # UploadPanel, DocumentList, SessionList, ChatPanel, Sources
│   │   └── styles.css
│   └── vite.config.js             # Dev proxy /api → :8000
├── scripts/generate_fixtures.py    # Regenerates all test PDFs (fpdf2)
├── .env.example
├── .gitignore
├── LICENSE
├── Makefile
└── requirements.txt
```

## Installation

Requires **Python 3.11+** and **Node 18+**.

```bash
git clone <your-repo-url> research-paper-ai-assistant
cd research-paper-ai-assistant

# Backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Frontend
cd frontend && npm install && cd ..

# Configure secrets
cp .env.example .env      # then set OPENAI_API_KEY
```

Or simply: `make install` (sets up both).

## Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | — | **Required** for upload/query (health and docs work without it) |
| `LLM_MODEL` | `gpt-4o-mini` | Chat model |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model (changing it requires re-indexing) |
| `LLM_TEMPERATURE` | `0.2` | Low = deterministic, faithful to context |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `900` / `100` | Chunking in characters |
| `TOP_K` | `4` | Chunks sent to the LLM |
| `SIMILARITY_THRESHOLD` | `0.15` | Cosine score below which a chunk is dropped; if all are below, the app refuses |
| `MAX_UPLOAD_MB` | `10` | Upload size limit |
| `MONGODB_URI` | (unset) | Set to use MongoDB for state; unset → built-in JSON store |
| `MONGODB_NAME` | `rag_assistant` | MongoDB database name |
| `ALLOWED_ORIGINS` | localhost:5173 | CORS origins, comma-separated |
| `DATA_DIR` | `data/` | Where uploads, index, and state are stored |

**Never commit `.env`** — it is gitignored.

## Running Locally

```bash
# Terminal 1 — API on :8000 (docs at /docs)
cd backend && ../.venv/bin/uvicorn app.main:app --reload --port 8000

# Terminal 2 — UI on :5173
cd frontend && npm run dev
```

Open http://localhost:5173, upload `assets/sample_paper.pdf` (or any paper), and ask e.g. *"How many participants were in the study and what was their age range?"* — the answer cites the exact page.

**Run the tests** (no API key needed):

```bash
cd backend && ../.venv/bin/python -m pytest tests -v
```

## API Endpoints

| Method | Path | Purpose | Success | Errors |
|---|---|---|---|---|
| GET | `/api/health` | Liveness + index/stats | 200 | — |
| POST | `/api/documents/upload` | Upload + index a PDF (multipart, field `file`) | 201 document | 400 not-PDF/empty · 413 too large · 422 corrupted/scanned · 502 API failure · 503 no key |
| GET | `/api/documents` | List documents | 200 list | — |
| DELETE | `/api/documents/{id}` | Remove document + its chunks | 204 | 404 |
| POST | `/api/query` | `{question, session_id?}` → grounded answer | 200 | 400 no docs · 422 validation · 502 LLM failure · 503 no key |
| GET | `/api/sessions` | List chat sessions | 200 list | — |
| POST | `/api/sessions` | Create session | 201 `{session_id}` | — |
| GET | `/api/sessions/{id}` | Session with messages | 200 | 404 |
| DELETE | `/api/sessions/{id}` | Delete session | 204 | 404 |

Interactive OpenAPI UI: `http://localhost:8000/docs`.

### Example (curl)

```bash
curl -F "file=@assets/sample_paper.pdf" http://localhost:8000/api/documents/upload
# → 201 {"document_id":"a1b2c3…","file_name":"sample_paper.pdf","pages":6,"chunks":8,…}

curl -X POST http://localhost:8000/api/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many participants were in the study?"}'
# → {"answer":"… [1]", "grounded": true,
#    "sources":[{"index":1,"file_name":"sample_paper.pdf","page":3,…}],
#    "cited_indices":[1], "model":"gpt-4o-mini"}
```

## Example Usage

> **Q:** What was the primary endpoint of the melatonin trial?
>
> **A:** The primary endpoint was change in actigraphy-measured sleep onset latency. [1]
>
> **Sources:** `[1] sample_paper.pdf · p. 3 · 0.42` · `[2] sample_paper.pdf · p. 4 · 0.38`

## Screenshots

Add screenshots here after your first local run (browser at `http://localhost:5173`):

1. `docs/screenshots/upload.png` — sidebar with a paper indexed
2. `docs/screenshots/chat.png` — a grounded answer with source chips

(No placeholder images are committed — screenshots must show the real UI.)

## Performance / Evaluation

**Measured in this repository's test environment (2026-08, Linux, single core):**

| Operation | Result |
|---|---|
| FAISS index, 20,000 × 1536-d vectors | built in ~88 ms |
| FAISS top-10 search (same index) | **~12 ms average**, ~32 ms p95 |
| Sample paper (6 pages, 8 chunks): extract + clean + chunk | ~16 ms (local pipeline only) |

So the **local pipeline is not the bottleneck**: end-to-end latency is dominated by two OpenAI calls (embed + chat) — typically **~2–4 s per question** with `gpt-4o-mini` (estimate; varies with network and load).

**Tuning knobs** (all env-configurable): chunk size/overlap (retrieval granularity), `TOP_K` (context breadth vs. cost), `SIMILARITY_THRESHOLD` (precision vs. refusal rate). The test suite pins its own values, so these defaults are safe starting points, not magic numbers.

## Limitations (honest)

- **No OCR** — scanned/image-only PDFs are rejected with a clear error.
- **No user accounts/auth** — single-user local app by design.
- **One shared FAISS index, in-process** — single node; no per-user isolation.
- **No reranking** — retrieval is pure cosine top-k (see Future Improvements).
- **English-centric** — chunking and prompting assume English text.
- **FAISS in-memory + file persistence** — the whole index loads at startup; fine for hundreds/thousands of chunks, not for millions on one node.

## Future Improvements

- Reranking (e.g. cross-encoder) of top candidates before prompting
- Hybrid search (BM25 + dense) and query expansion
- Streaming LLM tokens to the UI
- Move FAISS → **Chroma** (embedded, server-capable) or **Pinecone/Weaviate** (managed, sharded) for scale-out; the `vector_store.py` interface is the only change
- Docker + docker-compose; deploy on AWS (EC2 + S3 for uploads, secrets in SSM/Secrets Manager)
- RAG evaluation harness (faithfulness/answer-relevance metrics on a question set)
- Optional: LangGraph agentic workflow (multi-step literature review)

## Responsible AI Considerations

- **Grounding by construction:** the LLM is instructed to use *only* the retrieved context; retrieved text is labeled untrusted data (prompt-injection guard).
- **Refusal over guessing:** below the similarity threshold the system never calls the LLM.
- **Verifiable output:** every answer carries page-level citations; cited vs. merely-retrieved sources are distinguished in the UI.
- **Inference labeling:** anything beyond the context must be labeled `(inference)` by the prompt contract.
- **Human in the loop:** citations exist so a reader can verify claims in the source document — the app assists, it does not replace reading.

## Deployment (optional)

The app is a static frontend + a stateless-ish Python API (state lives in `data/` or MongoDB). A practical, cheap deployment:

- **Frontend:** any static host (S3 + CloudFront, or the backend itself serving `frontend/dist`).
- **Backend:** a small EC2 instance (e.g. `t4g.micro`) behind an ALB, or an ECS Fargate task; `OPENAI_API_KEY` in SSM Parameter Store / Secrets Manager (never in the image).
- **State:** MongoDB Atlas (free tier) or a persistent volume for `data/`.

Deployment is **not included** in this repository and is not claimed as done — see Future Improvements.

## Testing

```bash
cd backend && ../.venv/bin/python -m pytest tests -v   # 23 tests, no key, no network
```

Coverage: health/meta endpoints; upload happy path; wrong type, empty file, oversized file, scanned PDF, corrupted PDF; missing API key (503, no partial state); document deletion; two-document indexing; retrieval ranking and cross-document search; metadata integrity; grounded answers with citations; **refusal path (LLM never called)**; LLM failure → 502; Pydantic validation; session CRUD and history persistence.

## Publishing to GitHub

```bash
cd research-paper-ai-assistant
git init
git add .
git commit -m "Research Paper AI Assistant: FastAPI RAG backend + React frontend with tests"
git branch -M main
git remote add origin https://github.com/<you>/research-paper-ai-assistant.git
git push -u origin main
```

Double-check `git status` shows **no** `.env` and no `data/` contents before pushing.

## License

[MIT](LICENSE)

## Author

Your Name — built as a portfolio project for AI-native full-stack engineering.
