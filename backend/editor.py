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
VIDEO_TYPES = {"video/mp4", "video/quicktime", "video/webm", "video/x-matroska"}
AUDIO_TYPES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav",
    "audio/mp4", "audio/aac", "audio/ogg", "audio/webm",
}


def _binary(name: str) -> str:
    binary = shutil.which(name)
    if not binary:
        raise HTTPException(status_code=503, detail=f"Install {name} before using the timeline editor.")
    return binary


def _run(command: list[str], message: str) -> None:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(status_code=504, detail="Export timed out. Try shorter clips.") from exc
    if result.returncode != 0:
        # Keep detailed FFmpeg output in server logs, not in the public API response.
        print(f"VisionEdit FFmpeg error: {(result.stderr or result.stdout or '')[-2500:]}")
        raise HTTPException(status_code=422, detail=message)


def _has_audio(ffprobe: str, path: Path) -> bool:
    result = subprocess.run(
        [ffprobe, "-v", "error", "-select_streams", "a:0",
         "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, timeout=30,
    )
    return result.returncode == 0 and bool(result.stdout.strip())


@router.post("/export")
async def export_timeline(
    clips: list[UploadFile] = File(...),
    trims: str = Form("[]"),
    music: UploadFile | None = File(None),
    title: str = Form(""),
    subtitle: str = Form(""),
    title_position: str = Form("bottom"),
    subtitle_position: str = Form("top"),
    title_size: int = Form(42, ge=28, le=72),
    title_color: str = Form("white"),
    subtitle_size: int = Form(24, ge=18, le=36),
    subtitle_color: str = Form("white"),
    transition: str = Form("fade"),
    music_volume: float = Form(0.22, ge=0, le=1),
    clip_audio: bool = Form(True),
    clip_volume: float = Form(1.0, ge=0, le=1),
):
    if not 1 <= len(clips) <= 8:
        raise HTTPException(status_code=400, detail="Add between 1 and 8 video clips.")
    if transition not in {"none", "fade", "crossfade"}:
        raise HTTPException(status_code=400, detail="Invalid transition option.")
    title = title.strip()
    subtitle = subtitle.strip()
    if len(title) > 80 or len(subtitle) > 120:
        raise HTTPException(status_code=400, detail="Title must be 80 characters and subtitle 120 characters or fewer.")
    positions = {"top": "h*0.10", "center": "(h-text_h)/2", "bottom": "h*0.78"}
    if title_position not in positions or subtitle_position not in positions:
        raise HTTPException(status_code=400, detail="Invalid text position.")
    allowed_colors = {"white", "yellow", "cyan", "pink"}
    if title_color not in allowed_colors or subtitle_color not in allowed_colors:
        raise HTTPException(status_code=400, detail="Invalid text colour.")
    try:
        trim_data = json.loads(trims)
        if not isinstance(trim_data, list) or len(trim_data) != len(clips):
            raise ValueError
    except (ValueError, TypeError):
        raise HTTPException(status_code=400, detail="Invalid timeline trim settings.")

    ffmpeg = _binary("ffmpeg")
    ffprobe = _binary("ffprobe")
    job_dir = MEDIA_DIR / uuid.uuid4().hex
    job_dir.mkdir(parents=True, exist_ok=True)
    total_bytes = 0
    try:
        normalized: list[Path] = []
        selected_durations: list[float] = []
        for index, (clip, trim) in enumerate(zip(clips, trim_data)):
            if clip.content_type not in VIDEO_TYPES:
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
                raise HTTPException(status_code=413, detail="Combined uploads exceed the upload limit.")
            source = job_dir / f"source_{index:02d}"
            source.write_bytes(data)
            duration = end - start
            selected_durations.append(duration)
            target = job_dir / f"part_{index:02d}.mp4"

            vf = "scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24"
            if transition == "fade":
                fade = min(0.45, duration / 4)
                vf += f",fade=t=in:st=0:d={fade:.3f},fade=t=out:st={max(0, duration-fade):.3f}:d={fade:.3f}"

            command = [ffmpeg, "-y", "-ss", str(start), "-i", str(source)]
            has_audio = clip_audio and _has_audio(ffprobe, source)
            if not has_audio:
                command += ["-f", "lavfi", "-t", str(duration), "-i", "anullsrc=r=48000:cl=stereo"]
                audio_input = "1:a:0"
            else:
                audio_input = "0:a:0"

            audio_filter = f"aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,volume={clip_volume:.3f},apad"
            if transition == "fade":
                fade = min(0.45, duration / 4)
                audio_filter += f",afade=t=in:st=0:d={fade:.3f},afade=t=out:st={max(0, duration-fade):.3f}:d={fade:.3f}"

            command += [
                "-t", str(duration), "-map", "0:v:0", "-map", audio_input,
                "-vf", vf, "-af", audio_filter,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000",
                "-ac", "2", "-b:a", "160k", "-t", str(duration), str(target),
            ]
            _run(command, f"Could not process clip {index + 1}. Check the video file.")
            normalized.append(target)

        assembled = job_dir / "assembled.mp4"
        if transition == "crossfade" and len(normalized) > 1:
            fade_duration = min(0.5, min(selected_durations) / 2)
            inputs = []
            for path in normalized:
                inputs += ["-i", str(path)]
            filters = []
            video_label = "0:v"
            audio_label = "0:a"
            elapsed = selected_durations[0]
            for index in range(1, len(normalized)):
                next_video = f"v{index}"
                next_audio = f"a{index}"
                offset = elapsed - fade_duration * index
                filters.append(
                    f"[{video_label}][{index}:v]xfade=transition=fade:duration={fade_duration:.3f}:offset={offset:.3f}[{next_video}]"
                )
                filters.append(
                    f"[{audio_label}][{index}:a]acrossfade=d={fade_duration:.3f}:c1=tri:c2=tri[{next_audio}]"
                )
                video_label = next_video
                audio_label = next_audio
                elapsed += selected_durations[index]
            _run(
                [ffmpeg, "-y", *inputs, "-filter_complex", ";".join(filters),
                 "-map", f"[{video_label}]", "-map", f"[{audio_label}]",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
                 str(assembled)],
                "Could not create the crossfade transition. Try shorter clips or use Fade/Hard cuts.",
            )
        else:
            concat_file = job_dir / "concat.txt"
            concat_file.write_text(
                "".join(f"file '{p.as_posix()}'\n" for p in normalized),
                encoding="utf-8",
            )
            _run(
                [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
                 "-c", "copy", str(assembled)],
                "Could not assemble the timeline.",
            )

        if music is not None:
            if music.content_type not in AUDIO_TYPES:
                raise HTTPException(status_code=415, detail="Use MP3, WAV, M4A, AAC, OGG or WebM audio.")
            audio_data = await music.read()
            total_bytes += len(audio_data)
            if total_bytes > settings.max_upload_mb * 1024 * 1024 * 4:
                raise HTTPException(status_code=413, detail="Video and music exceed the upload limit.")
            audio_path = job_dir / "background_audio"
            audio_path.write_bytes(audio_data)
        else:
            audio_path = None

        EXPORT_DIR.mkdir(parents=True, exist_ok=True)
        output_name = f"visionedit_{job_dir.name}.mp4"
        output_path = EXPORT_DIR / output_name
        export_duration = sum(selected_durations)
        if transition == "crossfade" and len(normalized) > 1:
            export_duration -= min(0.5, min(selected_durations) / 2) * (len(normalized) - 1)
        command = [ffmpeg, "-y", "-i", str(assembled)]
        if audio_path:
            command += ["-stream_loop", "-1", "-i", str(audio_path)]

        text_filters = []
        font = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        if title:
            title_file = job_dir / "title.txt"
            title_file.write_text(title, encoding="utf-8")
            text_filters.append(
                f"drawtext=fontfile={font}:textfile={title_file}:fontcolor={title_color}:fontsize={title_size}:borderw=2:bordercolor=black@0.8:box=1:boxcolor=black@0.35:boxborderw=16:x=(w-text_w)/2:y={positions[title_position]}"
            )
        if subtitle:
            subtitle_file = job_dir / "subtitle.txt"
            subtitle_file.write_text(subtitle, encoding="utf-8")
            text_filters.append(
                f"drawtext=fontfile={font}:textfile={subtitle_file}:fontcolor={subtitle_color}:fontsize={subtitle_size}:borderw=2:bordercolor=black@0.8:box=1:boxcolor=black@0.30:boxborderw=12:x=(w-text_w)/2:y={positions[subtitle_position]}"
            )
        if text_filters:
            command += ["-vf", ",".join(text_filters)]

        if audio_path:
            command += [
                "-filter_complex",
                f"[0:a]anull[original];[1:a]volume={music_volume:.3f}[background];"
                "[original][background]amix=inputs=2:duration=first:dropout_transition=2[aout]",
                "-map", "0:v:0", "-map", "[aout]",
            ]
        else:
            command += ["-map", "0:v:0", "-map", "0:a:0"]

        command += [
            "-t", f"{export_duration:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
            "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(output_path),
        ]
        _run(command, "Could not finish export. Check FFmpeg and the DejaVu font package.")
        return {"status": "completed", "video_url": f"/api/editor/exports/{output_name}"}
    finally:
        shutil.rmtree(job_dir, ignore_errors=True)


@router.get("/exports/{filename}")
def get_export(filename: str):
    if not filename.startswith("visionedit_") or not filename.endswith(".mp4") or Path(filename).name != filename:
        raise HTTPException(status_code=404, detail="Export not found.")
    path = EXPORT_DIR / filename
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Export not found.")
    return FileResponse(path, media_type="video/mp4", filename=filename)
