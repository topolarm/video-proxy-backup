#!/usr/bin/env python3
"""Build macOS .app bundle using PyInstaller."""

import subprocess
import sys
from pathlib import Path

# App configuration
APP_NAME = "Video Proxy Backup"
BUNDLE_ID = "com.videoproxybackup.app"
MAIN_SCRIPT = "app_entry.py"


def build():
    """Build the .app bundle."""
    print(f"Building {APP_NAME}...")

    # Check if PyInstaller is installed
    try:
        import PyInstaller
    except ImportError:
        print("PyInstaller not found. Installing...")
        subprocess.run([sys.executable, "-m", "pip", "install", "pyinstaller"], check=True)

    # PyInstaller command
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--name", APP_NAME,
        "--windowed",  # No console window
        "--onedir",    # Create a directory bundle
        "--noconfirm", # Overwrite output
        "--clean",     # Clean cache
        # macOS specific
        "--osx-bundle-identifier", BUNDLE_ID,
        # Hidden imports for PySide6 and Google API
        "--hidden-import", "PySide6.QtCore",
        "--hidden-import", "PySide6.QtWidgets",
        "--hidden-import", "PySide6.QtGui",
        "--hidden-import", "google.oauth2.credentials",
        "--hidden-import", "google_auth_oauthlib.flow",
        "--hidden-import", "google.auth.transport.requests",
        "--hidden-import", "googleapiclient.discovery",
        "--hidden-import", "googleapiclient.http",
        # Collect all data
        "--collect-all", "PySide6",
        "--collect-all", "google",
        "--collect-all", "googleapiclient",
        # Add src package
        "--add-data", "src:src",
        # Main script
        MAIN_SCRIPT,
    ]

    print("Running PyInstaller...")
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)

    print(f"\n✅ Build complete!")
    print(f"   App location: dist/{APP_NAME}.app")
    print(f"\nTo install, drag the .app to your Applications folder.")
    print(f"\n⚠️  Note: FFmpeg must be installed on the system (brew install ffmpeg)")


if __name__ == "__main__":
    build()
