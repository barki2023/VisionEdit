# VisionEdit Wan 2.2 Worker

This is the remote GPU service expected by the VisionEdit backend. The frontend and backend can run in Codespaces; Wan inference needs a separate compatible NVIDIA GPU host.

## Hardware and storage

- NVIDIA GPU with at least 24 GB VRAM for the official single-GPU 720p TI2V-5B workflow.
- NVIDIA driver and NVIDIA Container Toolkit compatible with the container's CUDA runtime.
- Linux host with Docker Engine and Docker Compose v2.
- Persistent storage: allow at least 50 GB. The selected model weights are approximately 34.2 GB before outputs and filesystem overhead.

Do not assume a free notebook or Codespaces environment provides a usable GPU. This worker checks readiness and refuses generation requests if the GPU or required model files are missing.

## Configure and start

From the repository root:

```bash
cd worker
cp .env.example .env
```

Edit `.env` and replace `WAN_API_KEY` with a long random secret. Keep this file private; never commit it or paste it into chat. Set the same value as `WAN_API_KEY` in the VisionEdit backend environment. Set `WAN_API_URL` in the backend to the worker's reachable base URL.

Check the host first from the `worker` directory:

```bash
chmod +x check_host.sh
./check_host.sh
```

The preflight checks for an NVIDIA GPU, at least 24 GB VRAM, Docker Compose v2, and at least 50 GB free disk. It does not download model files or prove that inference will work. It also never prints the contents of your `.env` file.

Build and start the worker:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f wan-worker
```

The image installs Wan 2.2 and its Python dependencies. FlashAttention compilation can take time and may fail if the host/container toolchain is incompatible. The Dockerfile is a starting configuration; validate it on the target GPU host before relying on it.

## Download model weights

The model weights are not bundled into the image. The Compose file persists them in `worker/models`. Once the container image has built, run:

```bash
docker compose run --rm wan-worker python /app/download_model.py
```

Allow the download to finish; it requires roughly 34.2 GB of model files. Do not delete the `models` directory between restarts.

Check readiness:

```bash
curl http://localhost:7860/health
```

The worker is ready only when its NVIDIA GPU, Wan inference code, and required model files are detected. The health endpoint is public for monitoring; generation and job-status routes require the bearer key.

## Connect VisionEdit

Configure the backend environment:

```env
WAN_API_URL=http://YOUR_WORKER_HOST:7860
WAN_API_KEY=the-same-secret-as-worker
```

Use the actual private network address or HTTPS endpoint of your worker. Do not expose the worker directly to the public internet without HTTPS, firewall restrictions, and appropriate access controls.

## MVP limitations

- Wan-AI/Wan2.2-TI2V-5B; text-to-video and image-to-video.
- 720p output, 16:9 or 9:16.
- Up to 5 seconds per generation.
- One inference at a time.
- Job state is in memory and is lost if the worker restarts.
- Progress reporting is coarse rather than a live model-step percentage.

The upstream inference command uses `--task ti2v-5B`, `--offload_model True`, `--convert_model_dtype`, and `--t5_cpu`. Frame counts must be 4n+1. Consult the [official Wan 2.2 repository](https://github.com/Wan-Video/Wan2.2) before changing model flags.

## Cost and safety

Do not deploy on paid hardware or enable billing without reviewing the cost and getting the account owner's/guardian's approval. A GPU provider's free tier may have strict time, storage, or usage limits and may not be suitable for this model.

To stop the worker:

```bash
docker compose down
```

This keeps the model and output directories on disk. To also remove the model weights, manually remove `worker/models` only after confirming you no longer need them.
