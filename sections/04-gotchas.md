# A2UI / ADK Pitfalls and Solutions

All entries below are from production experience building an A2UI image/video agent
with Google ADK, a2ui-agent-sdk, and Veo on Cloud Run.

---

## Quick Lookup Table

| Symptom | Go to |
|---------|-------|
| `thought_signature` 400 error | [#1 thought_signature](#1-thought_signature-400-error) |
| Token count explodes (millions) | [#2 Token overflow](#2-token-overflow-from-base64-in-llm-context) |
| Buttons don't respond at all | [#3 Buttons unresponsive](#3-buttons-unresponsive) |
| `Unrecognized key: createSurface` | [#4 Protocol mismatch](#4-protocol-version-mismatch-v08--v09) |
| `style: null` validation error | [#5 Null fields](#5-null-fields-rejected-by-v09-schema) |
| `literalString` not working | [#6 literalString](#6-literalstring-is-v08-only) |
| Action context missing in backend | [#7 Context not visible](#7-action-context-not-visible-to-llm) |
| `active_ui_version` NOT_SET | [#8 Session state](#8-session-state-not-persisted) |
| "Surface already exists" error | [#9 Surface ID reuse](#9-surface-id-reuse) |
| Original prompt lost between turns | [#10 Prompt lost](#10-original-prompt-lost-between-a2a-invocations) |
| Video polling fails after restart | [#11 Operation lost](#11-video-operation-lost-after-server-restart) |
| `operation.error.code` AttributeError | [#12 Dict vs object](#12-veo-error-is-a-dict-not-an-object) |
| IndentationError after cleanup | [#13 Debug cleanup](#13-indentationerror-after-removing-debug-code) |
| `a2ui-agent-sdk` crashes | [#14 SDK version](#14-a2ui-agent-sdk-024-crash-bug) |
| Video 404 after polling | [#15 URL overwrite](#15-video-404-after-status-poll) |
| `Failed to validate example ... {} is not of type 'array'` | [#16 Example validation](#16-example-validation-crashes-session-init) |
| `No API key provided` on Cloud Run (works locally) | [#17 Vertex AI env var](#17-google_genai_use_vertexai-missing-on-cloud-run) |

---

## #1 thought_signature 400 Error

**Symptom:** `POST /` returns HTTP 400 after the first tool call in a sequence.
Backend logs show `thought_signature` missing.

**Root cause:** ADK 1.26+ regression. The `thought_signature` field (used by
Gemini for thinking budget accounting) is only set on the first function call
part. Subsequent FC parts are missing it, causing Gemini to reject the request.

**Fix:** Patch at the top of `_before_model_callback`:

```python
def _patch_thought_signatures(llm_request):
    first_sig = None
    for content in (llm_request.contents or []):
        for part in (content.parts or []):
            if not hasattr(part, "function_call") or part.function_call is None:
                continue
            sig = getattr(part, "thought_signature", None)
            if sig and first_sig is None:
                first_sig = sig
            elif first_sig and not sig:
                try:
                    object.__setattr__(part, "thought_signature", first_sig)
                except (AttributeError, TypeError):
                    part.__dict__["thought_signature"] = first_sig

def _before_model_callback(callback_context, llm_request):
    _patch_thought_signatures(llm_request)  # ← call first
    ...
```

---

## #2 Token Overflow from base64 in LLM Context

**Symptom:** API call fails with token count in the millions (8M+). Cost spikes.

**Root cause:** `generate_image()` or `generate_video()` returns base64 data
(e.g., `data:image/png;base64,AAAA...`) which gets stored in the conversation
history and re-sent to Gemini on every subsequent turn.

**Fix:** Strip large data URIs before passing to the LLM:

```python
import re

def _strip_large_data(contents):
    """Replace data: URIs with placeholder tokens in LLM context."""
    for content in (contents or []):
        for part in (content.parts or []):
            text = getattr(part, "text", None)
            if text and "data:" in text:
                cleaned = re.sub(
                    r'data:(image|video)/[^;]+;base64,[A-Za-z0-9+/=]{100,}',
                    '[base64 data removed]',
                    text
                )
                try:
                    object.__setattr__(part, "text", cleaned)
                except (AttributeError, TypeError):
                    part.__dict__["text"] = cleaned
```

Call before forwarding to the LLM in `_before_model_callback`.

---

## #3 Buttons Unresponsive

**Symptom:** A2UI buttons render but clicking does nothing. No errors in console.

**Root cause (v0.9):** `MessageProcessor` requires the `actionHandler` in its
constructor. If passed separately or omitted, button clicks are silently dropped.

**Fix:**
```typescript
// Wrong — actionHandler not registered
const processor = new MessageProcessor([catalog]);
processor.onAction = handleAction;  // ← this doesn't work in v0.9

// Correct
const processor = new MessageProcessor([catalog], handleAction);
```

---

## #4 Protocol Version Mismatch (v0.8 ↔ v0.9)

**Symptom:** Console error: `Unrecognized key: createSurface` or buttons render
but actions don't fire.

**Root cause:** Sending v0.9 messages (`createSurface`, `updateComponents`) to a
v0.8 `MessageProcessor`, or using v0.8 message types (`beginRendering`,
`surfaceUpdate`) with a v0.9 processor.

**Fix:** Match processor and message version.

v0.9 imports:
```typescript
import { MessageProcessor } from "@a2ui/lit/v0_9";
import { basicCatalog } from "@a2ui/web_core/v0_9";
import { DynamicStringSchema } from "@a2ui/web_core/v0_9";
```

v0.9 message types: `createSurface`, `updateComponents`, `updateDataModel`.
Do NOT use `beginRendering`, `surfaceUpdate`, or `literalString`.

---

## #5 Null Fields Rejected by v0.9 Schema

**Symptom:** Tool call error: `Validation failed: null is not assignable to string`.

**Root cause:** v0.9 schema does not accept JSON `null` for optional fields.

**Fix:** Omit optional keys entirely instead of setting them to `null`.

```python
# Wrong
{"model": "flash", "style": None}   # serializes to {"model":"flash","style":null}

# Correct
ctx = {"model": "flash"}
if style:
    ctx["style"] = style
```

---

## #6 `literalString` is v0.8 Only

**Symptom:** Button labels show `[object Object]` or raw JSON instead of text.

**Root cause:** `{"literalString": "hello"}` is a v0.8 string wrapper. v0.9
uses plain strings everywhere.

**Fix:**
```json
// Wrong (v0.8 only)
{"id": "lbl", "component": "Text", "text": {"literalString": "hello"}}

// Correct (v0.9)
{"id": "lbl", "component": "Text", "text": "hello"}
```

---

## #7 Action Context Not Visible to LLM

**Symptom:** Backend receives the button click but `context` is empty or missing.

**Root cause:** Action context sent as a separate data field in the A2A message,
not as part of the user text. The LLM only reads the text turn.

**Fix:** Embed context in the text string sent to the backend:

```typescript
async function handleAction(action: any) {
  const name = action.event?.name ?? action.name ?? "";
  const ctx = action.event?.context ?? action.context ?? {};
  // Send as text — the LLM reads this
  await sendMessage(`Selected: ${name} ${JSON.stringify(ctx)}`);
}
```

Backend parses it with:
```python
import re, json
m = re.search(r'\{.*\}', last_user_msg)
ctx = json.loads(m.group()) if m else {}
```

---

## #8 Session State Not Persisted

**Symptom:** `session.state["key"]` is set in a callback but reads as `None`
on the next invocation.

**Root cause:** Direct `session.state` mutation is not persisted to the session
store. State changes must go through `append_event` with `state_delta`.

**Fix:**
```python
from google.adk.events import Event

# Wrong — mutation lost
callback_context.state["active_ui_version"] = "v0.9"

# Correct — persisted via event
event = Event(state_delta={"active_ui_version": "v0.9"})
callback_context.session.append_event(event)
```

---

## #9 Surface ID Reuse

**Symptom:** Second A2UI call fails with `Surface already exists: <id>`.

**Root cause:** Same `surfaceId` used in two successive calls. Each `createSurface`
must use a unique ID.

**Fix:**
```python
import uuid

surface_id = f"img-gen-{uuid.uuid4().hex[:8]}"  # unique every call
```

Never use hardcoded IDs like `"image-gen-001"`.

---

## #10 Original Prompt Lost Between A2A Invocations

**Symptom:** After user clicks a model button, the callback can't find the
original prompt the user typed. `session.state` is empty, `llm_request.contents`
only has the button click text.

**Root cause:** Gemini Enterprise creates a new A2A task per user action,
so `session.id` differs between the initial prompt turn and the button click
turn. Session-scoped state cannot bridge them.

**Fix:** Use a module-level global variable:

```python
_last_user_prompt: str = ""   # module-level

def _before_model_callback(callback_context, llm_request):
    global _last_user_prompt   # ← FIRST line in function

    last_msg = _get_last_user_text(llm_request)
    if last_msg and not last_msg.lower().startswith("selected:"):
        _last_user_prompt = last_msg   # save on any non-action message

    if last_msg.lower().startswith("selected: selectmodel"):
        prompt = _last_user_prompt    # retrieve on button click
        ...
```

Limitation: single-user only. For multi-user, use a per-session-ID dict
keyed by session ID extracted from the A2A task context.

---

## #11 Video Operation Lost After Server Restart

**Symptom:** In-progress video jobs show as pending forever after server restart.
`get_video_status()` raises `ValueError: Operation object not found`.

**Root cause:** The Veo operation object was stored in a Python dict in memory.
It's gone after restart. Only the `operation_name` string was persisted to disk.

**Fix:** Reconstruct the operation ref from the name string:

```python
from google.genai.types import GenerateVideosOperation

def _make_operation_ref(operation_name: str):
    return GenerateVideosOperation(name=operation_name)

def _poll_video_status_sync(job_id: str, operation_name: str):
    stored_op = _video_jobs.get(job_id, {}).get("operation")
    if stored_op is not None:
        operation = client.operations.get(stored_op)
    else:
        # Fallback: reconstruct from persisted operation_name
        op_ref = _make_operation_ref(operation_name)
        operation = client.operations.get(op_ref)
    ...
```

Persist `operation_name` (a string) to disk — do not try to pickle the operation object.

---

## #12 Veo Error is a Dict, Not an Object

**Symptom:** `AttributeError: 'dict' object has no attribute 'code'` when
checking Veo operation error status.

**Root cause:** Veo API occasionally returns `operation.error` as a plain dict
instead of a proto object. Accessing `.code` raises `AttributeError`.

**Fix:** Check the type before attribute access:

```python
err = operation.error
if err:
    err_code = err.get("code") if isinstance(err, dict) else getattr(err, "code", None)
    if err_code:
        err_msg = err.get("message") if isinstance(err, dict) else getattr(err, "message", str(err))
        return {"status": "failed", "error": err_msg}
```

---

## #13 IndentationError After Removing Debug Code

**Symptom:** Server fails to start with `IndentationError: expected an indented
block after 'else' statement on line N`.

**Root cause:** Removed a debug `print()` that was the only statement in an
`else:` block, leaving an empty `else:` with no body.

**Fix:** After removing debug prints, always scan for empty control flow blocks:

```python
# This breaks after removing the print
if condition:
    do_something()
else:
    # print("[DBG] ...")  ← was here, now removed
    pass  # ← add pass if the else is needed, or remove the else entirely
```

Always review the full diff before committing debug cleanup.

---

## #14 a2ui-agent-sdk 0.2.4 Crash Bug

**Symptom:** Server crashes on startup or on first A2UI tool call with an
internal error in the SDK.

**Root cause:** `a2ui-agent-sdk==0.2.4` introduced a regression.

**Fix:** Pin to 0.2.1 in `pyproject.toml`:

```toml
[project]
dependencies = [
    "a2ui-agent-sdk==0.2.1",
    ...
]
```

Check the release notes before upgrading past 0.2.1.

---

## #15 Video 404 After Status Poll

**Symptom:** `GET /video/{job_id}` returns 404 even though polling shows
`status: done`.

**Root cause:** The status polling code was overwriting `job["video_url"]`
with the HTTP URL (`/video/{job_id}`) instead of keeping the base64 data URI.
The video serving endpoint then found an HTTP URL instead of base64, and
returned 404.

**Fix:** In `get_video_status()`, do not overwrite `video_url` when updating
status. Keep the base64 data URI as-is; derive the HTTP URL only at serve time:

```python
# In get_video_status — do NOT do this:
job["video_url"] = f"/video/{job_id}"  # ← overwrites base64 with HTTP URL

# In video_status_handler — derive HTTP URL from the presence of base64:
stored = job.get("video_url", "")
response_url = f"/video/{job_id}" if stored.startswith("data:") else stored
```

---

## #16 Example Validation Crashes Session Init

**Symptom:** First request to the deployed agent fails with:
```
Failed to validate example .../examples/image_video_catalog/0.8/image_result.json:
Validation failed: {} is not of type 'array'
```

**Root cause:** `agent_executor.py` calls `schema_manager.load_examples(catalog, validate=True)`
during session initialization. The SDK's validator checks v0.8 example files against
the catalog JSON schema, but the v0.8 example format (`beginRendering`, `surfaceUpdate`)
doesn't match what the schema expects, causing a `ValueError` that crashes the session
before the first LLM call.

**Fix:** Change `validate=True` to `validate=False` in the `load_examples` call in
`agent_executor.py`. Example payloads are hints for the LLM, not live UI messages —
actual A2UI payload validation already happens separately in `send_a2ui_json_to_client`.

```python
# Wrong — crashes if examples don't match the catalog schema exactly
examples = schema_manager.load_examples(a2ui_catalog, validate=True)

# Correct — loads examples without strict schema validation
examples = schema_manager.load_examples(a2ui_catalog, validate=False)
```

---

## #17 `GOOGLE_GENAI_USE_VERTEXAI` Missing on Cloud Run

**Symptom:** Agent works perfectly locally but on Cloud Run returns:
```
No API key was provided. Please pass a valid API key.
Learn how to create an API key at https://ai.google.dev/gemini-api/docs/api-key.
```

**Root cause:** Locally, `GOOGLE_GENAI_USE_VERTEXAI=true` is set in `.env` or shell.
Without it, the `google-genai` SDK defaults to Gemini API (requires API key) instead
of Vertex AI (uses service account auth). Cloud Run deployments only have the env vars
explicitly passed in `--set-env-vars` — `.env` files are not read.

**Fix:** Add `GOOGLE_GENAI_USE_VERTEXAI=true` to the `--set-env-vars` in the deploy
command. Also verify `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION=global` are set.

```bash
gcloud run deploy my-agent \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=my-project,GOOGLE_CLOUD_LOCATION=global,GOOGLE_GENAI_USE_VERTEXAI=true"
```

In a Makefile:
```makefile
deploy:
    gcloud run deploy my-agent \
        --set-env-vars "GOOGLE_CLOUD_PROJECT=$(GOOGLE_CLOUD_PROJECT),GOOGLE_CLOUD_LOCATION=global,GOOGLE_GENAI_USE_VERTEXAI=true"
```

The service account attached to the Cloud Run service must have `roles/aiplatform.user`
to call Vertex AI — no API key needed when `GOOGLE_GENAI_USE_VERTEXAI=true`.
