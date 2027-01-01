import uuid
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.config import settings
from backend.database import database, initialize_database
from backend.wan_client import WanServiceError, wan_client
from backend.editor import router as editor_router


app = FastAPI(title=settings.app_name, version="0.3.0")
app.include_router(editor_router)


@app.on_event("startup")
def startup() -> None:
    initialize_database()


class GenerationRequest(BaseModel):
    prompt: str = Field(min_length=3, max_length=2000)
    model_profile: Literal["lite", "high_quality"] = "high_quality"
    mode: Literal["text-to-video", "image-to-video"] = "text-to-video"
    aspect_ratio: Literal["16:9", "9:16", "1:1"] = "16:9"
    resolution: Literal["480p", "720p"] = "720p"
    duration_seconds: int = Field(default=5, ge=1, le=5)


def _job_dict(row):
    return {
        "id": row["id"],
        "prompt": row["prompt"],
        "model_profile": row["model_profile"],
        "mode": row["mode"],
        "aspect_ratio": row["aspect_ratio"],
        "resolution": row["resolution"],
        "duration_seconds": row["duration_seconds"],
        "status": row["status"],
        "progress": row["progress"],
        "video_url": row["video_url"],
        "error": row["error"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@app.get("/api/health")
async def health():
    worker = await wan_client.worker_health()
    return {
        "status": "ok",
        "app": settings.app_name,
        "gpu_connected": worker["ready"],
        "worker": worker,
        "models": worker.get("models", {}),
    }


@app.get("/api/config")
async def public_config():
    worker = await wan_client.worker_health()
    return {
        "models": worker.get("models", {}),
        "gpu_connected": worker["ready"],
        "worker_reachable": worker["reachable"],
        "worker_status": worker["status"],
        "supported_modes": ["text-to-video", "image-to-video"],
        "resolutions": ["480p", "720p"],
        "aspect_ratios": ["16:9", "9:16"],
        "max_duration_seconds": 5,
        "editor_available": True,
    }


@app.post("/api/generations")
async def create_generation(
    prompt: str = Form(..., min_length=3, max_length=2000),
    model_profile: Literal["lite", "high_quality"] = Form("high_quality"),
    mode: Literal["text-to-video", "image-to-video"] = Form("text-to-video"),
    aspect_ratio: Literal["16:9", "9:16"] = Form("16:9"),
    resolution: Literal["480p", "720p"] = Form("720p"),
    duration_seconds: int = Form(5, ge=1, le=5),
    image: UploadFile | None = File(None),
):
    if model_profile == "lite" and mode != "text-to-video":
        raise HTTPException(status_code=400, detail="The Lite model supports text-to-video only.")
    if model_profile == "lite" and aspect_ratio != "16:9":
        raise HTTPException(status_code=400, detail="The Lite profile currently supports landscape 16:9 only.")
    if model_profile == "lite" and resolution != "480p":
        raise HTTPException(status_code=400, detail="The Lite model supports 480p only.")
    if model_profile == "high_quality" and resolution != "720p":
        raise HTTPException(status_code=400, detail="High Quality supports 720p only.")
    if mode == "image-to-video" and image is None:
        raise HTTPException(status_code=400, detail="Upload an image for image-to-video.")
    if mode == "text-to-video" and image is not None:
        raise HTTPException(status_code=400, detail="Image upload is only used for image-to-video.")

    image_bytes = None
    if image is not None:
        allowed = {"image/png", "image/jpeg", "image/webp"}
        if image.content_type not in allowed:
            raise HTTPException(status_code=415, detail="Use a PNG, JPEG, or WebP image.")
        image_bytes = await image.read()
        if len(image_bytes) > settings.max_upload_mb * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail=f"Image is larger than the {settings.max_upload_mb} MB limit.",
            )

    try:
        remote = await wan_client.create_generation(
            prompt=prompt,
            model_profile=model_profile,
            mode=mode,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            duration_seconds=duration_seconds,
            image_name=image.filename if image else None,
            image_bytes=image_bytes,
            image_content_type=image.content_type if image else None,
        )
    except WanServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    local_id = str(uuid.uuid4())
    status = remote.get("status", "queued")
    with database() as connection:
        connection.execute(
            """INSERT INTO generations
               (id, remote_id, prompt, mode, status, model_profile,
                aspect_ratio, resolution, duration_seconds, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)""",
            (
                local_id, remote["id"], prompt, mode, status, model_profile,
                aspect_ratio, resolution, duration_seconds,
            ),
        )
    return {"id": local_id, "status": status, "message": "Generation submitted."}


@app.get("/api/generations")
def list_generations(limit: int = 20):
    limit = max(1, min(limit, 100))
    with database() as connection:
        rows = connection.execute(
            "SELECT * FROM generations ORDER BY created_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"items": [_job_dict(row) for row in rows]}


@app.get("/api/generations/{generation_id}")
async def get_generation(generation_id: str):
    with database() as connection:
        row = connection.execute(
            "SELECT * FROM generations WHERE id = ?", (generation_id,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Generation not found.")

    if row["status"] not in {"completed", "failed"}:
        try:
            remote = await wan_client.get_generation(row["remote_id"])
        except WanServiceError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        with database() as connection:
            connection.execute(
                """UPDATE generations
                   SET status = ?, progress = ?, video_url = ?, error = ?,
                       updated_at = CURRENT_TIMESTAMP
                   WHERE id = ?""",
                (
                    remote["status"],
                    remote["progress"],
                    remote["video_url"],
                    remote["error"],
                    generation_id,
                ),
            )
            row = connection.execute(
                "SELECT * FROM generations WHERE id = ?", (generation_id,)
            ).fetchone()
    return _job_dict(row)


@app.delete("/api/generations/{generation_id}")
def delete_generation(generation_id: str):
    with database() as connection:
        cursor = connection.execute(
            "DELETE FROM generations WHERE id = ?", (generation_id,)
        )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Generation not found.")
    return {"deleted": True, "id": generation_id}


@app.get("/")
def index():
    return FileResponse(Path(__file__).resolve().parent.parent / "frontend" / "index.html")


app.mount(
    "/assets",
    StaticFiles(directory=str(Path(__file__).resolve().parent.parent / "frontend")),
    name="assets",
)
