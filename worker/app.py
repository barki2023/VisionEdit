import os
import shutil
import subprocess
import threading
import uuid
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse

WAN_DIR = Path(os.getenv("WAN_DIR", "/opt/Wan2.2"))
WAN21_DIR = Path(os.getenv("WAN21_DIR", "/opt/Wan2.1"))
MODEL_DIR = Path(os.getenv("MODEL_DIR", "/models/Wan2.2-TI2V-5B"))
LITE_MODEL_DIR = Path(os.getenv("LITE_MODEL_DIR", "/models/Wan2.1-T2V-1.3B"))
LOCAL_DATA_DIR = Path(__file__).resolve().parent / "worker_data"
OUTPUT_DIR = Path(os.getenv("OUTPUT_DIR", str(LOCAL_DATA_DIR / "outputs")))
INPUT_DIR = Path(os.getenv("INPUT_DIR", str(LOCAL_DATA_DIR / "inputs")))
API_KEY = os.getenv("WAN_API_KEY", "")
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "20"))

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
INPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="VisionEdit Wan Worker", version="0.3.0")
_jobs: dict[str, dict] = {}
_lock = threading.Lock()
_generation_semaphore = threading.Semaphore(1)

_HQ_REQUIRED = (
    "diffusion_pytorch_model-00001-of-00003.safetensors",
    "diffusion_pytorch_model-00002-of-00003.safetensors",
    "diffusion_pytorch_model-00003-of-00003.safetensors",
    "Wan2.2_VAE.pth",
    "models_t5_umt5-xxl-enc-bf16.pth",
)


def _authorized(authorization: Optional[str]) -> None:
    if not API_KEY:
        raise HTTPException(status_code=503, detail="Worker API key is not configured.")
    if authorization != f"Bearer {API_KEY}":
        raise HTTPException(status_code=401, detail="Invalid worker API key.")


def _gpu_details() -> dict:
    """Check both NVIDIA driver visibility and CUDA access from this Python runtime."""
    if not shutil.which("nvidia-smi"):
        return {"available": False, "name": None, "cuda_available": False, "detail": "nvidia-smi is not available."}
    try:
        result = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=5, check=False,
        )
        if result.returncode != 0:
            return {"available": False, "name": None, "cuda_available": False, "detail": "nvidia-smi could not query the GPU."}
        first_line = result.stdout.strip().splitlines()[0] if result.stdout.strip() else ""
        parts = [part.strip() for part in first_line.split(",", 1)]
        name = parts[0] if parts else None
        memory = parts[1] if len(parts) > 1 else None
        try:
            import torch
            cuda_available = bool(torch.cuda.is_available())
            cuda_name = torch.cuda.get_device_name(0) if cuda_available else None
            cuda_version = torch.version.cuda
        except Exception as exc:
            return {
                "available": False, "name": name, "cuda_available": False,
                "memory_total": memory, "detail": f"PyTorch CUDA check failed: {exc}",
            }
        return {
            "available": bool(name) and cuda_available,
            "name": cuda_name or name,
            "cuda_available": cuda_available,
            "cuda_version": cuda_version,
            "memory_total": memory,
            "detail": None if cuda_available else "NVIDIA driver is visible, but PyTorch cannot access CUDA.",
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"available": False, "name": None, "cuda_available": False, "detail": str(exc)}


def _hq_model_ready() -> bool:
    return (
        (WAN_DIR / "generate.py").is_file()
        and MODEL_DIR.is_dir()
        and all((MODEL_DIR / name).is_file() and (MODEL_DIR / name).stat().st_size > 0 for name in _HQ_REQUIRED)
    )


def _lite_model_ready() -> bool:
    if not (WAN21_DIR / "generate.py").is_file() or not LITE_MODEL_DIR.is_dir():
        return False
    has_diffusion = any(LITE_MODEL_DIR.glob("diffusion_pytorch_model*.safetensors"))
    has_vae = any((LITE_MODEL_DIR / name).is_file() for name in ("Wan2.1_VAE.pth", "Wan2.2_VAE.pth"))
    has_t5 = (LITE_MODEL_DIR / "models_t5_umt5-xxl-enc-bf16.pth").is_file()
    return has_diffusion and has_vae and has_t5


def _run_generation(
    job_id: str, prompt: str, profile: str, size: str, frame_num: int,
    image_path: Optional[Path],
) -> None:
    output_path = OUTPUT_DIR / f"{job_id}.mp4"
    if profile == "lite":
        command = [
            "python", str(WAN21_DIR / "generate.py"),
            "--task", "t2v-1.3B",
            "--size", size,
            "--ckpt_dir", str(LITE_MODEL_DIR),
            "--offload_model", "True",
            "--t5_cpu",
            "--sample_shift", "8",
            "--sample_guide_scale", "6",
            "--frame_num", str(frame_num),
            "--save_file", str(output_path),
            "--prompt", prompt,
        ]
    else:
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

    try:
        with _generation_semaphore:
            with _lock:
                _jobs[job_id]["status"] = "processing"
                _jobs[job_id]["progress"] = 5
            result = subprocess.run(
                command, cwd=str(WAN21_DIR if profile == "lite" else WAN_DIR),
                capture_output=True, text=True, timeout=60 * 60,
            )
            if result.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
                message = (result.stderr or result.stdout or "Wan generation failed.")[-4000:]
                with _lock:
                    _jobs[job_id].update(status="failed", progress=0, error=message)
                return
            with _lock:
                _jobs[job_id].update(
                    status="completed", progress=100,
                    video_url=f"/outputs/{job_id}.mp4", error=None,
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
    gpu = _gpu_details()
    hq_ready = _hq_model_ready()
    lite_ready = _lite_model_ready()
    return {
        "status": "ready" if gpu["available"] and (hq_ready or lite_ready) else "not_ready",
        "gpu_available": gpu["available"],
        "gpu_name": gpu["name"],
        "cuda_available": gpu.get("cuda_available", False),
        "cuda_version": gpu.get("cuda_version"),
        "gpu_memory_total": gpu.get("memory_total"),
        "gpu_detail": gpu.get("detail"),
        "models": {
            "high_quality": {
                "ready": hq_ready, "model": "Wan-AI/Wan2.2-TI2V-5B",
                "modes": ["text-to-video", "image-to-video"], "resolutions": ["720p"],
            },
            "lite": {
                "ready": lite_ready, "model": "Wan-AI/Wan2.1-T2V-1.3B",
                "modes": ["text-to-video"], "resolutions": ["480p"],
            },
        },
    }


@app.post("/v1/generations")
async def create_generation(
    authorization: Optional[str] = Header(default=None),
    prompt: str = Form(..., min_length=3, max_length=2000),
    model_profile: str = Form("high_quality"),
    mode: str = Form("text-to-video"),
    aspect_ratio: str = Form("16:9"),
    resolution: str = Form("720p"),
    duration_seconds: int = Form(5, ge=1, le=5),
    image: UploadFile | None = File(None),
):
    _authorized(authorization)
    if model_profile not in {"high_quality", "lite"}:
        raise HTTPException(status_code=400, detail="Unknown model profile.")
    gpu = _gpu_details()
    ready = _hq_model_ready() if model_profile == "high_quality" else _lite_model_ready()
    if not gpu["available"] or not ready:
        raise HTTPException(status_code=503, detail=f"The selected {model_profile} model is not ready on this worker.")
    if mode not in {"text-to-video", "image-to-video"}:
        raise HTTPException(status_code=400, detail="Unsupported generation mode.")
    if model_profile == "lite" and mode != "text-to-video":
        raise HTTPException(status_code=400, detail="The Lite model supports text-to-video only.")
    if (mode == "image-to-video") != (image is not None):
        raise HTTPException(status_code=400, detail="Image upload must match the selected mode.")
    if aspect_ratio not in {"16:9", "9:16"}:
        raise HTTPException(status_code=400, detail="This worker currently supports 16:9 and 9:16.")
    if model_profile == "lite" and aspect_ratio != "16:9":
        raise HTTPException(status_code=400, detail="Lite currently supports landscape 16:9 only.")
    if model_profile == "high_quality" and resolution != "720p":
        raise HTTPException(status_code=400, detail="High Quality currently supports 720p only.")
    if model_profile == "lite" and resolution != "480p":
        raise HTTPException(status_code=400, detail="Lite currently supports 480p only.")

    if image is not None:
        if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
            raise HTTPException(status_code=415, detail="Use PNG, JPEG, or WebP.")
        data = await image.read()
        if len(data) > MAX_UPLOAD_MB * 1024 * 1024:
            raise HTTPException(status_code=413, detail=f"Image exceeds {MAX_UPLOAD_MB} MB.")
        suffix = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}[image.content_type]
        image_path = INPUT_DIR / f"{uuid.uuid4().hex}{suffix}"
        image_path.write_bytes(data)
    else:
        image_path = None

    if model_profile == "lite":
        frame_num = duration_seconds * 16 + 1
        size = "832*480" if aspect_ratio == "16:9" else "480*832"
    else:
        frame_num = duration_seconds * 24 + 1
        size = "1280*704" if aspect_ratio == "16:9" else "704*1280"

    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {
            "id": job_id, "model_profile": model_profile, "status": "queued",
            "progress": 0, "video_url": None, "error": None,
        }
    thread = threading.Thread(
        target=_run_generation,
        args=(job_id, prompt, model_profile, size, frame_num, image_path),
        daemon=True,
    )
    thread.start()
    return {"id": job_id, "status": "queued", "model_profile": model_profile}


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
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Video not found.")
    return FileResponse(path, media_type="video/mp4", filename=filename)
