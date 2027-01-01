# VisionEdit

A cinematic AI video studio powered by **Wan-AI/Wan2.2-TI2V-5B**. VisionEdit separates the web application from GPU inference: the app runs in Codespaces or a normal web host, while a remote GPU worker runs Wan 2.2.

## Current foundation

- Text-to-video and image-to-video workflows
- Prompt, aspect-ratio, resolution, and duration controls
- FastAPI backend with SQLite generation history
- Remote GPU worker adapter (no model weights downloaded into Codespaces)
- Job status polling and generated-video links
- Cinematic responsive interface

## Run the application

Use Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open port **8000** in the Codespaces Ports panel.

The interface and API can be previewed before a GPU worker is connected. Generation requests will return a clear configuration error until `WAN_API_URL` points to a ready GPU worker. The backend checks the worker's live health endpoint; a configured URL alone does not mean GPU inference is available.

## Connect the Wan GPU worker

Set these environment variables in the app environment:

- `WAN_API_URL`: base URL of the GPU worker, for example `https://your-worker.example.com`
- `WAN_API_KEY`: required bearer token; it must match the worker's secret
- `WAN_REQUEST_TIMEOUT`: request timeout in seconds

VisionEdit expects the worker to implement this HTTP contract:

### Submit a generation

`POST /v1/generations` as multipart form data:

- `prompt` (string)
- `mode` (`text-to-video` or `image-to-video`)
- `aspect_ratio` (`16:9` or `9:16`)
- `resolution` (`720p` only)
- `duration_seconds` (integer)
- `image` (optional uploaded image; required for image-to-video)

Return JSON such as:

```json
{"id":"worker-job-123","status":"queued"}
```

### Check a generation

`GET /v1/generations/{id}` returns:

```json
{
  "status": "processing",
  "progress": 42,
  "video_url": null,
  "error": null
}
```

Allowed statuses: `queued`, `processing`, `completed`, `failed`. When completed, provide a reachable `video_url`.

## Deploy the GPU worker

See [worker/README.md](worker/README.md) for the Docker Compose deployment guide. The worker requires a compatible NVIDIA GPU, NVIDIA Container Toolkit, persistent model storage, and a private `WAN_API_KEY`. Do not download the model into Codespaces: Codespaces does not provide the required NVIDIA GPU for inference.

## Important model/runtime note

The Wan 2.2 5B model needs a suitable GPU environment. Codespaces is for application development, not model inference. The remote worker is a separate deployment and must be configured before real video generation can run.

## API

- `GET /api/health`
- `GET /api/config`
- `POST /api/generations`
- `GET /api/generations`
- `GET /api/generations/{id}`

## Repository structure

```
backend/
  config.py
  database.py
  main.py
  wan_client.py
frontend/
  index.html
  styles.css
  app.js
requirements.txt
.env.example
```
