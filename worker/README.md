# VisionEdit Wan 2.2 Worker

This is the remote GPU service expected by the VisionEdit backend.

## Requirements

- NVIDIA GPU with at least 24 GB VRAM for the official single-GPU 720p TI2V-5B workflow.
- Persistent storage mounted at `/models` with at least 50 GB recommended. The required model weights are approximately 34.2 GB before generated videos and filesystem overhead.
- A private `WAN_API_KEY` environment secret.
- Wan 2.2 model weights downloaded to `/models/Wan2.2-TI2V-5B`.

## Runtime configuration

Set these environment variables in the worker host:

- `WAN_API_KEY`: required bearer token shared with VisionEdit as `WAN_API_KEY`.
- `MODEL_DIR`: model directory (default shown above).
- `OUTPUT_DIR`: persistent output directory.
- `MAX_UPLOAD_MB`: optional image upload limit.

The worker exposes `GET /health`, `POST /v1/generations`, `GET /v1/generations/{id}`, and `GET /outputs/{filename}`.

The health endpoint reports `ready` only when the GPU is detected, the Wan inference code exists, and all five required weight files are present. It is safe to call without an API key; generation and job-status endpoints require the bearer key.

## Current MVP limits

- 720p only.
- 16:9 and 9:16 only.
- Up to 5 seconds per generation.
- One inference process at a time to avoid competing for GPU memory.
- One worker process and in-memory job tracking; restart clears job state.
- Progress is queued/processing/completed/failed; detailed step progress is not yet reported.

The official Wan 2.2 TI2V-5B command uses `--task ti2v-5B`, `--offload_model True`, `--convert_model_dtype`, and `--t5_cpu`. Frame count must be 4n+1. Check the upstream Wan 2.2 README before changing inference flags.

## Important

Do not deploy this worker on paid hardware until the owner has reviewed the price and explicitly approved it. The Docker image is a deployment scaffold, not proof that a specific host's GPU, storage, or CUDA environment is compatible.

## Download model weights

The Docker image intentionally does not bundle the multi-gigabyte model weights.
Attach a persistent volume to the worker and mount it at `/models`, then run
this once inside the worker container:

```bash
python /app/download_model.py
```

The downloader fetches the required model weights and tokenizer files, while skipping example images and other non-inference assets. The required model weights are approximately 34.2 GB; allow at least 50 GB for the model, generated outputs, and overhead.

The repository is public, so a Hugging Face token is not required for this
download. Keep the volume attached between restarts; otherwise the weights
must be downloaded again. Check the host's storage and download limits before
starting. The download script uses the public
`Wan-AI/Wan2.2-TI2V-5B` repository by default.
