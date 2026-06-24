# a2ui-skill

> AI skill for building **A2UI (Agent-to-UI)** agents with Google ADK — from zero to Gemini Enterprise deployment.

A2UI is a protocol that lets AI agents drive rich UI components directly in the chat window. Instead of plain text responses, your agent renders buttons, image galleries, video players, and interactive step-by-step flows — all from Python.

This skill captures everything learned from building a production image/video generation agent: protocol internals, local dev setup, Gemini Enterprise registration, and 15 hard-won pitfalls that cost hours to debug.

---

## What You Can Build

With this skill, an AI assistant can guide you through building an agent that:

- Renders **interactive buttons** in chat (model selection, style selection, etc.)
- Shows **generated images** with metadata inline in the conversation
- Plays **generated videos** with auto-polling while Veo processes in the background
- Runs **multi-step UI flows** (user picks model → picks style → sees result)
- **Auto-detects intent** from the user's prompt to skip unnecessary steps
- Deploys to **Cloud Run** and registers as a custom agent in **Gemini Enterprise**

---

## Supported Runtimes

| Runtime | Skill path |
|---------|-----------|
| Claude Code | `~/.claude/skills/a2ui/` or `~/.agents/skills/a2ui/` |
| Gemini CLI | `~/.gemini/skills/a2ui/` or `~/.agents/skills/a2ui/` |
| Codex | `~/.agents/skills/a2ui/` |
| Copilot CLI | `~/.agents/skills/a2ui/` |

`~/.agents/skills/` is the cross-runtime shared path — install once, works everywhere.

---

## Install

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/hajekim/a2ui-skills ~/.agents/skills/a2ui
```

**Claude Code only** (symlink from shared path):
```bash
mkdir -p ~/.claude/skills
ln -s ~/.agents/skills/a2ui ~/.claude/skills/a2ui
```

**Update:**
```bash
git -C ~/.agents/skills/a2ui pull origin main
```

---

## Usage

The skill activates automatically when you describe an A2UI task. You can also invoke it explicitly.

**Claude Code:**
```
/a2ui
```

**Gemini CLI:**
```
@a2ui
```

**Example prompts that activate this skill:**

```
"A2UI 에이전트를 새로 만들려고 해"
"How do I use _before_model_callback in ADK?"
"Gemini Enterprise에 커스텀 에이전트 등록하는 방법"
"버튼을 눌러도 아무 반응이 없어"
"로컬에서 A2UI 테스트 환경 구축하는 방법"
```

The skill reads the relevant section based on your situation — it doesn't load everything at once.

---

## What's Inside

| File | What it covers |
|------|---------------|
| `SKILL.md` | Entry point — situation → section routing, quick reference cheat sheet |
| `sections/01-development.md` | A2UI v0.9 protocol (createSurface / updateComponents), `_before_model_callback` pattern, custom Lit components with `DynamicStringSchema`, `MessageProcessor` v0.9 actionHandler, multi-step workflow design |
| `sections/02-local-env.md` | Backend (uvicorn + uv, env vars, pinned deps), frontend (Vite proxy config, POST-only bypass), Makefile targets, A2A Inspector, ADK Playground, common startup errors |
| `sections/03-ge-register.md` | Dockerfile multi-stage build, Cloud Run deploy command, agent card verification, Discovery Engine API registration script, IAM / Agentspace service account setup |
| `sections/04-gotchas.md` | 15 documented production pitfalls — each with symptom, root cause, and working code fix |

---

## Gotchas Preview

A sample of what `sections/04-gotchas.md` covers:

| # | Symptom | Root Cause |
|---|---------|-----------|
| 1 | `thought_signature` 400 error | ADK 1.26+ regression — signature missing from 2nd+ FC |
| 2 | Token count explodes to millions | base64 image/video leaking into LLM context history |
| 3 | Buttons render but don't respond | `actionHandler` not passed to `MessageProcessor` constructor |
| 5 | `style: null` validation error | v0.9 rejects JSON `null` — omit the key entirely |
| 10 | Original prompt lost on button click | Session ID differs between A2A invocations — use module-level global |
| 14 | Agent crashes on startup | `a2ui-agent-sdk==0.2.4` bug — pin to `==0.2.1` |

→ Full list with code fixes in [`sections/04-gotchas.md`](sections/04-gotchas.md)

---

## Tech Stack Covered

- **Backend**: Python, Google ADK (`google-adk`), `a2ui-agent-sdk==0.2.1`, FastAPI/Starlette, uvicorn
- **Frontend**: TypeScript, Lit, `@a2ui/lit` v0.9, `@a2ui/web_core` v0.9, Vite
- **AI Models**: Gemini (via Vertex AI), Veo (video generation)
- **Infrastructure**: Cloud Run, Docker, Discovery Engine API (Gemini Enterprise)
- **Protocol**: A2UI v0.9, A2A (Agent-to-Agent) JSON-RPC

---

## Prerequisites

To build an A2UI agent, you'll need:

- Python 3.11+ and `uv` package manager
- Node.js 20+
- Google Cloud project with Vertex AI API enabled
- `gcloud` CLI authenticated (`gcloud auth application-default login`)
- For Gemini Enterprise registration: a Gemini Enterprise App ID

---

## Contributing

Found another pitfall? PRs welcome for `sections/04-gotchas.md`.

Format for new entries:
```markdown
## #N New Pitfall Title

**Symptom:** What the user observes.

**Root cause:** Why it happens.

**Fix:**
\```python
# wrong
...
# correct
...
\```
```

For new topics (e.g., a new A2UI version), add a new section file following the existing pattern and update `SKILL.md`'s routing table.

---

## License

Apache 2.0
