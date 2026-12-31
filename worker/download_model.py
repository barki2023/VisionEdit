"""Download only the files required for Wan2.2 TI2V-5B inference.

Run inside the GPU worker after mounting persistent storage at /models:
    python /app/download_model.py
"""
import os
from pathlib import Path

from huggingface_hub import snapshot_download

repo_id = os.getenv("HF_MODEL_ID", "Wan-AI/Wan2.2-TI2V-5B")
local_dir = Path(os.getenv("MODEL_DIR", "/models/Wan2.2-TI2V-5B"))
local_dir.mkdir(parents=True, exist_ok=True)

required_patterns = [
    "config.json",
    "configuration.json",
    "diffusion_pytorch_model-*.safetensors",
    "diffusion_pytorch_model.safetensors.index.json",
    "Wan2.2_VAE.pth",
    "models_t5_umt5-xxl-enc-bf16.pth",
    "google/umt5-xxl/*",
]

snapshot_download(
    repo_id=repo_id,
    local_dir=str(local_dir),
    allow_patterns=required_patterns,
)
print(f"Model files downloaded to: {local_dir}")
