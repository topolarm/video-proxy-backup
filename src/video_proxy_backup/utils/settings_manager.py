"""Settings manager for persistent configuration."""

import json
from pathlib import Path
from typing import Any

from .constants import SETTINGS_FILE


class SettingsManager:
    """Manager for persistent settings."""

    def __init__(self):
        self._settings: dict[str, Any] = {}
        self._load()

    def _load(self) -> None:
        """Load settings from file."""
        if SETTINGS_FILE.exists():
            try:
                self._settings = json.loads(SETTINGS_FILE.read_text())
            except (json.JSONDecodeError, OSError):
                self._settings = {}

    def _save(self) -> None:
        """Save settings to file."""
        try:
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(self._settings, indent=2))
        except OSError:
            pass

    def get(self, key: str, default: Any = None) -> Any:
        """Get a setting value."""
        return self._settings.get(key, default)

    def set(self, key: str, value: Any) -> None:
        """Set a setting value."""
        self._settings[key] = value
        self._save()

    # Google Drive specific
    def get_gdrive_folder_id(self) -> str:
        """Get the Google Drive folder ID."""
        return self.get("gdrive_folder_id", "")

    def set_gdrive_folder_id(self, folder_id: str) -> None:
        """Set the Google Drive folder ID."""
        self.set("gdrive_folder_id", folder_id)

    def get_gdrive_folder_name(self) -> str:
        """Get the Google Drive folder display name."""
        return self.get("gdrive_folder_name", "My Drive (Root)")

    def set_gdrive_folder_name(self, name: str) -> None:
        """Set the Google Drive folder display name."""
        self.set("gdrive_folder_name", name)


# Convenience functions for backwards compatibility
def load_settings() -> dict[str, Any]:
    """Load settings from JSON file."""
    if SETTINGS_FILE.exists():
        try:
            return json.loads(SETTINGS_FILE.read_text())
        except (json.JSONDecodeError, OSError):
            return {}
    return {}


def save_settings(settings: dict[str, Any]) -> bool:
    """Save settings to JSON file."""
    try:
        SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
        SETTINGS_FILE.write_text(json.dumps(settings, indent=2))
        return True
    except OSError:
        return False


def get_setting(key: str, default: Any = None) -> Any:
    """Get a specific setting value."""
    settings = load_settings()
    return settings.get(key, default)


def set_setting(key: str, value: Any) -> bool:
    """Set a specific setting value."""
    settings = load_settings()
    settings[key] = value
    return save_settings(settings)
