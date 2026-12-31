import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "VisionEdit")
    app_env: str = os.getenv("APP_ENV", "development")
    database_path: str = os.getenv("DATABASE_PATH", "./visionedit.sqlite3")
    wan_api_url: str = os.getenv("WAN_API_URL", "").rstrip("/")
    wan_api_key: str = os.getenv("WAN_API_KEY", "")
    wan_request_timeout: float = float(os.getenv("WAN_REQUEST_TIMEOUT", "180"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "20"))

    @property
    def wan_configured(self) -> bool:
        return bool(self.wan_api_url)


settings = Settings()
