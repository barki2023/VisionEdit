import os
import shutil
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
WAN_DIR = Path(os.getenv("WAN_DIR", "/opt/Wan2.2"))
MODEL_DIR = Path(os.getenv("MODEL_DIR", "/models/Wan2.2-TI2V-5B"))
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", "/data/outputs"))
INPUT_DIR = Path(os.getenv("INPUT_DIR", "/data/inputs"))
API_KEY = os.getenv("WAN_API_KEY", "")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="VisionEdit Wan Worker", version="0.1.0")
_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _authorized(authorization: Optional[str]) -> None:
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Worker API key is not configured.")
    if authorization != f"Bearer {API_KEY}":
        raise HTTPException(status_code=401, detail="Invalid worker API key.")


def _run_generation(job_id: str, prompt: str, size: str, frame_num: int, image_path: Optional[Path]) -> None:
    output_path = OUTPUT_DIR / f"{job_id}.mp4"
    command = [
        "python", str(WAN_DIR / "generate.py"),
        "--task", "ti2v-5B",
        "--size", size,
        "--ckpt_dir", str(MODEL_DIR),
        "--offload_model", "True",
        "--convert_model_dtype",
        "--t5_cpu",
        "--frame_num", str(frame_num),
        "--save_file", str(output_path),
        "--prompt", prompt,
    ]
    if image_path:
        command.extend(["--image", str(image_path)])

    with _lock:
        _jobs[job_id]["status"] = "processing"
        _jobs[job_id]["progress"] = 5

    try:
        result = subprocess.run(
            command, cwd=str(WAN_DIR), capture_output=True, text=True, timeout=60 * 60
        )
        if result.returncode != 0 or not output_path.exists():
            message = (result.stderr or result.stdout or "Wan generation failed.")[-4000:]
            with _lock:
                _jobs[job_id].update(status="failed", progress=0, error=message)
            return
        with _lock:
            _jobs[job_id].update(
                status="completed", progress=100,
                video_url=f"/outputs/{job_id}.mp4", error=None
            )
    except subprocess.TimeoutExpired:
        with _lock:
            _jobs[job_id].update(status="failed", progress=0, error="Generation timed out.")
    except Exception as exc:
        with _lock:
            _jobs[job_id].update(status="failed", progress=0, error=str(exc))
    finally:
        if image_path and image_path.exists():
            image_path.unlink(missing_ok=True)


@app.get("/health")
def health():
    return {
        "status": "ok",
        "model_ready": (WAN_DIR / "generate.py").exists() and MODEL_DIR.exists(),
        "gpu_available": shutil.which("nvidia-smi") is not None,
        "model": "Wan-AI/Wan2.2-TI2V-5B",
    }


@app.post("/v1/generations")
async def create_generation(
    authorization: Optional[str] = Header(default=None),
    prompt: str = Form(..., min_length=3, max_length=2000),
    mode: str = Form("text-to-video"),
    aspect_ratio: str = Form("16:9"),
    resolution: str = Form("720p"),
    duration_seconds: int = Form(5, ge=1, le=5),
    image: UploadFile | None = File(None),
):
    _authorized(authorization)
    if mode not in {"text-to-video", "image-to-video"}:
        raise HTTPException(status_code=400, detail="Unsupported generation mode.")
    if (mode == "image-to-video") != (image is not None):
        raise HTTPException(status_code=400, detail="Image upload must match the selected mode.")
    if aspect_ratio not in {"16:9", "9:16"}:
        raise HTTPException(status_code=400, detail="This worker currently supports 16:9 and 9:16.")
    if resolution != "720p":
        raise HTTPException(status_code=400, detail="This worker currently supports 720p only.")

    # Wan requires frame_num = 4n + 1. At 24 fps, duration seconds
    # maps to 24 * duration + 1 frames (25, 49, 73, 97, or 121).
    frame_num = duration_seconds * 24 + 1
    size = "1280*704" if aspect_ratio == "16:9" else "704*1280"

    image_path = None
    if image is not None:
        if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
            raise HTTPException(status_code=415, detail="Use PNG, JPEG, or WebP.")
        data = await image.read()
        if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"Image exceeds {MAX_UPLOAD_MB} MB.")
        suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}[image.content_type]
        image_path = INPUT_DIR / f"{uuid.uuid4().hex}{suffix}"
        image_path.write_bytes(data)

    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {
            "id": job_id, "status": "queued", "progress": 0,
            "video_url": None, "error": None
        }
    thread = threading.Thread(
        target=_run_generation,
        args=(job_id, prompt, size, frame_num, image_path),
        daemon=True,
    )
    thread.start()
    return {"id": job_id, "status": "queued"}


@app.get("/v1/generations/{job_id}")
def get_generation(job_id: str, authorization: Optional[str] = Header(default=None)):
    _authorized(authorization)
    with _lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Generation not found.")
        return dict(job)


@app.get("/outputs/{filename}")
def get_output(filename: str):
    if Path(filename).name != filename or not filename.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Invalid output filename.")
    path = OUTPUT_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(path, media_type="video/mp4", filename=filename)
