"""Constants and configuration for Video Proxy Backup."""

from pathlib import Path

# App directories
APP_NAME = "video-proxy-backup"
SETTINGS_DIR = Path.home() / f".{APP_NAME}"
SETTINGS_FILE = SETTINGS_DIR / "settings.json"
GDRIVE_CREDENTIALS_FILE = SETTINGS_DIR / "gdrive_credentials.json"
GDRIVE_TOKEN_FILE = SETTINGS_DIR / "gdrive_token.json"

# Google Drive API scopes
GDRIVE_SCOPES = [
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/drive.metadata.readonly",
]

# Supported video extensions
VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".mxf", ".avi", ".mkv", ".m4v", ".webm",
    ".mts", ".m2ts", ".mpg", ".mpeg", ".wmv", ".flv", ".3gp",
}

# FFmpeg settings for proxy conversion
# Using Apple VideoToolbox hardware encoder for speed
FFMPEG_SETTINGS = {
    "resolution": "1920:1080",
    "framerate": 25,
    "codec": "h264_videotoolbox",  # H.264 hardware - faster and more compatible
    "quality": 60,  # VideoToolbox quality (0-100, higher = better)
    "profile": "high",
    "pixel_format": "yuv420p",  # 8-bit - most compatible
    "audio_codec": "aac",
    "audio_bitrate": "128k",
}

# Ensure settings directory exists
SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
