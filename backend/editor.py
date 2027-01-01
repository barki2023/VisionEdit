import json
import shutil
import subprocess
import uuid
from pathlib import Path

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse

from backend.config import settings

router = APIRouter(prefix="/api/editor", tags=["editor"])
MEDIA_DIR = Path(settings.database_path).resolve().parent / "editor_media"
EXPORT_DIR = MEDIA_DIR / "exports"
ALLOWED_VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm", "video/x-matroska"}


def _ffmpeg_path() -> str:
    binary = shutil.which("ffmpeg")
    if not binary:
        raise HTTPException(
            status_code=503,
            detail="Video editing requires FFmpeg. Install FFmpeg and make sure it is on PATH.",
        )
    return binary


@router.post("/export")
async def export_timeline(
    clips: list[UploadFile] = File(...),
    trims: str = Form("[]"),
):
    if not 1 <= len(clips) <= 8:
        raise HTTPException(status_code=400, detail="Add between 1 and 8 video clips.")
    try:
        trim_data = json.loads(trims)
        if not isinstance(trim_data, list) or len(trim_data) != len(clips):
            raise ValueError
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid timeline trim settings.")

    ffmpeg = _ffmpeg_path()
    job_dir = MEDIA_DIR / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=True)
    input_paths = []
    total_bytes = 0

    try:
        for index, (clip, trim) in enumerate(zip(clips, trim_data)):
            if clip.content_type not in ALLOWED_VIDEO_TYPES:
                raise HTTPException(status_code=415, detail="Use MP4, MOV, WebM or MKV video clips.")
            if not isinstance(trim, dict):
                raise HTTPException(status_code=400, detail="Invalid trim settings.")
            try:
                start = float(trim.get("start", 0))
                end = float(trim.get("end", 0))
            except (TypeError, ValueError):
                raise HTTPException(status_code=400, detail="Trim values must be numbers.")
            if start < 0 or end <= start or end > 600:
                raise HTTPException(status_code=400, detail="Each clip needs a valid trim range (maximum 10 minutes).")

            data = await clip.read()
            total_bytes += len(data)
            if total_bytes > settings.max_upload_mb * 1024 * 1024 * 4:
                raise HTTPException(status_code=413, detail="Combined clips exceed the upload limit.")
            path = job_dir / f"clip_{index:02d}.mp4"
            path.write_bytes(data)
            input_paths.append((path, start, end))

        # Normalize each selected range, then concatenate identical MP4 streams.
        normalized = []
        for index, (source, start, end) in enumerate(input_paths):
            target = job_dir / f"part_{index:02d}.mp4"
            command = [
                ffmpeg, "-y", "-ss", str(start), "-i", str(source), "-t", str(end - start),
                "-map", "0:v:0", "-an", "-vf",
                "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24",
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target),
            ]
            result = subprocess.run(command, capture_output=True, text=True, timeout=900)
            if result.returncode != 0 or not target.exists():
                raise HTTPException(status_code=422, detail=f"Could not process clip {index + 1}. Check that it is a valid video.")
            normalized.append(target)

        concat_file = job_dir / "concat.txt"
        concat_file.write_text(
            "".join(f"file '{path.as_posix()}'\n" for path in normalized),
            encoding="utf-8",
        )
        output_name = f"visionedit_{job_dir.name}.mp4"
        output_path = EXPORT_DIR / output_name
        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        result = subprocess.run(
            [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
             "-c", "copy", "-movflags", "+faststart", str(output_path)],
            capture_output=True, text=True, timeout=900,
        )
        if result.returncode != 0 or not output_path.exists():
            raise HTTPException(status_code=500, detail="Could not assemble the edited video.")
        return {"status": "completed", "video_url": f"/api/editor/exports/{output_name}"}
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Video export took too long and was stopped.")
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


@router.get("/exports/{filename}")
def get_export(filename: str):
    if not filename.startswith("visionedit_") or not filename.endswith(".mp4") or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=404, detail="Export not found.")
    path = EXPORT_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Export not found.")
    return FileResponse(path, media_type="video/mp4", filename=filename)
