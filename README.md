# VisionEdit

A cinematic AI video studio powered by open Wan video models. VisionEdit separates the web application from GPU inference: the app can run in Codespaces or a normal web host, while a remote GPU worker runs the selected model.

## Current foundation

- Text-to-video and image-to-video workflows (High Quality profile)
- Lite and High Quality model profiles
- Prompt, aspect-ratio, resolution, and duration controls
- FastAPI backend with SQLite generation history
- Saved model/settings metadata for each generation
- Live job status polling and progress display
- In-page generated-video playback and download link
- Delete entries from generation history (does not delete worker output files)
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

- `WAN_API_URL`: base URL of the GPU worker
- `WAN_API_KEY`: bearer token matching the worker's secret
- `WAN_REQUEST_TIMEOUT`: request timeout in seconds

See [docs/MODEL_PROFILES.md](docs/MODEL_PROFILES.md) for the model profile limits and [worker/README.md](worker/README.md) for the separate GPU worker setup.

## API

- `GET /api/health`
- `GET /api/config`
- `POST /api/generations`
- `GET /api/generations`
- `GET /api/generations/{id}`
- `DELETE /api/generations/{id}`

## Important runtime note

Codespaces is for application development, not Wan inference. Real video generation requires a separate compatible NVIDIA GPU worker. The worker build and real GPU inference still need to be validated on that hardware before production use.
