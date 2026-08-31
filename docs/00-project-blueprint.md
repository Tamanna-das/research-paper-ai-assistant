# STEP 0 — Project Blueprint
## Research Paper AI Assistant (GenAI / RAG)

> Status: APPROVED PENDING YOUR GO-AHEAD (Level 0 of 25). No code yet.

---

## 1. Project Objective

Build a **production-style, single-user full-stack web application** where a researcher:

1. Uploads one or more research-paper PDFs.
2. Asks questions in natural language.
3. Receives an answer **grounded in the uploaded paper(s)**, with **page-level citations**.

The objective is **not** "another ChatGPT wrapper." The objective is a **reference RAG implementation** in which you can explain every layer — extraction, chunking, embeddings, vector retrieval, prompt design, citation tracing, API design, testing, security — in a technical interview for the **Accenture Elite Technology Engineer** role.

Success = a working app + a clean GitHub repo + the ability to defend every design decision out loud.

## 2. The Real-World Problem

- Academic literature grows every year; a graduate student juggling a thesis reads dozens of papers. A single 30-page paper takes 1–3 focused hours to digest.
- Questions are specific and recurring: *"What cell lines did the authors use?", "What was the sample size?", "Did they report toxicity at 48h?"* — each one currently means manually re-scanning the PDF.
- A general-purpose LLM **does not know your paper**. Ask it directly and it will confidently hallucinate plausible-sounding but wrong answers.
- **RAG fixes exactly this:** it retrieves the actual passages from the document and forces the LLM to answer from them, and citations let a human verify the answer in 10 seconds.
- Commercial products (Elicit, Consensus, SciSpace) prove the demand. Building our own, from zero, demonstrates the precise stack Accenture's JD describes: AI-native applications, RAG, LLM APIs, vector databases, semantic retrieval, responsible AI.

## 3. Final Features

| Feature | MVP (required) | Later / optional |
|---|---|---|
| PDF upload (drag & drop) | ✔ | |
| Text extraction + cleaning | ✔ | OCR for scanned PDFs (documented limitation in v1) |
| Chunking with page metadata | ✔ | Semantic splitter |
| Embeddings + vector index | ✔ | |
| Chat interface (question + answer) | ✔ | Streaming tokens |
| Grounded answers + page citations | ✔ | Reranking of retrieved chunks |
| Conversation history | ✔ in-browser | Persistent via MongoDB (L13) |
| Document list (uploaded papers) | ✔ | |
| Error handling (bad/empty/scanned/too-large PDF) | ✔ | |
| Health endpoint + auto API docs | ✔ | |
| pytest test suite | ✔ | CI (GitHub Actions) |
| Security: .env, validation, size limits | ✔ | User authentication (explicitly out of scope) |
| Professional README + architecture diagram | ✔ | |
| Docker | optional (L18) | |
| AWS deployment | optional (L19, cost warning first) | |
| Agentic workflow (LangGraph) | — not in this project (we will NOT claim it) | |

## 4. Final Architecture

```
                     ┌─────────────────────────────────┐
                     │     React.js + Vite (browser)   │
                     │  upload · chat · sources · list │
                     └────────────────┬────────────────┘
                                      │ REST / JSON (native fetch)
                                      ▼
                     ┌─────────────────────────────────┐
                     │       FastAPI (Python 3.11+)    │
                     │  /health /upload /query /docs   │
                     │  CORS · validation · .env keys  │
                     └────────────────┬────────────────┘
                                      ▼
                    ┌─────────────────────────────────────┐
                    │             RAG Service              │
                    │                                     │
 INGEST:  PDF ──► pypdf (per-page) ──► clean ──► chunk    │
                    │           (LangChain splitter,       │
                    │            page metadata kept)       │
                    │                 ▼                   │
                    │     OpenAI text-embedding-3-small    │
                    │     chunk text ──► 1536-d vector     │
                    │                 ▼                   │
                    │   FAISS index (faiss-cpu, in-process,│
                    │   persisted to data/index/)          │
                    │                                     │
 QUERY:    question ──► embed ──► FAISS top-k (cosine)    │
                    │                 ▼                   │
                    │   relevance threshold filter        │
                    │                 ▼                   │
                    │   prompt builder: system +          │
                    │   numbered context + question       │
                    │                 ▼                   │
                    │   LLM API (gpt-4o-mini)             │
                    │                 ▼                   │
                    │   answer + [1][2] ──► mapped to     │
                    │   file + page citations             │
                    └────────────────────────────────────┘
                                     │  (Level 13, optional)
                                     ▼
                    MongoDB: document metadata,
                    chat sessions & messages
```

**Deliberate layering (interview talking point):**
- **Routes layer** (`app/api/`) — HTTP only: parse, validate, return. No AI logic.
- **Service layer** (`app/services/`) — the RAG orchestration; fully testable without a browser.
- **Component layer** (`app/rag/`) — extractor, cleaner, chunker, embedder, vector store, prompt builder, LLM client. Each swappable independently (e.g., swap FAISS → Chroma touches one file).

## 5. Complete Data Flow

### Flow A — Ingestion (upload)

1. User selects `paper2025.pdf` → React POSTs `multipart/form-data` to `/api/documents/upload`.
2. FastAPI validates: is it a PDF? ≤ 10 MB? → else `400/413` with a clear message.
3. File saved to `data/uploads/<id>.pdf` (id = short UUID).
4. `pypdf` extracts text **page by page** (page numbers matter for citations).
5. Cleaning: normalize whitespace, fix hyphenation/ligatures, drop header/footer noise.
6. Chunking: ~900 chars, ~100 char overlap; **every chunk carries metadata** `{doc_id, file_name, page, chunk_index}`.
7. Each chunk → OpenAI `text-embedding-3-small` → 1536-dim vector (L2-normalized).
8. Vectors + metadata → FAISS index; index + metadata JSON persisted to disk (survives restart).
9. Response: `{document_id, file_name, pages, chunks, status: "ready"}` → UI shows the paper in the document list.

### Flow B — Query (question)

1. User types *"What cell lines did the authors use?"* → React POSTs JSON `{question}` to `/api/query`.
2. Backend embeds the question with the **same** embedding model (mandatory — question and chunks must live in the same vector space).
3. FAISS `top-k = 4` cosine search across **all** uploaded papers (one shared index; citations reveal which paper was used).
4. Chunks below the relevance threshold are dropped. If **all** are below → the app answers *"I could not find this in your papers"* instead of forcing the LLM to guess. **(This is our primary anti-hallucination mechanism.)**
5. Prompt is built:

```
SYSTEM:
You are a precise research assistant. Answer ONLY using the numbered
context below. If the context does not contain the answer, say exactly:
"I could not find this in the uploaded papers." Cite sources inline as
[1], [2]. Label anything you infer (not directly stated) as inference.

CONTEXT:
[1] (paper2025.pdf, p.4, chunk 12) "...we cultured 128 HeLa cell lines..."
[2] (paper2025.pdf, p.7, chunk 23) "...viability was assessed by MTT assay..."

USER:
What cell lines did the authors use?
```

6. LLM call (`gpt-4o-mini`, low temperature ~0.2) returns answer with `[1]` markers.
7. Backend maps `[1] → (paper2025.pdf, page 4)` from chunk metadata.
8. JSON response: `{answer, sources: [{file_name, page, chunk_index, score}], model}`.
9. React renders the answer + clickable source chips; the turn is appended to the conversation history.

**Cost reality (honest):** one 30-page paper ≈ 30k tokens ≈ **< $0.01** to embed. One question to gpt-4o-mini ≈ **~$0.001**. Total API spend to build and test the whole project: **under $2.**

## 6 & 7. Technology Stack — and Why Each Choice

| Layer | Chosen | Alternatives considered | Why this one |
|---|---|---|---|
| Frontend | **React 18 + Vite**, native `fetch`, plain CSS | CRA (deprecated), Next.js (SSR unneeded for single-user local app), Tailwind | You already know React; Vite is the modern scaffold; plain CSS keeps focus on AI engineering, not styling frameworks |
| Backend | **Python 3.11+, FastAPI, uvicorn** | Node/Express (your prior stack), Flask | Every AI library in the pipeline is Python. FastAPI adds three interview-gold features: auto-generated API docs (`/docs`), Pydantic request validation, and async. You'll be able to explain the Express↔FastAPI mapping — that's a strength, not a gap |
| PDF | **pypdf** | pdfplumber (better tables, slower), PyMuPDF (AGPL license risk) | Pure Python, zero system deps, **per-page** extraction which page-level citations require |
| Chunking | **LangChain `RecursiveCharacterTextSplitter`** | Hand-rolled splitter; LangChain semantic splitter (extra API cost) | Industry-standard, splits recursively on paragraph → sentence → word, trivial to configure; honest, defensible use of LangChain on a resume |
| Embeddings | **OpenAI `text-embedding-3-small`** (1536-dim) | Gemini `text-embedding-004` (free), local sentence-transformers | $0.02 per 1M tokens (a paper costs a fraction of a cent); the most interview-recognizable model; same model used for docs and questions |
| LLM | **OpenAI `gpt-4o-mini`** | `gpt-4o` (~10× cost, unneeded), Gemini free tier, local Llama (16 GB RAM) | ~$0.001/question, strong enough for grounded single-paper QA. **$0 fallback: Google Gemini free tier** (drop-in change to one file) |
| Vector DB | **FAISS via `faiss-cpu`**, driven directly | LangChain's FAISS wrapper (opaque), Chroma (adds a server), Pinecone (paid cloud) | In-process, zero infrastructure, fast, Meta-maintained. Driving it directly means you can explain index construction and search internals — a wrapper would hide that. Clean, explainable migration story to Chroma/Pinecone/Weaviate |
| App DB (L13) | **MongoDB + PyMongo** | MySQL (your other skill), SQLite | Document-shaped data (a session containing an array of messages) fits naturally; you already know MongoDB, so this level is applied depth, not new learning. Owns **application state only** — never duplicates what FAISS stores |
| Testing | **pytest** + FastAPI TestClient (httpx) | unittest | The Python standard; lets us test upload/retrieval/answer without a browser |
| Ops | venv, `python-dotenv` (.env), .gitignore, Git | Docker (L18), AWS (L19) | Secrets never committed; we containerize only after the core demonstrably works |

### Key decisions explained (the "why" behind the table)

- **Why Python backend even though you know Express?** The entire AI layer (pypdf, FAISS, OpenAI SDK, LangChain) is a Python ecosystem. Fighting that with a Node bridge would be complexity with zero benefit. In an interview you say: *"My production background is Node/Express; I chose FastAPI because the ML ecosystem is Python-first, and I'm comfortable reasoning in both — here's how Express middleware maps to FastAPI middleware."* That's a stronger answer than "I use Node for everything."
- **Why drive FAISS directly instead of using LangChain's wrapper?** Your #1 rule is "no black box." The wrapper saves ~20 lines of code and hides index internals. Direct `faiss` is ~60 lines total and makes you able to answer *"how does FAISS actually find the top-k?"* with confidence. (If you ever prefer the wrapper, it's a 30-minute swap — I'll show it then.)
- **Why OpenAI by default?** It's the most cited API in industry and interviews, it's extremely cheap, and it's available for API use in India (the consumer-app restriction does not apply to API keys). If access or cost is a concern, **Gemini's free tier is the drop-in fallback** — one file changes.
- **MongoDB vs FAISS — sharp division of labor:** FAISS stores vectors + chunk text + chunk metadata (it *is* the retrieval engine). MongoDB stores what FAISS shouldn't: chat sessions, message history, document registry with timestamps. One sentence for interviews: *"FAISS is my retrieval index; MongoDB is my application state. They solve different problems and I don't duplicate data between them."*
- **Vite over CRA:** CRA is officially deprecated; Vite is the current standard scaffold for React.

## 8. What You Already Know vs What You Need to Learn

**You already have — we will lean on it:**

| Existing skill | Where it lands in this project |
|---|---|
| React + JS + HTML/CSS | 100% of the frontend; `fetch` covers all API calls (no new client library) |
| REST/API integration | FastAPI routes map 1:1 to Express routes (method, path, status codes, JSON) |
| MongoDB | Level 13 is applied depth, not learning |
| MySQL / schema design | Helps you articulate *why* a document store fits L13 better |
| Git/GitHub | Level 20 — meaningful commits, clean repo |
| AWS certification | Level 19 applies it practically (EC2/S3/IAM/security groups) rather than relearning cloud |
| Basic Python | venv, pip, modules, typing |
| Basic ML intuition | You can follow the embedding/vector math without being lost |

**New — taught from zero in Step 1 (no code, concepts only):**

- LLM mechanics: tokens, context window, temperature, system vs user prompts, what inference costs
- Embeddings: what a vector actually encodes, dimensions, cosine similarity (with a small numerical worked example)
- Vector databases: why SQL `LIKE`/full-text search fails at semantics, top-k retrieval, FAISS concepts
- RAG: the pattern, why it beats plain prompting *and* fine-tuning here, failure modes, hallucinations
- Chunking: size/overlap/semantic boundaries and how bad chunking silently degrades answers

**New — taught just-in-time at each level:** FastAPI + Pydantic + uvicorn, pypdf + PDF quirks (scans, headers/footers, ligatures), OpenAI SDK (embeddings + chat), prompt engineering for grounded answers, pytest, Docker basics.

## 9. Project Roadmap (with difficulty estimates)

Difficulty: 1 = easy, 5 = hard. Estimates assume focused sittings; real-world pace ≈ **core app in 1–2 weekends**, polish spread after.

| # | Step | Deliverable | Diff. | Est. time |
|---|---|---|---|---|
| 0 | **Blueprint (this doc)** | Approved plan | — | done |
| 1 | GenAI fundamentals | Concepts + worked examples mapped to our project | 2 | 3 h |
| 2 | Environment setup (MacBook) | Python venv, Node, git verified — only what's missing | 1 | 1–2 h |
| 3 | Project structure | Production-style folder tree, every folder justified | 1 | 0.5 h |
| 4 | FastAPI backend | Routes, CORS, env vars, error handling, `/docs` | 2 | 2.5 h |
| 5 | PDF pipeline | Upload → extract → clean → chunk w/ page metadata; edge cases | 2 | 2.5 h |
| 6 | Embeddings | OpenAI embeddings wired in; one real vector shown | 2 | 2 h |
| 7 | FAISS vector store | Index build + persist + top-k search w/ metadata | 3 | 3 h |
| 8 | RAG pipeline | Full query flow end-to-end, data traced through every stage | 3 | 3 h |
| 9 | Prompt engineering | Grounded system prompt; refusal behavior | 2 | 2 h |
| 10 | Citations | `[1]` → file + page mapping, rendered in UI | 3 | 2.5 h |
| 11 | React UI | Upload, doc list, chat, loading/error states, source chips | 2 | 4–6 h |
| 12 | Frontend ↔ backend | Full user-action-to-database tracing; CORS, multipart | 2 | 2.5 h |
| 13 | MongoDB | Document registry + chat sessions/messages (optional-but-recommended) | 2 | 3 h |
| 14 | Security | .env discipline, input/file validation, prompt-injection awareness | 2 | 2 h |
| 15 | Testing | pytest: health, upload, invalid/empty PDF, retrieval, QA, API failure | 3 | 3.5 h |
| 16 | Performance | Chunk/top-k/latency tradeoffs, measured not guessed | 2 | 2 h |
| 17 | Responsible AI | Grounding, refusal, injection defense, human-verification story | 2 | 2 h |
| 18 | Docker (optional) | Dockerfile + compose for backend & frontend | 3 | 3–4 h |
| 19 | AWS (optional) | Real deployment — **only after explicit go-ahead + cost estimate** | 4 | 4–6 h |
| 20 | Git/GitHub | Meaningful commits (your 13-commit plan), clean remote | 1 | 1 h |
| 21 | Professional README | Your full 19-section spec | 1 | 2 h |
| 22 | Final quality audit | Code/architecture/GitHub checklist, executed honestly | 2 | 1.5 h |
| 23 | Interview prep | Mock Accenture interview, beginner → advanced | 3 | 4 h+ |
| 24 | Resume bullets | 3–4 honest, ATS-friendly bullets | 1 | 1 h |
| 25 | Accenture alignment | JD ↔ evidence table + gap analysis | 1 | 0.5 h |

**Totals (honest):** core working app + tests ≈ **40–45 h** · polish + interview prep ≈ **10–12 h** · optional Docker/AWS ≈ **8–10 h**.

**How it runs:** *you* type every command on your MacBook. I give the exact command, what output to expect, and what to paste back if it fails. I write every file's content for you to create (and I mirror it in the shared workspace).

## 10. (Difficulty per stage — covered in the roadmap table above.)

## 11. What Will Appear on Your Resume (preview — locked only at Level 24)

Draft only; final bullets include **only** what we actually ship and measure:

1. **Developed** a full-stack GenAI research assistant (React, FastAPI) where researchers upload paper PDFs and ask natural-language questions, receiving answers grounded in the paper with page-level citations.
2. **Engineered** the RAG ingestion pipeline: pypdf extraction, LangChain recursive chunking with page metadata, OpenAI `text-embedding-3-small`, and a FAISS cosine-similarity index; tuned chunk size and top-k against retrieval quality.
3. **Implemented** a grounded LLM prompt with a relevance threshold that makes the system refuse to answer when the paper does not support the question, reducing hallucination, with inline source citation mapping.
4. **Added** pytest API tests (upload, invalid/empty PDF, retrieval, question-answering, upstream API failure), environment-variable secret management, file-type/size validation, and Docker packaging. *(only if Docker is done)*

## 12. Accenture Interview Questions This Project Lets You Answer

| JD theme | What the project demonstrates (you can show, not just say) |
|---|---|
| Full-stack engineering | React UI + FastAPI API, end-to-end, with clean route/service/component separation |
| AI-native application | The product *is* the LLM pipeline; AI is the core feature, not a bolt-on |
| LLM API integration | SDK integration, system/user prompt roles, temperature choice, per-call cost & latency awareness |
| RAG | Complete retrieval→generation pipeline, prompt design, refusal behavior, hallucination analysis |
| Vector database | FAISS `IndexFlatIP` on L2-normalized vectors, persistence, metadata join for citations; migration path to Chroma/Pinecone/Weaviate |
| Semantic retrieval | Cosine similarity, top-k, threshold filtering, chunking tradeoffs — all explained with numbers |
| APIs | REST design, status codes, multipart upload, Pydantic validation, CORS, auto-generated docs |
| Cloud | AWS-certified; Level 19 turns it into a concrete deployment story (EC2/S3/IAM/security groups) — claimed only if we deploy |
| Production engineering | venv, .env secrets, validation, error handling, tests, Docker |
| Responsible AI | Grounding, refusal on low-relevance retrieval, prompt-injection awareness, citations enabling human verification |
| Testing | pytest unit + API integration tests with realistic edge cases |
| Git/GitHub | Meaningful incremental commits, professional README, correct .gitignore |

**What we will deliberately NOT claim (integrity = credibility):** user authentication, multi-tenancy, OCR, fine-tuning, agentic workflows, production traffic metrics, or AWS deployment — unless and until we actually build each one.

---

## Decisions Locked at Step 0 (object now, or it's set)

1. Repo & folder name: `research-paper-ai-assistant`.
2. React 18 + **Vite**, native `fetch`, plain CSS.
3. **Python 3.11+**, FastAPI, uvicorn.
4. **pypdf** for extraction; **no OCR in v1** — scanned PDFs get a clear, honest error.
5. **LangChain used only for text splitting**; OpenAI SDK used **directly** for embeddings and chat (transparency over abstraction).
6. **FAISS driven directly** (`faiss-cpu`, `IndexFlatIP`, L2-normalized vectors ⇒ cosine similarity).
7. Models: `text-embedding-3-small` (1536-dim) + `gpt-4o-mini` (temp ≈ 0.2). $0 fallback: Gemini free tier.
8. **One shared FAISS index** across all papers; questions search all, citations reveal the paper. Single-user local app, **no authentication** (explicitly out of scope).
9. Chunking: ~900 chars, ~100 overlap. Retrieval: top-k = 4, relevance threshold ~0.15–0.2 (calibrated empirically in L16, documented).
10. Upload limits: `.pdf` only, ≤ 10 MB.
11. MongoDB (L13) for app state only: document registry + chat sessions/messages. Swappable — leaner JSON persistence is the documented alternative if you'd rather drop it.
12. Docker (L18) and AWS (L19) happen **only after the core works**, and AWS only with your explicit go-ahead plus a written cost estimate first.

## The One Thing I Need From You (non-blocking)

Do you have (or plan to get) an **OpenAI API key** with a couple of dollars of credit? If not — or if you'd rather spend $0 — we default to the **Gemini free tier** instead; the architecture is identical, one file differs. Answer whenever; it doesn't block Step 1.

## STOP

Reply **`START STEP 1`** to begin: GenAI fundamentals — LLMs (tokens, context window, temperature), embeddings (with a small numerical cosine-similarity example), vector databases, RAG, and chunking — all mapped to this project. No code.
