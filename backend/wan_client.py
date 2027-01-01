from typing import Any

import httpx

from backend.config import settings


class WanServiceError(Exception):
    pass


class WanClient:
    """HTTP adapter for a remote Wan2.2 worker."""

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/json"}
        if settings.wan_api_key:
            headers["Authorization"] = f"Bearer {settings.wan_api_key}"
        return headers

    async def worker_health(self) -> dict[str, Any]:
        """Return the worker's real readiness state, not merely URL configuration."""
        if not settings.wan_configured:
            return {
                "reachable": False,
                "ready": False,
                "status": "not_configured",
                "gpu_available": False,
                "model_ready": False,
                "detail": "WAN_API_URL is not configured.",
            }
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                response = await client.get(f"{settings.wan_api_url}/health")
                response.raise_for_status()
                payload = response.json()
            return {
                "reachable": True,
                "ready": payload.get("status") == "ready",
                "status": payload.get("status", "unknown"),
                "gpu_available": bool(payload.get("gpu_available")),
                "gpu_name": payload.get("gpu_name"),
                "cuda_available": bool(payload.get("cuda_available")),
                "cuda_version": payload.get("cuda_version"),
                "gpu_memory_total": payload.get("gpu_memory_total"),
                "gpu_detail": payload.get("gpu_detail"),
                "model_ready": bool(payload.get("model_ready")),
                "model_files_present": bool(payload.get("model_files_present")),
                "models": payload.get("models", {}),
                "detail": None,
            }
        except (httpx.HTTPError, ValueError) as exc:
            return {
                "reachable": False,
                "ready": False,
                "status": "unreachable",
                "gpu_available": False,
                "model_ready": False,
                "detail": str(exc),
            }

    async def create_generation(
        self,
        *,
        prompt: str,
        model_profile: str,
        mode: str,
        aspect_ratio: str,
        resolution: str,
        duration_seconds: int,
        image_name: str | None = None,
        image_bytes: bytes | None = None,
        image_content_type: str | None = None,
    ) -> dict[str, Any]:
        if not settings.wan_configured:
            raise WanServiceError(
                "The Wan GPU worker is not connected yet. Configure WAN_API_URL "
                "after deploying the remote worker."
            )

        data = {
            "prompt": prompt,
            "model_profile": model_profile,
            "mode": mode,
            "aspect_ratio": aspect_ratio,
            "resolution": resolution,
            "duration_seconds": str(duration_seconds),
        }
        files = None
        if image_bytes is not None:
            files = {
                "image": (
                    image_name or "input.png",
                    image_bytes,
                    image_content_type or "application/octet-stream",
                )
            }

        try:
            async with httpx.AsyncClient(timeout=settings.wan_request_timeout) as client:
                response = await client.post(
                    f"{settings.wan_api_url}/v1/generations",
                    data=data,
                    files=files,
                    headers=self._headers(),
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise WanServiceError(f"Could not start generation: {exc}") from exc

        remote_id = payload.get("id") or payload.get("generation_id")
        if not remote_id:
            raise WanServiceError("The GPU worker response did not include a generation ID.")
        return {"id": str(remote_id), "status": payload.get("status", "queued")}

    async def get_generation(self, remote_id: str) -> dict[str, Any]:
        if not settings.wan_configured:
            raise WanServiceError("The Wan GPU worker is not configured.")

        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.get(
                    f"{settings.wan_api_url}/v1/generations/{remote_id}",
                    headers=self._headers(),
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise WanServiceError(f"Could not retrieve generation status: {exc}") from exc

        status = str(payload.get("status", "processing")).lower()
        if status not in {"queued", "processing", "completed", "failed"}:
            status = "processing"
        progress = payload.get("progress", 0)
        try:
            progress = max(0, min(100, int(progress)))
        except (TypeError, ValueError):
            progress = 0
        video_url = payload.get("video_url") or payload.get("output_url")
        if isinstance(video_url, str) and video_url.startswith("/"):
            video_url = f"{settings.wan_api_url.rstrip(chr(47))}{video_url}"

        return {
            "status": status,
            "progress": progress,
            "video_url": video_url,
            "error": payload.get("error"),
        }


wan_client = WanClient()
