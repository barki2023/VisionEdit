#!/usr/bin/env bash
set -euo pipefail

MODEL_PROFILE="${MODEL_PROFILE:-high_quality}"
MIN_VRAM_MIB=24576
if [[ "$MODEL_PROFILE" == "lite" ]]; then MIN_VRAM_MIB=8387; fi
MIN_DISK_GIB=50

echo "VisionEdit Wan 2.2 host preflight"
echo "--------------------------------"

if ! command -v nvidia-smi >/dev/null 2>&1; then
  echo "FAIL: nvidia-smi not found. This host does not expose an NVIDIA GPU."
  exit 1
fi

if ! command -v docker >/dev/null 2>&1; then
  echo "FAIL: Docker is not installed."
  exit 1
fi

if ! docker compose version >/dev/null 2>&1; then
  echo "FAIL: Docker Compose v2 is not available."
  exit 1
fi

GPU_INFO="$(nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null | head -n 1 || true)"
if [[ -z "$GPU_INFO" ]]; then
  echo "FAIL: NVIDIA GPU could not be queried."
  exit 1
fi

GPU_NAME="$(nvidia-smi --query-gpu=name --format=csv,noheader | head -n 1)"
VRAM_MIB="$(nvidia-smi --query-gpu=memory.total --format=csv,noheader,nounits | head -n 1 | tr -d ' ')"
echo "GPU: $GPU_NAME"
echo "VRAM: ${VRAM_MIB} MiB"

if (( VRAM_MIB < MIN_VRAM_MIB )); then
  echo "FAIL: Wan 2.2 TI2V-5B official 720p workflow targets at least 24 GB VRAM."
  exit 1
fi

AVAILABLE_DISK_GIB="$(df -BG . | awk 'NR==2 {gsub(/G/, "", $4); print $4}')"
echo "Available disk: ${AVAILABLE_DISK_GIB} GiB"

if (( AVAILABLE_DISK_GIB < MIN_DISK_GIB )); then
  echo "FAIL: At least 50 GiB free disk is recommended for model files and outputs."
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "WARN: worker/.env is missing. Copy .env.example to .env and set WAN_API_KEY before starting Compose."
else
  echo "OK: worker/.env exists (contents not displayed)."
fi

echo "PASS: Basic host checks passed. This does not yet verify CUDA container access or complete model inference."
