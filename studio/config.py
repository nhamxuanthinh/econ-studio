"""Cấu hình studio: đọc biến môi trường, rồi tới file .env ở gốc repo (không ghi đè biến đã có)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # econ-studio/
STUDIO = Path(__file__).resolve().parent               # econ-studio/studio/
TEMPLATES = STUDIO / "templates"
FONTS = STUDIO / "fonts"
LIBRARY = STUDIO / "library"                           # SVG dùng lại giữa các video


def _load_dotenv() -> None:
    f = ROOT / ".env"
    if not f.is_file():
        return
    for raw in f.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _f(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path(os.environ.get("STUDIO_DATA", ROOT / "data" / "studio"))
    ai33_api_key: str = os.environ.get("AI33_API_KEY", "")
    ai33_base_url: str = os.environ.get("AI33_BASE_URL", "https://api.ai33.pro").rstrip("/")
    ai33_auth_header: str = os.environ.get("AI33_AUTH_HEADER", "xi-api-key")
    ai33_tts_path: str = os.environ.get("AI33_TTS_PATH", "/v3/text-to-speech")
    # Giọng đọc và tên kênh theo từng ngôn ngữ: xem studio/langs.py (STUDIO_VOICE_ID_KO, _JA, ...)
    tts_speed: float = _f("STUDIO_TTS_SPEED", 1.0)
    poll_interval: float = _f("AI33_POLL_INTERVAL", 5.0)
    poll_timeout: float = _f("STUDIO_TTS_TIMEOUT", 1800.0)
    transcript_wait: float = _f("STUDIO_TRANSCRIPT_WAIT", 240.0)   # audio xong, chờ thêm transcript ai33
    section_gap: float = _f("STUDIO_SECTION_GAP", 0.45)    # giây lặng giữa 2 đoạn


S = Settings()
