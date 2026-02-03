"""Main entry point for Video Proxy Backup."""

import sys
from PySide6.QtWidgets import QApplication
from .gui.main_window import MainWindow


def main():
    """Main entry point."""
    app = QApplication(sys.argv)
    app.setApplicationName("Video Proxy Backup")
    app.setOrganizationName("VideoProxyBackup")

    # Set app style
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
