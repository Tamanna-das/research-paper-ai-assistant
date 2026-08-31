# Publishing to GitHub — Step by Step

> Run these on your **MacBook**. You need a GitHub account and git
> (`git --version` — preinstalled on macOS; if missing: `xcode-select --install`).

## The one concept that matters

**The repository root IS the `research-paper-ai-assistant` folder.**
Everything inside it is uploaded — except what `.gitignore` excludes
(`.venv/`, `node_modules/`, `dist/`, `__pycache__/`, `.env`, `data/uploads|index|state`).
Nothing needs to be placed "somewhere else"; GitHub mirrors the folder.

What gets committed (57 files):

```
Root:          .env.example  .gitignore  LICENSE  Makefile  README.md  requirements.txt
assets/       sample_paper.pdf                      ← demo paper users can try
backend/      app/  (FastAPI: api, rag, services, storage, schemas, main, config, errors)
              tests/ (conftest, helpers, 4 test files, 5 PDF fixtures)
data/         .gitkeep                          ← folder kept; contents gitignored
docs/         00-project-blueprint.md  INTERVIEW_NOTES.md  architecture.svg  PUBLISHING.md
frontend/     index.html  package.json  package-lock.json  vite.config.js
              src/ (App.jsx, api.js, styles.css, main.jsx, components/*)
scripts/      generate_fixtures.py               ← regenerates all test PDFs
```

Deliberately NOT committed: `.env` (your API key), `.venv/` (Python deps),
`frontend/node_modules/` (npm deps), `frontend/dist/` (build output),
`data/uploads|index|state` (your uploaded papers & index — local only).

## Step 1 — Get the code onto your Mac

Download the project (e.g. the provided zip) and unpack it where you keep code:

```bash
cd ~/Developer            # or wherever you keep projects
unzip ~/Downloads/research-paper-ai-assistant.zip
cd research-paper-ai-assistant
ls                        # you should see README.md, backend/, frontend/, ...
```

## Step 2 — Create an EMPTY repository on GitHub

1. Go to https://github.com/ → top-right **`+`** → **New repository**
2. Repository name: `research-paper-ai-assistant`
3. Public or Private (your choice)
4. **Do NOT** tick "Add a README file", "Add .gitignore", or "Choose a license"
   — this repo already has all three; creating them on GitHub first would make
   the push fail with a non-fast-forward conflict.
5. Click **Create repository**. GitHub shows you two URLs — you need the HTTPS one:
   `https://github.com/YOUR-USERNAME/research-paper-ai-assistant.git`

## Step 3 — Initialize and commit locally

```bash
cd ~/Developer/research-paper-ai-assistant

git init                          # turn the folder into a git repository
git add .                         # stage every file (gitignore rules apply)
git status                        # VERIFY before committing:
                                  #   ✓ should list 57 files
                                  #   ✗ must NOT list .env, node_modules, .venv, data/uploads
git commit -m "Research Paper AI Assistant: FastAPI RAG backend + React frontend with tests"

git branch -M main                # name the branch "main"
git remote add origin https://github.com/YOUR-USERNAME/research-paper-ai-assistant.git
git push -u origin main           # uploads; macOS pops a browser/keychain auth prompt
```

If prompted to sign in, macOS opens a browser to authorize GitHub (or use a
Personal Access Token: GitHub → Settings → Developer settings →
Personal access tokens → Fine-grained, grant **Contents: Read** for this repo,
and paste it as the password).

## Step 4 — Verify on GitHub

Open `https://github.com/YOUR-USERNAME/research-paper-ai-assistant`:

- [ ] README renders (with the mermaid architecture diagram)
- [ ] You can open `backend/app/rag/vector_store.py` etc.
- [ ] **No `.env` file exists anywhere** (Settings → check the file tree)
- [ ] `.gitignore`, `requirements.txt`, `frontend/package.json` present

## Step 5 — Optional: prove it runs (recommended before sharing the link)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env              # add your OPENAI_API_KEY
cd backend && ../.venv/bin/python -m pytest tests -v     # 23 passed
../.venv/bin/uvicorn app.main:app --port 8000            # API
cd ../frontend && npm install && npm run dev             # UI on :5173
```

## Step 6 — Future changes (your daily loop)

```bash
git status                # what changed?
git add .                 # stage
git commit -m "short imperative summary of the change"
git push
```

For bigger changes: `git switch -c feature-name`, work, push the branch,
open a Pull Request on GitHub, then merge.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `! [rejected] main -> main (non-fast-forward)` | You created the GitHub repo with a README. Either delete that README on GitHub (Settings → Files) or: `git pull origin main --rebase --allow-unrelated-histories` then `git push` |
| `fatal: not a git repository` | You're in the wrong folder — `cd` into `research-paper-ai-assistant` (the folder containing `README.md`) |
| GitHub asks for a password and rejects it | GitHub no longer accepts account passwords for git. Use the browser auth popup or a Personal Access Token (see Step 3) |
| Accidentally committed `.env` | `git rm --cached .env && git commit -m "remove .env" && git push` — and **rotate that API key**, since it was exposed in history |
| `git status` shows `data/uploads/...` | Your `.gitignore` should already exclude it; if a file is still tracked: `git rm --cached data/uploads/xyz.pdf && git commit -m "untrack uploads"` |
