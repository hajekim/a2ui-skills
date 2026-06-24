# A2UI Development Methodology

## 1. A2UI v0.9 Protocol Structure

A2UI messages are JSON arrays sent via the `send_a2ui_json_to_client` tool.
Every UI update requires at minimum two messages in sequence.

### createSurface
```json
{
  "type": "createSurface",
  "version": "v0.9",
  "surfaceId": "model-sel-abc123",
  "catalogId": "https://a2ui.org/specification/v0_9/basic_catalog.json"
}
```

Generate unique surface IDs in Python:
```python
import uuid
surface_id = f"model-sel-{uuid.uuid4().hex[:8]}"
```

### updateComponents
```json
{
  "type": "updateComponents",
  "version": "v0.9",
  "surfaceId": "model-sel-abc123",
  "components": [
    {
      "id": "root",
      "component": "Column",
      "children": ["btn-flash", "btn-pro"]
    },
    {
      "id": "btn-flash",
      "component": "Button",
      "children": ["btn-flash-label"],
      "action": {
        "event": {
          "name": "selectModel",
          "context": {"model": "flash"}
        }
      }
    },
    {
      "id": "btn-flash-label",
      "component": "Text",
      "text": "⚡ Flash (빠름)"
    },
    {
      "id": "btn-pro",
      "component": "Button",
      "children": ["btn-pro-label"],
      "action": {
        "event": {
          "name": "selectModel",
          "context": {"model": "pro"}
        }
      }
    },
    {
      "id": "btn-pro-label",
      "component": "Text",
      "text": "✨ Pro (고품질)"
    }
  ]
}
```

### v0.8 vs v0.9 Key Differences

| Feature | v0.8 | v0.9 |
|---------|------|------|
| Surface create | `beginRendering` | `createSurface` |
| Surface update | `surfaceUpdate` | `updateComponents` |
| String literals | `{"literalString": "hello"}` | `"hello"` (plain string) |
| Button action | `action.name`, `action.context` | `action.event.name`, `action.event.context` |
| MessageProcessor | `new MessageProcessor([catalog])` | `new MessageProcessor([catalog], actionHandler)` |
| Null optional fields | OK to pass `null` | Omit the key entirely |

---

## 2. ADK `_before_model_callback` Pattern

Intercept the LLM call and return a deterministic `LlmResponse` when the next step is known. Avoids LLM latency and hallucination for button-driven flows.

```python
import uuid, json, re
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

_last_user_prompt: str = ""  # module-level — survives across A2A invocations

def _before_model_callback(callback_context, llm_request: LlmRequest) -> LlmResponse | None:
    global _last_user_prompt  # Must be FIRST line — before any read/write

    # Extract last user message
    last_user_msg = ""
    if llm_request.contents:
        for part in reversed(llm_request.contents[-1].parts or []):
            text = getattr(part, "text", None)
            if text:
                last_user_msg = text.strip()
                break

    # Save non-action messages as the original prompt
    if last_user_msg and not last_user_msg.lower().startswith("selected:"):
        _last_user_prompt = last_user_msg

    # Handle button clicks
    if last_user_msg.lower().startswith("selected: selectmodel"):
        m = re.search(r'\{.*\}', last_user_msg)
        ctx = json.loads(m.group()) if m else {}
        model = ctx.get("model", "flash")

        surface_id = f"style-sel-{uuid.uuid4().hex[:8]}"
        a2ui_payload = json.dumps(_build_style_buttons_v0_9(surface_id, model))

        return LlmResponse(content=types.Content(
            role="model",
            parts=[
                types.Part(text="스타일을 선택해주세요."),
                types.Part.from_function_call(
                    name="send_a2ui_json_to_client",
                    args={"a2ui_json": a2ui_payload}
                )
            ]
        ))

    return None  # Let the LLM handle everything else
```

**Why module-level global for prompt storage?**
A2A sessions don't persist `session.state` across separate task invocations.
A module-level variable survives for the lifetime of the server process — reliable for single-user local/demo deployments.

**`global` declaration rule:**
`global _var` must be the very first line in the function, before any read or write.
Python raises `SyntaxError: name '_var' is assigned to before global declaration` otherwise.

### Returning LlmResponse with function call

To return both a text message and a tool call in one deterministic response:

```python
return LlmResponse(content=types.Content(
    role="model",
    parts=[
        types.Part(text="Brief message to user."),
        types.Part.from_function_call(
            name="tool_name",
            args={"arg_key": "arg_value"}
        )
    ]
))
```

### ADK 1.26+ thought_signature patch

ADK 1.26+ introduced a regression where `thought_signature` is only set on the
first function call in a sequence. Without it, subsequent calls return HTTP 400.
Patch at the top of `_before_model_callback`:

```python
def _patch_thought_signatures(llm_request: LlmRequest) -> None:
    """Propagate thought_signature from first FC part to all FC parts."""
    first_sig = None
    for content in (llm_request.contents or []):
        for part in (content.parts or []):
            fc = getattr(part, "function_call", None)
            if fc is None:
                continue
            sig = getattr(part, "thought_signature", None)
            if sig and first_sig is None:
                first_sig = sig
            elif first_sig and not sig:
                try:
                    object.__setattr__(part, "thought_signature", first_sig)
                except (AttributeError, TypeError):
                    part.__dict__["thought_signature"] = first_sig
```

Call `_patch_thought_signatures(llm_request)` at the start of `_before_model_callback`.

---

## 3. Custom Lit Components (A2UI v0.9 Frontend)

### Minimal component

```typescript
// src/components/image-result.ts
import { html, css } from "lit";
import { customElement } from "lit/decorators.js";
import { z } from "zod";
import { A2uiLitElement, A2uiController } from "@a2ui/lit/v0_9";
import { DynamicStringSchema } from "@a2ui/web_core/v0_9";

export const ImageResultApi = {
  name: "ImageResult",
  schema: z.object({
    imageUrl: DynamicStringSchema.optional(),   // ← NOT z.string()
    modelUsed: DynamicStringSchema.optional(),
    promptText: DynamicStringSchema.optional(),
  }),
};
export const A2uiImageResult = { ...ImageResultApi, tagName: "image-result" };

@customElement("image-result")
export class ImageResult extends A2uiLitElement<typeof ImageResultApi> {
  protected createController() {
    return new A2uiController(this, ImageResultApi);
  }

  override render() {
    const { imageUrl, modelUsed, promptText } = this.controller?.props ?? {};
    if (!imageUrl) return html`<div>No image</div>`;
    return html`
      <div>
        <img src=${imageUrl} style="max-width:100%" />
        ${modelUsed ? html`<span>${modelUsed}</span>` : ""}
        ${promptText ? html`<p>${promptText}</p>` : ""}
      </div>
    `;
  }
}
```

**Critical**: Use `DynamicStringSchema` / `DynamicBooleanSchema` from `@a2ui/web_core/v0_9`.
Plain `z.string()` causes prop binding to fail silently — no error, props just stay undefined.

### Registering in extendedCatalog

```typescript
// src/catalog.ts
import { basicCatalog } from "@a2ui/web_core/v0_9";
import { A2uiImageResult } from "./components/image-result";

export const extendedCatalog = {
  ...basicCatalog,
  id: "https://a2ui.org/specification/v0_9/basic_catalog.json",
  components: {
    ...basicCatalog.components,
    ImageResult: A2uiImageResult,
  },
};
```

### Auto-polling component

For components that track async backend jobs:

```typescript
@customElement("video-player")
export class VideoPlayer extends A2uiLitElement<typeof VideoPlayerApi> {
  @state() accessor _polledUrl = "";
  private _timer?: number;

  override connectedCallback() {
    super.connectedCallback();
    this._startPolling();
  }

  override disconnectedCallback() {
    super.disconnectedCallback();
    clearInterval(this._timer);
  }

  override updated() {
    const jobId = this.controller?.props?.jobId ?? "";
    if (jobId && !this._polledUrl) this._startPolling();
  }

  private _startPolling() {
    if (this._timer) return;
    const jobId = this.controller?.props?.jobId ?? "";
    if (!jobId) return;
    this._timer = window.setInterval(() => this._poll(jobId), 5000);
  }

  private async _poll(jobId: string) {
    const r = await fetch(`/video/status/${jobId}`);
    if (!r.ok) return;
    const data = await r.json();
    if (data.status === "done" && data.video_url) {
      this._polledUrl = data.video_url;
      clearInterval(this._timer);
      this.requestUpdate();
    }
  }
}
```

---

## 4. MessageProcessor v0.9 Pattern

```typescript
// src/app.ts
import { MessageProcessor } from "@a2ui/lit/v0_9";
import { extendedCatalog } from "./catalog";

// actionHandler goes in the constructor — not set separately
const processor = new MessageProcessor(
  [extendedCatalog],
  async (actionPayload) => {
    await handleAction(actionPayload);
  }
);

async function handleAction(action: any) {
  // v0.9 uses action.event.name; v0.8 fallback uses action.name
  const name = action.event?.name ?? action.name ?? "";
  const context = action.event?.context ?? action.context ?? {};

  // Embed context in the text message — backend reads it as plain text
  const actionText = `Selected: ${name} ${JSON.stringify(context)}`;
  await sendMessage(actionText);
}

// Process incoming A2A response chunks
async function onMessage(chunk: any) {
  await processor.processMessage(chunk);
}
```

**Why embed context in text?**
The A2A protocol passes user turns as text. A separate data field in the action
payload is not visible to the LLM backend. Embedding `{"model":"flash"}` in the
text string makes it readable when the backend parses `llm_request.contents`.

---

## 5. Workflow Design Patterns

### Multi-step UI (model → style → generate)

Each step sends a new A2UI surface with unique `surfaceId`:

```
User types prompt
  → LLM: show model buttons (Flash / Pro)
  → User clicks Flash
  → _before_model_callback: show style buttons (8 styles + no-style)
  → User clicks "Anime"
  → _before_model_callback or LLM: call generate_image(prompt, "flash", "anime")
  → System: deterministic ImageResult surface
```

Key: each `"Selected: actionName {...}"` message carries the full context needed
for that step. Don't rely on the LLM remembering earlier clicks.

### Style auto-detection

Skip the style step when the user's prompt already names a style:

```python
_STYLE_KEYWORDS = {
    "photorealistic": "photorealistic", "photo realistic": "photorealistic",
    "realistic": "photorealistic",
    "anime": "anime", "animation": "anime", "cartoon": "anime",
    "watercolor": "watercolor", "수채화": "watercolor",
    "oil painting": "oil_painting", "유화": "oil_painting",
    "digital art": "digital_art", "디지털 아트": "digital_art",
    "minimalist": "minimalist", "minimal": "minimalist", "미니멀": "minimalist",
    "cyberpunk": "cyberpunk", "사이버펑크": "cyberpunk",
    "fantasy": "fantasy", "판타지": "fantasy",
}

def _detect_style(text: str) -> str | None:
    lower = text.lower()
    for keyword, style in _STYLE_KEYWORDS.items():
        if keyword in lower:
            return style
    return None
```

In `_before_model_callback`, when `selectmodel` is received:
1. Check `_detect_style(_last_user_prompt)`
2. If found → skip style buttons, call `generate_image` directly
3. If not found → show 8 style buttons as normal

### Deterministic vs LLM-driven responses

| Use `_before_model_callback` (deterministic) | Use LLM |
|---------------------------------------------|---------|
| Button click → fixed next UI step | User typed free-form text |
| Show style selection after model click | Decide intent from ambiguous input |
| Show ImageResult after generate_image | Enhance/translate the user's prompt |
| Show VideoPlayer after generate_video | Compose multi-tool workflows |

Return `None` from the callback to let the LLM handle the turn.
