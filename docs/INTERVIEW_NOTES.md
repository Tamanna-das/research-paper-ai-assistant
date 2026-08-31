# Interview Notes — Research Paper AI Assistant

> Compressed reference for explaining this project in technical interviews
> (target: Accenture Elite Technology Engineer). Everything below corresponds
> to code that actually exists in this repository.

---

## 1. One-minute pitch

> "I built a RAG application where researchers upload paper PDFs and ask
> questions in natural language. The backend is FastAPI: it extracts text with
> pypdf page by page, chunks it with LangChain's recursive splitter while
> keeping page metadata, embeds the chunks with OpenAI's text-embedding-3-small,
> and stores them in an in-process FAISS index. At query time the question is
> embedded with the same model, the top-k most similar chunks are fetched by
> cosine similarity, and — only if they clear a relevance threshold — are sent
> to gpt-4o-mini with a strict system prompt that forces answers grounded in
> that context, with inline [1], [2] citations that I map back to file and
> page. The frontend is React. It has a 23-test pytest suite that runs without
> an API key, .env-based secret handling, and optional MongoDB for chat history."

## 2. How to explain each technology (2–3 sentences each)

**React + Vite** — React manages UI state (documents, messages, sessions); Vite is the modern dev-server/build tool that replaced Create React App. The dev server proxies `/api` to FastAPI so the browser needs no CORS or hardcoded hosts.

**FastAPI** — Async Python web framework that generates OpenAPI docs automatically and validates requests with Pydantic. I chose it over my usual Node/Express stack because the entire AI toolchain (pypdf, FAISS, OpenAI SDK) is Python; I'm happy to map Express concepts (middleware → FastAPI middleware, route handlers → async functions) in either direction.

**Pydantic** — Declarative request/response schemas. A question under 3 characters is rejected with a 422 *before* any logic runs; response models mean the frontend gets a stable, documented contract.

**pypdf** — Pure-Python PDF text extraction with no system dependencies. I extract **per page** because citations need page numbers. It handles password-protected files (attempt empty-password decrypt) and I convert parse failures into a clean 422.

**Chunking (LangChain RecursiveCharacterTextSplitter)** — Splits text recursively on paragraph → newline → sentence → word boundaries at ~900 chars with 100-char overlap. I chunk *per page* (not across the whole document) so every chunk's `page` field stays truthful — that's what makes page citations honest. Overlap prevents a fact split across a boundary from being lost.

**Embeddings (text-embedding-3-small)** — Maps text to a 1536-dimensional vector where semantic similarity = geometric closeness. Same model embeds documents and questions — they must live in the same vector space. Cost is negligible: $0.02 per 1M tokens, so a 30-page paper costs a fraction of a cent.

**Cosine similarity** — `cos(a,b) = a·b / (|a||b|)`, insensitive to vector length. Numeric example: a=(1,0), b=(0.9, 0.44) → a·b=0.9, |a|=1, |b|≈1 → cos≈0.9, i.e. ~90% aligned. I normalize vectors (L2) and use FAISS `IndexFlatIP`, so the inner product FAISS reports *is* cosine.

**FAISS** — Meta's in-memory vector index library; `IndexFlatIP` does exact brute-force inner-product search. Zero infrastructure, sub-second search over thousands of vectors (measured: ~12 ms top-10 over 20k×1536). FAISS stores vectors only, so I keep a parallel metadata list — that's what lets a retrieved vector be traced back to file + page. Migration path: Chroma (embedded + server), Pinecone/Weaviate (managed, sharded, at scale) — a change confined to `vector_store.py`.

**RAG** — Retrieval-Augmented Generation: retrieve relevant context, then generate an answer constrained to it. Beats plain prompting (the model doesn't know your paper) and beats fine-tuning for this use case (no GPU, no retraining when papers change; per-document freshness is free).

**Prompt engineering (grounded answer)** — System prompt: answer ONLY from numbered context; if context is insufficient reply with a fixed refusal string; cite inline as [1], [2]; treat context as *untrusted data* (prompt-injection guard); label anything beyond the context as "(inference)". Temperature 0.2 for determinism. The refusal path is the key responsible-AI feature: below the similarity threshold I never call the LLM at all.

**Citations** — The model echoes context numbers `[n]`; I regex-extract them, filter to valid 1..k, and join against chunk metadata to produce `(file_name, page)` per source. The UI distinguishes *cited* chips from merely-retrieved ones.

**OpenAI SDK** — `embeddings.create` (batched 64/request) and `chat.completions.create`. All upstream failures are caught at the boundary and mapped to 502; missing key → 503 with a helpful message, and the app starts fine without a key (health + docs still work).

**MongoDB (optional)** — Enabled by `MONGODB_URI`; otherwise a JSON file store with the same interface. Division of labor in one sentence: *FAISS is the retrieval index (vectors + chunk text); MongoDB/JSON is application state (document registry, chat sessions, messages).* No data is duplicated between them.

**pytest** — API-level tests via FastAPI TestClient. The suite runs with **no API key and no network**: a deterministic bag-of-words fake embedder makes retrieval ranking testable, and a canned LLM asserts the prompt contract (context present, citations parseable). It covers uploads (valid/wrong-type/empty/oversized/scanned/corrupted/no-key), retrieval ranking, cross-document search, grounded vs. refused answers, LLM failure → 502, and session persistence.

**Security** — `.env` gitignored (`.env.example` committed); streamed upload validation (extension + size limit, reject before full read); uploaded files stored under a generated UUID, never the client-supplied name; CORS allowlist; prompt-injection guard in the system prompt.

## 3. Deep-dive Q&A

**Q: What is RAG, in one line?**
Retrieve relevant passages from a knowledge source, then ask the LLM to answer strictly from them — so answers are grounded and citeable.

**Q: Why did you chunk documents? Why 900 / 100?**
Embeddings of huge texts blur meaning; small chunks keep each vector topic-focused so cosine search is precise. ~900 chars ≈ 200–250 tokens — small enough to be precise, large enough to be self-contained. 100-char overlap guards against facts split across a boundary. The exact numbers are env-tunable; I picked starting points and the tests pin their own values.

**Q: Why FAISS instead of MySQL?**
MySQL can't do vector similarity at all (a `LIKE`/full-text search matches words, not meaning — "sleep onset latency" and "time to fall asleep" share no words but are the same concept). FAISS indexes vectors and returns the k nearest neighbors by cosine similarity in milliseconds. For a single node it's in-process (no server, no ops); at multi-node scale I'd move to a managed vector DB.

**Q: How does semantic search actually work here?**
Each chunk and the question become 1536-d L2-normalized vectors in the same space (same embedding model). FAISS `IndexFlatIP` computes the inner product with every vector — which equals cosine after normalization — and returns the top-k. Chunks below 0.15 cosine are dropped; if nothing remains, the app refuses to answer.

**Q: What happens when retrieval returns irrelevant chunks?**
Two defenses: the similarity threshold drops weak matches, and the prompt instructs the model to refuse if the context is insufficient. Worst case, the model gives a bad answer from bad context — that's why citations exist: a human sees *which* pages it used and can verify in seconds. (Next improvement: a cross-encoder reranker.)

**Q: How do you prevent hallucinations?**
By construction: (1) retrieval threshold → refusal path (LLM never called), (2) system prompt bans outside knowledge, (3) low temperature, (4) inline citations so every claim is traceable, (5) inference labeling.

**Q: RAG vs fine-tuning?**
Fine-tuning bakes knowledge into weights: expensive (GPU + data + time), slow to update, and it can't cite sources. RAG keeps knowledge external: instant updates when a paper is added/removed, per-document grounding, and citations come free. Fine-tuning only wins for style/format specialization at scale — not for "answer from this document."

**Q: How do you know which page supports the answer?**
Every chunk carries `{doc_id, file_name, page, chunk_index}` metadata that is persisted alongside the vector. The model cites `[n]`; I map `n` → that chunk's metadata. It's a join between the model's output and an index I control.

**Q: Scale to 1 million documents?**
FAISS `IndexFlatIP` is O(n) per query — fine to ~100k vectors, slow beyond. I'd (1) switch to HNSW-based indexes (`IndexHNSWFlat` or a managed Pinecone/Weaviate cluster) for sub-ms approximate search, (2) shard by tenant/domain, (3) add hybrid search (BM25 + dense) and reranking, (4) cache embeddings for re-uploads, (5) move state to MongoDB/Postgres with proper concurrency.

**Q: Prompt injection — how are you defending?**
Uploaded document text enters the prompt as *data*. The system prompt explicitly says to treat context as untrusted and ignore anything that looks like instructions, and the answer is constrained to that context, so a malicious "ignore previous instructions" embedded in a PDF can't override the contract. I'm honest about limits: prompt injection defenses are probabilistic, not absolute — citations + human verification is the final layer.

**Q: How would you reduce LLM latency?**
It's dominated by one embed call + one chat call. Levers: streaming tokens to the UI (perceived latency), a faster/smaller model for easy questions, caching identical questions, pre-computing common metadata, and async/parallelism (uvicorn threadpool already keeps I/O non-blocking).

**Q: Concurrent users?**
The service is stateless per request; FAISS search is under a re-entrant lock (searches are fast). Next steps: one index read + write-path separation (copy-on-write reload), per-user document isolation in the index metadata, horizontal scaling behind a load balancer with shared state (MongoDB + shared vector store).

**Q: How would this become an agentic system?**
Wrap the RAG pipeline as tools inside an agent framework (e.g., LangGraph): a planner agent that decomposes "compare the methods of these three papers" into per-paper sub-queries, calls the RAG tool, compares results, and iterates. I deliberately did NOT ship that — single-turn RAG is what I can fully defend.

**Q: How would you evaluate RAG quality?**
Build a question set per paper with expected answers, then score (a) retrieval: did the gold chunk appear in top-k (recall@k), (b) answer faithfulness: is the answer supported by retrieved context, (c) relevance: does it answer the question. Tools: RAGAS or manual rubric; threshold and top-k become tunable against measured metrics instead of guesswork.

## 4. Accenture JD alignment

| Accenture requirement | Evidence in this project |
|---|---|
| Full-stack engineering | React UI + FastAPI API, end-to-end, with clean route/service/component separation |
| AI-native application | The product *is* the LLM pipeline; AI is the core feature, not a bolt-on |
| LLM API integration | OpenAI SDK, system/user roles, temperature choice, cost + latency awareness, failure mapping |
| RAG | Complete retrieval→generation pipeline with prompt design, refusal path, hallucination analysis |
| Vector database | FAISS `IndexFlatIP` on L2-normalized vectors, persistence, metadata join, migration story to Chroma/Pinecone/Weaviate |
| Semantic retrieval | Cosine similarity, top-k, threshold filtering, per-page chunking tradeoffs — explainable with numbers |
| APIs | REST design, status codes (400/404/413/422/502/503), multipart upload, Pydantic validation, CORS, auto docs |
| Cloud | AWS-certified; README documents a concrete EC2/S3/Secrets deployment design (explicitly not yet deployed) |
| Production engineering | venv, .env secrets, streamed upload validation, typed errors, logging, tests, gitignore discipline |
| Responsible AI | Grounding, refusal on low relevance, prompt-injection guard, inference labeling, citations for human verification |
| Testing | 23-test pytest suite (upload edge cases, retrieval ranking, grounded/refused answers, upstream failures) |
| Git/GitHub | Clean repo, meaningful single-commit publishing guide, professional README, MIT license |

## 5. Resume bullets (final — matches what actually ships)

1. **Developed** a full-stack RAG research assistant (React, FastAPI, Python) where researchers upload paper PDFs and ask natural-language questions, receiving answers grounded in the paper with page-level source citations.
2. **Engineered** the ingestion and retrieval pipeline: pypdf per-page extraction, LangChain recursive chunking with page metadata, OpenAI `text-embedding-3-small`, and a persisted FAISS cosine-similarity index with document-level removal.
3. **Implemented** grounded prompt engineering with a relevance-threshold refusal path, inline citation parsing mapped to file + page, an untrusted-context prompt-injection guard, and typed HTTP error handling (400–503).
4. **Built** a 23-test pytest API suite that runs with no API key (deterministic embedding fakes), .env-based secret management, streamed file-size validation, and a professional README with architecture docs.

## 6. Do-NOT-claim list (integrity)

- No user authentication / multi-tenancy
- No OCR (scanned PDFs are rejected, not processed)
- No fine-tuning, no agentic workflow, no streaming
- No live deployment (AWS design is documented, not executed — say so)
- No production traffic/latency SLA (measured numbers are local benchmarks, say "measured locally")
- MongoDB path is implemented and interface-tested via the same store contract, but the bundled suite exercises the JSON backend — mention Mongo as "optional, enabled via config"
