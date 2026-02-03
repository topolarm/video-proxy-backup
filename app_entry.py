#!/usr/bin/env python3
"""Entry point for PyInstaller build."""

import sys
from pathlib import Path

# Handle PyInstaller bundle
if getattr(sys, 'frozen', False):
    # Running as bundled app
    base_path = Path(sys._MEIPASS)
else:
    # Running as script
    base_path = Path(__file__).parent

# Add src to path for imports
src_path = base_path / "src"
if src_path.exists():
    sys.path.insert(0, str(src_path))

from video_proxy_backup.main import main

if __name__ == "__main__":
    main()
