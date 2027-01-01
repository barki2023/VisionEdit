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
- FFmpeg-based timeline editor: upload up to 8 clips, set in/out points, concatenate and export MP4\n- Cinematic responsive interface

## Run the application

Use Python 3.10+.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open port **8000** in the Codespaces Ports panel.\n\n### Enable the timeline editor\n\nThe timeline editor needs the FFmpeg command-line program on the app server. In Ubuntu-based Codespaces, install it with:\n\n```bash\nsudo apt-get update && sudo apt-get install -y ffmpeg\nffmpeg -version\n```\n\nThe editor currently exports silent 720p MP4 files: it trims clips, normalizes their dimensions and frame rate, then joins them. Original clip audio, music, text overlays and transitions are not included in this first editing release. Exported files are stored under the app data directory; keep that directory persistent if you want to retain exports.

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
- `DELETE /api/generations/{id}`\n- `POST /api/editor/export` (multipart: repeated `clips` files and a `trims` JSON array)\n- `GET /api/editor/exports/{filename}`

## Important runtime note

Codespaces is for application development, not Wan inference. Real video generation requires a separate compatible NVIDIA GPU worker. The worker build and real GPU inference still need to be validated on that hardware before production use.

### Timeline editor extras

The timeline export can preserve or mute original clip audio, mix an optional background audio track, add an on-screen title, and apply fade-in/fade-out on each clip or hard cuts. Audio levels are independently adjustable. The title overlay uses the DejaVu Sans font. On Ubuntu/Codespaces install the editor dependencies with:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg fonts-dejavu-core
```

Music is looped to cover the selected timeline and mixed with original clip audio at the selected levels. Clips without an audio stream are handled with a silent audio track so they can still be joined consistently.
