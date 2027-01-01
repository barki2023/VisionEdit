# VisionEdit — AI Video Generator

VisionEdit is an AI video-generation web app built around open Wan video models. The Codespaces app handles the interface, generation requests and history. A separate compatible NVIDIA GPU worker runs the actual AI model.

## Core features

- Text-to-video generation with a written prompt.
- Image-to-video generation with a reference image (Wan 2.2 profile).
- Wan 2.1 Lite and Wan 2.2 High Quality model profiles.
- Model capability and GPU-worker readiness checks.
- Live job status, generated video previews, and downloads.
- Saved generation history.

## Run the web app in GitHub Codespaces

Use Python 3.10+:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open port **8000** in the Codespaces Ports panel.

## Connect the AI generation worker

The web app does not run large video models inside Codespaces. It sends generation jobs to a separate GPU worker.

Set these variables in the app environment:

- `WAN_API_URL`: reachable base URL of the worker.
- `WAN_API_KEY`: bearer key matching the worker's configured key.
- `WAN_REQUEST_TIMEOUT`: HTTP request timeout in seconds.

See [worker/README.md](worker/README.md) for GPU-worker setup and [docs/MODEL_PROFILES.md](docs/MODEL_PROFILES.md) for the model capability notes.

## API

- `GET /api/health`
- `GET /api/config`
- `POST /api/generations`
- `GET /api/generations`
- `GET /api/generations/{id}`
- `DELETE /api/generations/{id}`

## Important status

The web app and worker integration are implemented, but this repository has not yet completed an end-to-end generation test on a compatible GPU. The model download, Docker build and real inference still need validation on that hardware. Do not treat generation as production-ready until those tests pass.

Codespaces is the development environment, not the GPU inference host. Do not enable paid GPU billing without the account owner's/guardian's approval.
