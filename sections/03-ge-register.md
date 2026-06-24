# Gemini Enterprise Registration

## Overview

```
Local agent
  → Docker image (frontend + backend bundled)
  → Cloud Run service (--no-allow-unauthenticated)
  → Gemini Enterprise registration via Discovery Engine API
```

---

## 1. Dockerfile Pattern (Single-Service Bundle)

Build the frontend and embed it in the backend image:

```dockerfile
# Stage 1: Build frontend
FROM node:20-slim AS frontend-builder
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm install
COPY frontend ./
RUN npx vite build

# Stage 2: Backend with bundled frontend
FROM python:3.12-slim
RUN pip install --no-cache-dir uv==0.8.13
WORKDIR /code
COPY pyproject.toml uv.lock* ./
COPY app ./app
COPY --from=frontend-builder /frontend/dist ./frontend/dist
RUN uv sync --frozen
EXPOSE 8080
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
```

The backend's `main.py` serves the built frontend for GET requests:
```python
from starlette.staticfiles import StaticFiles
from pathlib import Path

_frontend_dist = Path(__file__).parent.parent / "frontend" / "dist"
if _frontend_dist.is_dir():
    app.routes.append(Mount("/", app=StaticFiles(directory=str(_frontend_dist), html=True)))
```

---

## 2. Cloud Run Deployment

```bash
gcloud run deploy my-agent-name \
  --source . \
  --region asia-northeast3 \
  --memory 4Gi \
  --no-allow-unauthenticated \
  --service-account=my-sa@my-project.iam.gserviceaccount.com \
  --set-env-vars "GOOGLE_CLOUD_PROJECT=my-project,GOOGLE_CLOUD_LOCATION=global,GOOGLE_GENAI_USE_VERTEXAI=true"
```

The service account needs these roles:
- `roles/aiplatform.user` — Vertex AI model access
- `roles/storage.objectViewer` — if reading from GCS

---

## 3. Verify Agent Card

The agent card must be reachable with authentication:

```bash
ID_TOKEN=$(gcloud auth print-identity-token)

curl -s https://my-agent-xxx.run.app/.well-known/agent.json \
  -H "Authorization: Bearer $ID_TOKEN" | python3 -m json.tool
```

Confirm the response has `capabilities`, `skills`, and `name` fields.

Before registering, add the `url` field (required by Gemini Enterprise):
```json
{
  "name": "My Agent",
  "url": "https://my-agent-xxx.run.app",
  "capabilities": { ... }
}
```

---

## 4. Register via Discovery Engine API

Save this as `register_agent.py` and run it:

```python
#!/usr/bin/env python3
"""Register a Cloud Run A2A agent with Gemini Enterprise."""
import urllib.request, json, subprocess, sys

SERVICE_URL = "https://my-agent-xxx.run.app"   # ← Your Cloud Run URL
GE_APP_ID = "n26-unified_1234567890"           # ← Your Gemini Enterprise App ID
PROJECT = "my-project"                          # ← Your GCP project ID

# Step 1: Fetch agent card using identity token (Cloud Run auth)
id_token = subprocess.check_output(
    ["gcloud", "auth", "print-identity-token"]
).decode().strip()

req = urllib.request.Request(
    f"{SERVICE_URL}/.well-known/agent.json",
    headers={"Authorization": f"Bearer {id_token}"}
)
try:
    card = json.loads(urllib.request.urlopen(req).read())
except urllib.error.HTTPError as e:
    print(f"Failed to fetch agent card: {e.code} {e.read().decode()}")
    sys.exit(1)

card["url"] = SERVICE_URL  # Required field for Gemini Enterprise

# Step 2: Register via Discovery Engine API using access token (OAuth2)
access_token = subprocess.check_output(
    ["gcloud", "auth", "print-access-token"]
).decode().strip()

body = json.dumps({
    "displayName": card["name"],
    "description": card.get("description", ""),
    "a2aAgentDefinition": {
        "jsonAgentCard": json.dumps(card)
    }
}).encode()

url = (
    "https://discoveryengine.googleapis.com/v1alpha"
    f"/projects/{PROJECT}/locations/global"
    "/collections/default_collection"
    f"/engines/{GE_APP_ID}/assistants/default_assistant/agents"
)

req2 = urllib.request.Request(url, data=body, method="POST", headers={
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json",
})
try:
    result = json.loads(urllib.request.urlopen(req2).read())
    print(f"Registered: {result['name']}")
    print(f"State: {result['state']}")   # Should be ENABLED
except urllib.error.HTTPError as e:
    print(f"Registration failed: {e.code} {e.read().decode()}")
    sys.exit(1)
```

**Important**: Use `print-identity-token` for Cloud Run, but `print-access-token`
for the Discovery Engine API. They are different token types (OIDC vs OAuth2).

---

## 5. IAM: Allow Gemini Enterprise to Invoke Cloud Run

```bash
PROJECT_NUMBER=$(gcloud projects describe my-project --format="value(projectNumber)")
AGENTSPACE_SA="service-${PROJECT_NUMBER}@gcp-sa-agentspace.iam.gserviceaccount.com"

gcloud run services add-iam-policy-binding my-agent-name \
  --region=asia-northeast3 \
  --member="serviceAccount:${AGENTSPACE_SA}" \
  --role="roles/run.invoker"
```

**If the service account doesn't exist:**
The Agentspace SA is created automatically when Agentspace is first activated
in the project. If it's missing, open Cloud Console → IAM → find the principal
Gemini Enterprise uses for your project, and grant it `roles/run.invoker` on
the Cloud Run service.

---

## 6. Verify Registration

List all registered agents:

```bash
ACCESS_TOKEN=$(gcloud auth print-access-token)

curl -s \
  "https://discoveryengine.googleapis.com/v1alpha/projects/my-project/locations/global/collections/default_collection/engines/YOUR_APP_ID/assistants/default_assistant/agents" \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  | python3 -m json.tool
```

Look for your agent with `"state": "ENABLED"`.

To delete a registered agent (to re-register with changes):

```bash
AGENT_ID="1234567890"  # The numeric ID from the registration response

curl -s -X DELETE \
  "https://discoveryengine.googleapis.com/v1alpha/projects/my-project/locations/global/collections/default_collection/engines/YOUR_APP_ID/assistants/default_assistant/agents/${AGENT_ID}" \
  -H "Authorization: Bearer $ACCESS_TOKEN"
```
