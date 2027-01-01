# VisionEdit GPU Worker

The remote GPU service supports two selectable model profiles. The frontend and backend can run in Codespaces; inference requires a separate compatible NVIDIA GPU host.

## Model profiles

| Profile | Model | Modes | Recommended output | Official VRAM guidance |
|---|---|---|---|---|
| Lite | Wan 2.1 T2V-1.3B | Text-to-video | 480p landscape | 8.19 GB |
| High Quality | Wan 2.2 TI2V-5B | Text-to-video and image-to-video | 720p, landscape or portrait | 24 GB |

The Lite profile is text-to-video only. The app disables image-to-video while Lite is selected. The Wan 2.1 authors recommend 480p for this checkpoint; its 720p results are less stable. The worker currently accepts 16:9 landscape for Lite.

Official references:
- [Wan 2.1 repository](https://github.com/Wan-Video/Wan2.1)
- [Wan 2.1 T2V-1.3B model](https://huggingface.co/Wan-AI/Wan2.1-T2V-1.3B)
- [Wan 2.2 repository](https://github.com/Wan-Video/Wan2.2)
- [Wan 2.2 TI2V-5B model](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B)

VRAM guidance is not a guarantee of speed or compatibility. Allow persistent storage for whichever weights you download. The High Quality model needs roughly 34.2 GB for required weights; allow at least 50 GB for weights, outputs and overhead.

## Host requirements

- Linux host with Docker Engine and Docker Compose v2.
- NVIDIA GPU, compatible driver, and NVIDIA Container Toolkit.
- At least 8.19 GB VRAM for a Lite-only test; at least 24 GB for the official High Quality workflow.
- Persistent storage sized for the selected model and generated videos.

Do not assume Codespaces or a free notebook provides a suitable GPU. The worker checks readiness and refuses generation if the selected model or GPU is missing.

## Configure and start

From the repository root:

```bash
cd worker
cp .env.example .env
```

Edit `.env` and replace `WAN_API_KEY` with a long random secret. Keep it private and never commit or paste it into chat. Configure the same key in the backend. The backend also needs `WAN_API_URL` set to the worker's reachable base URL.

Run the host preflight. For a Lite-only host:

```bash
chmod +x check_host.sh
MODEL_PROFILE=lite ./check_host.sh
```

For High Quality:

```bash
MODEL_PROFILE=high_quality ./check_host.sh
```

Build and start the worker:

```bash
docker compose up -d --build
docker compose ps
docker compose logs -f wan-worker
```

The Docker image installs both upstream Wan codebases. The CUDA/FlashAttention build may take time and can fail if the target host's toolchain is incompatible. This image has not yet been validated on a real GPU host.

## Download model weights

The model weights are not bundled into the image. The Compose file persists them under `worker/models`.

Download Lite:

```bash
docker compose run --rm -e MODEL_PROFILE=lite wan-worker python /app/download_model.py
```

Download High Quality:

```bash
docker compose run --rm -e MODEL_PROFILE=high_quality wan-worker python /app/download_model.py
```

Download only the profile you intend to test first. The High Quality download is much larger. Keep the `models` directory between restarts.

Check model readiness:

```bash
curl http://localhost:7860/health
```

The response lists each profile and whether its code and model files are present. The worker reports ready when an NVIDIA GPU and at least one complete model profile are detected.

## Connect the backend

Configure the backend environment:

```env
WAN_API_URL=http://YOUR_WORKER_HOST:7860
WAN_API_KEY=the-same-secret-as-worker
```

Use the actual private network address or HTTPS endpoint. Do not expose the worker publicly without HTTPS, firewall restrictions and access controls.

## Current limitations

- Lite: text-to-video, 480p, 16:9 only.
- High Quality: text-to-video and image-to-video, 720p, 16:9 or 9:16.
- Up to 5 seconds per generation.
- One inference at a time.
- Job state is in memory and is lost if the worker restarts.
- Progress reporting is coarse.
- Neither profile has been tested end-to-end on a real GPU from this repository yet.

## Cost and safety

Do not deploy on paid hardware or enable billing without reviewing the cost and getting the account owner's/guardian's approval. Free GPU services may have strict time, storage and usage limits.

Stop the worker with:

```bash
docker compose down
```

This keeps model and output directories on disk.
