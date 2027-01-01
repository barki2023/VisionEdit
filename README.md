# VisionEdit

A cinematic AI video studio powered by open Wan video models. The web application runs separately from GPU inference: develop the app in Codespaces and connect a compatible remote GPU worker for AI generation.

## Current foundation

- Text-to-video and image-to-video workflows for the High Quality profile
- Lite and High Quality model profiles with capability checks
- Prompt, aspect-ratio, resolution, and duration controls
- FastAPI backend with SQLite generation history
- Live generation status polling and video previews
- Delete entries from generation history
- FFmpeg timeline editor: upload up to 8 clips, trim in/out points, arrange them in order, and export MP4
- Preserve or mute original clip audio and adjust its volume
- Add optional background music and adjust its volume
- Add a main title and subtitle with independent top, center, or bottom positioning
- Apply per-clip fade-in/fade-out or use hard cuts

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

## Enable the timeline editor

The editor requires FFmpeg and FFprobe. On Ubuntu-based Codespaces:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg fonts-dejavu-core
ffmpeg -version
ffprobe -version
```

The editor normalizes clips to 720p, 24 fps, and H.264/AAC before joining them. Exports are stored in the app data directory, so keep that directory persistent if you want to retain them. Fade mode applies a short fade-in and fade-out to each clip; it is not a true overlapping crossfade.

## Connect the Wan GPU worker

Set these environment variables in the app environment:

- `WAN_API_URL`: base URL of the GPU worker
- `WAN_API_KEY`: bearer token matching the worker's secret
- `WAN_REQUEST_TIMEOUT`: request timeout in seconds

See [docs/MODEL_PROFILES.md](docs/MODEL_PROFILES.md) for model profile limits and [worker/README.md](worker/README.md) for worker setup.

## API

- `GET /api/health`
- `GET /api/config`
- `POST /api/generations`
- `GET /api/generations`
- `GET /api/generations/{id}`
- `DELETE /api/generations/{id}`
- `POST /api/editor/export`
- `GET /api/editor/exports/{filename}`

## Runtime note

Codespaces is for application development, not Wan inference. Real AI video generation requires a separate compatible NVIDIA GPU worker. The worker build and real GPU inference have not yet been validated on that hardware; do not treat the generator as production-ready until those tests pass.
