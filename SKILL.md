---
name: a2ui
description: |
  Comprehensive guide for A2UI (Agent-to-UI) agent development with Google ADK.
  Use when building A2UI agents, setting up local dev environments, registering
  with Gemini Enterprise, or debugging A2UI/ADK issues.
  Covers: A2UI v0.9 protocol, custom Lit components, _before_model_callback patterns,
  local dev environment, Gemini Enterprise registration, and common pitfalls.
  Keywords: A2UI, agent-to-ui, Gemini Enterprise, ADK, send_a2ui_json_to_client,
  _before_model_callback, Veo, Lit, A2uiLitElement, DynamicStringSchema,
  MessageProcessor, createSurface, updateComponents, a2ui-agent-sdk, LlmResponse.
  Korean: A2UI 에이전트 개발, Gemini Enterprise 등록, 로컬 환경 구축,
  A2UI 컴포넌트, ADK 콜백, 영상 생성, 이미지 생성, 버튼 반응 없음, 함정.
---

# A2UI Skill

## When to Use This Skill

Read this file first. Then read only the sections you need:

| Situation | Read |
|-----------|------|
| Starting a new A2UI project from scratch | `sections/01-development.md` → `sections/02-local-env.md` |
| Local dev environment not working | `sections/02-local-env.md` |
| Deploying to Cloud Run + Gemini Enterprise | `sections/03-ge-register.md` |
| Bug, error, or unexpected behavior | `sections/04-gotchas.md` |
| Specific topic (protocol, components, etc.) | The relevant section only |

## Quick Reference

**A2UI v0.9 required message sequence:**
1. `createSurface` — `version: "v0.9"`, unique `surfaceId`, `catalogId`
2. `updateComponents` — same `surfaceId`, `components` array
3. `updateDataModel` — optional, for data binding

**Critical rules (violations cause silent or cryptic failures):**
- `surfaceId` must be unique per request — reusing causes "Surface already exists" error
- Never use `null` for optional fields — omit the key entirely
- `actionHandler` goes in `MessageProcessor` constructor: `new MessageProcessor([catalog], handler)`
- Use `DynamicStringSchema` for props — plain `z.string()` breaks prop binding
- Declare `global _var` at the very top of the function before any use
- `a2ui-agent-sdk` must be pinned to `==0.2.1` (0.2.4 has a known crash bug)

**Button action format (v0.9):**
```json
{
  "id": "my-btn",
  "component": "Button",
  "children": ["my-btn-label"],
  "action": {
    "event": {
      "name": "actionName",
      "context": {"key": "value"}
    }
  }
}
```

**Sending action context to backend:**
Embed in text, not as a data field:
```typescript
const text = `Selected: ${action.event.name} ${JSON.stringify(action.event.context)}`;
```
