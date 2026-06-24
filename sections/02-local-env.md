# Local Test Environment Setup

## Architecture

```
Browser (http://localhost:5173)
    │
    ├── GET /index.html, /assets/*  → Vite dev server (5173)
    ├── POST /  (A2A JSON-RPC)      → proxy → Backend uvicorn (8000)
    ├── GET /.well-known/agent.json → proxy → Backend (8000)
    └── GET /video/*                → proxy → Backend (8000)
```

Two servers run simultaneously. All traffic enters via port 5173; Vite
proxies backend-bound requests to port 8000.

---

## 1. Backend Setup

### Prerequisites

- Python 3.11+
- `uv` package manager (`pip install uv` or `curl -LsSf https://astral.sh/uv/install.sh | sh`)
- Google Cloud credentials: `gcloud auth application-default login`
- Vertex AI API enabled in your project

### Install dependencies

```bash
uv sync
```

**Pin this version — do not upgrade without testing:**
```
a2ui-agent-sdk==0.2.1   # 0.2.4 has a crash bug
```

### Environment variables

Create `.env` in the project root (loaded by Makefile via `-include .env`):
```bash
GOOGLE_CLOUD_PROJECT=your-project-id
GOOGLE_CLOUD_LOCATION=global
GOOGLE_GENAI_USE_VERTEXAI=true
```

Or export directly:
```bash
export GOOGLE_CLOUD_PROJECT=your-project-id
export GOOGLE_CLOUD_LOCATION=global
export GOOGLE_GENAI_USE_VERTEXAI=true
```

### Run

```bash
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Via Makefile:
```bash
make local-backend
```

### Verify

```bash
curl http://localhost:8000/.well-known/agent.json
```

Expected: JSON with `capabilities`, `skills`, `name` fields.
If you get HTML or a 401, credentials or env vars are missing.

---

## 2. Frontend Setup

### Prerequisites

- Node.js 20+

### Install

```bash
cd frontend && npm install
```

### Vite proxy configuration

`frontend/vite.config.ts` must proxy these paths to the backend:

```typescript
import { defineConfig } from "vite";

export default defineConfig({
  build: { target: "esnext" },
  resolve: { dedupe: ["lit"] },
  server: {
    port: 5173,
    proxy: {
      "/.well-known": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/video": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
      },
      "/": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        bypass(req) {
          // Only proxy POST requests (A2A JSON-RPC)
          // GET requests serve frontend assets
          if (req.method !== "POST") return req.url;
        },
      },
    },
  },
});
```

**Why POST-only for `/`?**
GET requests to `/` serve the frontend HTML from Vite. Only POST requests
are A2A JSON-RPC calls that must reach the backend. Without this `bypass`,
GET `/index.html` would hit the backend and return 404.

### Run

```bash
cd frontend && npx vite
```

Via Makefile:
```bash
make frontend-dev
```

Open `http://localhost:5173` in the browser.

---

## 3. Makefile Targets Reference

```makefile
make local-backend    # uvicorn on port 8000, --reload
make frontend-dev     # vite dev server on port 5173
make frontend-build   # production build → frontend/dist/
make playground       # ADK web UI on port 8501
make inspector        # A2A protocol inspector on port 5001
make deploy           # Cloud Run deployment
```

---

## 4. Debugging Tools

### A2A Inspector

Protocol-level inspector to see raw A2A JSON-RPC messages:

```bash
make inspector
# Opens at http://localhost:5001
```

Paste the agent card URL:
- Local: `http://localhost:8000/.well-known/agent.json`
- Remote (no auth): `https://<service>.run.app/.well-known/agent.json`

For remote services with `--no-allow-unauthenticated`:
```bash
# Get identity token and paste it as Bearer token in the inspector
gcloud auth print-identity-token
```

### ADK Playground

Test agent LLM logic without the A2UI frontend:

```bash
make playground
# Opens at http://localhost:8501
```

Select the `app` folder in the UI. Good for verifying:
- Tool calls are made correctly
- LLM prompts produce expected outputs
- A2UI JSON payloads are valid

Does NOT test A2UI rendering — use the Vite frontend for that.

### Backend log patterns

```
POST / HTTP/1.1" 200    ← A2A call succeeded
POST / HTTP/1.1" 422    ← Malformed JSON-RPC request
POST / HTTP/1.1" 500    ← Server error — check traceback
[VEO] done=True         ← Video generation complete
```

---

## 5. Common Startup Issues

| Symptom | Cause | Fix |
|---------|-------|-----|
| `No API key provided` | Missing `GOOGLE_GENAI_USE_VERTEXAI` | Set `GOOGLE_GENAI_USE_VERTEXAI=true` and `GOOGLE_CLOUD_PROJECT` |
| `Address already in use :8000` | Port conflict | `lsof -ti:8000 \| xargs kill` |
| Frontend A2A call returns 404 | POST `/` not proxied | Add POST-only proxy in `vite.config.ts` |
| Agent card returns HTML | Wrong endpoint or missing auth | Check `/.well-known/agent.json` path and credentials |
| `Module not found: a2ui` | Frontend deps missing | `cd frontend && npm install` |
| `uv sync` fails | Lock file mismatch | `uv lock --upgrade` then `uv sync` |
