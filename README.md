# a2ui-skill

A comprehensive AI skill for building **A2UI (Agent-to-UI)** agents with Google ADK.

Covers A2UI v0.9 protocol, custom Lit components, ADK callback patterns, local
development setup, Gemini Enterprise registration, and 15 documented pitfalls
from production experience.

## Supported Runtimes

| Runtime | Skill path |
|---------|-----------|
| Claude Code | `~/.claude/skills/a2ui/` or `~/.agents/skills/a2ui/` |
| Gemini CLI | `~/.gemini/skills/a2ui/` or `~/.agents/skills/a2ui/` |
| Codex | `~/.agents/skills/a2ui/` |
| Copilot CLI | `~/.agents/skills/a2ui/` |

## Install

```bash
mkdir -p ~/.agents/skills
git clone https://github.com/YOUR_USERNAME/a2ui-skill ~/.agents/skills/a2ui
```

For Claude Code only (symlink):
```bash
mkdir -p ~/.claude/skills
ln -s ~/.agents/skills/a2ui ~/.claude/skills/a2ui
```

## Usage

The skill activates automatically when you ask about A2UI development,
Gemini Enterprise, local environment setup, or A2UI debugging.

**Claude Code:**
```
/a2ui
```

**Gemini CLI:**
```
@a2ui
```

Or just describe your task — the AI will invoke the skill when relevant.

## What's Inside

| Section | Contents |
|---------|----------|
| `SKILL.md` | Entry point — routing logic and quick reference |
| `sections/01-development.md` | A2UI v0.9 protocol, ADK `_before_model_callback`, Lit components, MessageProcessor, workflow patterns |
| `sections/02-local-env.md` | Backend setup (uvicorn + uv), frontend setup (Vite proxy), debugging tools |
| `sections/03-ge-register.md` | Cloud Run deployment, Discovery Engine API registration, IAM |
| `sections/04-gotchas.md` | 15 documented pitfalls with root cause and concrete fix |

## Contributing

Found another pitfall? PRs welcome for `sections/04-gotchas.md`.

For new topics, follow the section format: symptom → root cause → concrete fix with code.

## License

Apache 2.0
