# VisionEdit — AI Video Generator

VisionEdit is an AI video-generation web app built around open Wan video models. The Codespaces app handles the interface, generation requests and history. A separate compatible NVIDIA GPU environment runs the actual AI model.

## Core features

- Text-to-video generation with a written prompt.
- Image-to-video generation with a reference image (Wan 2.2 profile).
- Wan 2.1 Lite and Wan 2.2 High Quality model profiles.
- Model capability and GPU-worker readiness checks.
- Live job status, generated video previews, and downloads.
- Saved generation history.

## Run the web app in GitHub Codespaces

Use Python 3.10+:

    python -m venv .venv
    source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

Open port 8000 in the Codespaces Ports panel.

## First free GPU inference test: Google Colab

Use the Colab-specific notebook:

- [Open the notebook in Colab](https://colab.research.google.com/github/barki2023/VisionEdit/blob/main/colab/visionedit_wan21_lite.ipynb)
- [Notebook source in GitHub](colab/visionedit_wan21_lite.ipynb)

Choose Runtime → Change runtime type → T4 GPU if available, then run the notebook cells from top to bottom. It downloads the public Wan 2.1 T2V-1.3B model (approximately 17.6 GB), tests text-to-video at 480p, and saves an MP4 under /content/visionedit_outputs/.

Colab free GPU access is limited and not guaranteed. Hardware assignment and usage limits vary, sessions are temporary, and Google warns that some content-generation workflows can have their runtimes terminated. This notebook runs model inference in notebook cells; it does not start a public web UI or API server. Read the [official Colab FAQ](https://research.google.com/colaboratory/faq.html).

Kaggle notebook files remain in [kaggle/](kaggle/) as an alternative, but Kaggle GPU access was not selectable in the account/session used for the first attempt.

## Connect a persistent AI generation worker

For a separate always-on GPU host, the web app uses these environment variables:

- WAN_API_URL: reachable base URL of the worker.
- WAN_API_KEY: bearer key matching the worker's configured key.
- WAN_REQUEST_TIMEOUT: HTTP request timeout in seconds.

See [worker/README.md](worker/README.md) for GPU-worker setup and [docs/MODEL_PROFILES.md](docs/MODEL_PROFILES.md) for model capability notes.

## API

- GET /api/health
- GET /api/config
- POST /api/generations
- GET /api/generations
- GET /api/generations/{id}
- DELETE /api/generations/{id}

## Important status

The web app and worker integration are implemented, but no end-to-end inference has yet been verified. The Colab notebook is an unvalidated proof of concept: model download, GPU compatibility and real inference still need to be tested in a live session. Do not treat the product as production-ready until that test succeeds.

Codespaces is the development environment, not the GPU inference host. Do not enable paid GPU billing without the account owner's/guardian's approval.