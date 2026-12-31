"""Download the public Wan2.2 TI2V-5B weights into the mounted model volume.

Run once on the GPU worker after attaching persistent storage:
    python download_model.py
"""
import os
from huggingface_hub import snapshot_download

repo_id = os.getenv("HF_MODEL_ID", "Wan-AI/Wan2.2-TI2V-5B")
local_dir = os.getenv("MODEL_DIR", "/models/Wan2.2-TI2V-5B")

os.makedirs(local_dir, exist_ok=True)
snapshot_download(
    repo_id=repo_id,
    local_dir=local_dir,
    local_dir_use_symlinks=False,
)
print(f"Model files downloaded to: {local_dir}")
