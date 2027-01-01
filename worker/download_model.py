"""Download a selected VisionEdit model profile into persistent /models storage.

Examples inside the worker container:
    MODEL_PROFILE=high_quality python /app/download_model.py
    MODEL_PROFILE=lite python /app/download_model.py
"""
import os
from pathlib import Path

from huggingface_hub import snapshot_download

profile = os.getenv("MODEL_PROFILE", "high_quality").strip().lower()
profiles = {
    "high_quality": {
        "repo": "Wan-AI/Wan2.2-TI2V-5B",
        "directory": "Wan2.2-TI2V-5B",
        "vae": "Wan2.2_VAE.pth",
    },
    "lite": {
        "repo": "Wan-AI/Wan2.1-T2V-1.3B",
        "directory": "Wan2.1-T2V-1.3B",
        "vae": "Wan2.1_VAE.pth",
    },
}
if profile not in profiles:
    raise SystemExit("MODEL_PROFILE must be high_quality or lite")

selected = profiles[profile]
repo_id = os.getenv("HF_MODEL_ID", selected["repo"])
local_dir = Path(os.getenv("MODEL_ROOT", "/models")) / selected["directory"]
local_dir.mkdir(parents=True, exist_ok=True)

required_patterns = [
    "config.json",
    "configuration.json",
    "diffusion_pytorch_model*.safetensors",
    "diffusion_pytorch_model*.safetensors.index.json",
    selected["vae"],
    "models_t5_umt5-xxl-enc-bf16.pth",
    "google/umt5-xxl/*",
]
snapshot_download(
    repo_id=repo_id,
    local_dir=str(local_dir),
    allow_patterns=required_patterns,
)
print(f"{profile} model files downloaded to: {local_dir}")
