"""Main application window."""

import time
from pathlib import Path
from threading import Thread

from PySide6.QtCore import Qt, Signal, Slot, QTimer
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QProgressBar,
    QCheckBox,
    QGroupBox,
    QMessageBox,
    QTextEdit,
)

from ..core.converter import convert_folder, ConversionProgress
from ..core.zipper import create_zip, ZipProgress
from ..core import gdrive_uploader
from ..utils.settings_manager import SettingsManager
from ..utils.constants import GDRIVE_TOKEN_FILE
from .gdrive_config_dialog import GDriveConfigDialog


def format_time(seconds: float) -> str:
    """Format seconds to human-readable time."""
    if seconds < 60:
        return f"{int(seconds)}s"
    elif seconds < 3600:
        mins = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{mins}m {secs}s"
    else:
        hours = int(seconds // 3600)
        mins = int((seconds % 3600) // 60)
        return f"{hours}h {mins}m"


def format_size(bytes_: int) -> str:
    """Format bytes to human-readable size."""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if bytes_ < 1024:
            return f"{bytes_:.1f} {unit}"
        bytes_ /= 1024
    return f"{bytes_:.1f} TB"


class MainWindow(QMainWindow):
    """Main application window."""

    # Signals for thread-safe UI updates
    conversion_progress = Signal(object)
    conversion_done = Signal(object)
    zip_progress = Signal(object)
    zip_done = Signal(object)
    upload_progress = Signal(object)
    upload_done = Signal(object)
    log_message = Signal(str)

    def __init__(self):
        super().__init__()
        self.setWindowTitle("Video Proxy Backup")
        self.setMinimumSize(600, 500)
        self.settings = SettingsManager()

        self._source_folder: Path | None = None
        self._is_running = False
        self._worker_thread: Thread | None = None

        self._setup_ui()
        self._connect_signals()
        self._update_gdrive_status()

    def _setup_ui(self):
        """Set up the UI."""
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Title
        title = QLabel("Video Proxy Backup")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        subtitle = QLabel("Convert videos to smaller proxies for cloud backup")
        subtitle.setStyleSheet("color: #666; margin-bottom: 10px;")
        layout.addWidget(subtitle)

        # Source folder selection
        source_group = QGroupBox("Source Folder")
        source_layout = QVBoxLayout(source_group)

        folder_row = QHBoxLayout()
        self.folder_label = QLabel("No folder selected")
        self.folder_label.setStyleSheet("color: #666;")
        folder_row.addWidget(self.folder_label, 1)

        self.browse_btn = QPushButton("Browse...")
        self.browse_btn.clicked.connect(self._on_browse)
        folder_row.addWidget(self.browse_btn)
        source_layout.addLayout(folder_row)

        layout.addWidget(source_group)

        # Google Drive option
        gdrive_group = QGroupBox("Google Drive Backup")
        gdrive_layout = QVBoxLayout(gdrive_group)

        gdrive_row = QHBoxLayout()
        self.gdrive_checkbox = QCheckBox("Upload to Google Drive after conversion")
        gdrive_row.addWidget(self.gdrive_checkbox)

        self.gdrive_config_btn = QPushButton("Configure...")
        self.gdrive_config_btn.clicked.connect(self._on_configure_gdrive)
        gdrive_row.addWidget(self.gdrive_config_btn)
        gdrive_layout.addLayout(gdrive_row)

        self.gdrive_status_label = QLabel()
        self.gdrive_status_label.setStyleSheet("color: #666; font-size: 12px;")
        gdrive_layout.addWidget(self.gdrive_status_label)

        layout.addWidget(gdrive_group)

        # Progress section
        progress_group = QGroupBox("Progress")
        progress_layout = QVBoxLayout(progress_group)

        # Status label
        self.status_label = QLabel("Ready")
        self.status_label.setStyleSheet("font-weight: bold;")
        progress_layout.addWidget(self.status_label)

        # Current file
        self.current_file_label = QLabel("")
        self.current_file_label.setStyleSheet("color: #666; font-size: 12px;")
        progress_layout.addWidget(self.current_file_label)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setMinimum(0)
        self.progress_bar.setMaximum(100)
        self.progress_bar.setValue(0)
        progress_layout.addWidget(self.progress_bar)

        # ETA and stats
        stats_row = QHBoxLayout()
        self.eta_label = QLabel("")
        stats_row.addWidget(self.eta_label)
        stats_row.addStretch()
        self.speed_label = QLabel("")
        stats_row.addWidget(self.speed_label)
        progress_layout.addLayout(stats_row)

        layout.addWidget(progress_group)

        # Log output
        log_group = QGroupBox("Log")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        self.log_text.setStyleSheet("font-family: monospace; font-size: 11px;")
        log_layout.addWidget(self.log_text)
        layout.addWidget(log_group)

        # Buttons
        button_row = QHBoxLayout()
        button_row.addStretch()

        self.start_btn = QPushButton("Start Conversion")
        self.start_btn.setStyleSheet(
            "QPushButton { background-color: #22c55e; color: white; "
            "padding: 12px 24px; border-radius: 4px; font-weight: bold; }"
            "QPushButton:hover { background-color: #16a34a; }"
            "QPushButton:disabled { background-color: #9ca3af; }"
        )
        self.start_btn.clicked.connect(self._on_start)
        self.start_btn.setEnabled(False)
        button_row.addWidget(self.start_btn)

        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.setStyleSheet(
            "QPushButton { background-color: #ef4444; color: white; "
            "padding: 12px 24px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #dc2626; }"
            "QPushButton:disabled { background-color: #9ca3af; }"
        )
        self.cancel_btn.clicked.connect(self._on_cancel)
        self.cancel_btn.setEnabled(False)
        button_row.addWidget(self.cancel_btn)

        layout.addLayout(button_row)

    def _connect_signals(self):
        """Connect signals to slots."""
        self.conversion_progress.connect(self._on_conversion_progress)
        self.conversion_done.connect(self._on_conversion_done)
        self.zip_progress.connect(self._on_zip_progress)
        self.zip_done.connect(self._on_zip_done)
        self.upload_progress.connect(self._on_upload_progress)
        self.upload_done.connect(self._on_upload_done)
        self.log_message.connect(self._append_log)

    def _update_gdrive_status(self):
        """Update Google Drive status display."""
        if GDRIVE_TOKEN_FILE.exists():
            folder_name = self.settings.get_gdrive_folder_name()
            self.gdrive_status_label.setText(f"Connected - uploads to: {folder_name}")
            self.gdrive_checkbox.setEnabled(True)
        else:
            self.gdrive_status_label.setText("Not configured - click Configure to set up")
            self.gdrive_checkbox.setEnabled(False)
            self.gdrive_checkbox.setChecked(False)

    @Slot()
    def _on_browse(self):
        """Open folder browser."""
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Video Folder",
            str(Path.home()),
        )
        if folder:
            self._source_folder = Path(folder)
            self.folder_label.setText(str(self._source_folder))
            self.folder_label.setStyleSheet("color: black;")
            self.start_btn.setEnabled(True)
            self._append_log(f"Selected folder: {folder}")

    @Slot()
    def _on_configure_gdrive(self):
        """Open Google Drive configuration dialog."""
        dialog = GDriveConfigDialog(self)
        dialog.exec()
        self._update_gdrive_status()

    @Slot()
    def _on_start(self):
        """Start the conversion process."""
        if not self._source_folder:
            return

        # Validate Google Drive if enabled
        if self.gdrive_checkbox.isChecked():
            if not GDRIVE_TOKEN_FILE.exists():
                QMessageBox.warning(
                    self,
                    "Google Drive Not Configured",
                    "Please configure Google Drive first.",
                )
                return

        self._is_running = True
        self.start_btn.setEnabled(False)
        self.cancel_btn.setEnabled(True)
        self.browse_btn.setEnabled(False)
        self.gdrive_checkbox.setEnabled(False)
        self.gdrive_config_btn.setEnabled(False)

        # Start worker thread
        self._worker_thread = Thread(target=self._run_workflow, daemon=True)
        self._worker_thread.start()

    @Slot()
    def _on_cancel(self):
        """Cancel the conversion."""
        self._is_running = False
        self.status_label.setText("Cancelling...")
        self._append_log("Cancellation requested...")

    def _run_workflow(self):
        """Run the full workflow in a background thread."""
        try:
            # Phase 1: Convert videos
            self.log_message.emit("Starting video conversion...")

            result = convert_folder(
                self._source_folder,
                progress_callback=lambda p: self.conversion_progress.emit(p),
            )

            self.conversion_done.emit(result)

            if not result.success and result.converted_files == 0:
                return

            # Check if cancelled
            if not self._is_running:
                self.log_message.emit("Cancelled by user.")
                return

            # Phase 2: ZIP if Google Drive enabled
            if self.gdrive_checkbox.isChecked() and result.output_folder:
                self.log_message.emit("Creating ZIP archive...")

                zip_result = create_zip(
                    result.output_folder,
                    progress_callback=lambda p: self.zip_progress.emit(p),
                )

                self.zip_done.emit(zip_result)

                if not zip_result.success:
                    return

                # Check if cancelled
                if not self._is_running:
                    self.log_message.emit("Cancelled by user.")
                    return

                # Phase 3: Upload to Google Drive
                self.log_message.emit("Uploading to Google Drive...")

                folder_id = self.settings.get_gdrive_folder_id() or None

                upload_result = gdrive_uploader.upload_file(
                    zip_result.zip_path,
                    folder_id=folder_id,
                    progress_callback=lambda p: self.upload_progress.emit(p),
                )

                self.upload_done.emit(upload_result)

        except Exception as e:
            self.log_message.emit(f"Error: {str(e)}")
        finally:
            self._is_running = False

    @Slot(object)
    def _on_conversion_progress(self, progress: ConversionProgress):
        """Handle conversion progress update."""
        self.status_label.setText(
            f"Converting: {progress.current_file_index}/{progress.total_files}"
        )
        self.current_file_label.setText(progress.current_file)
        self.progress_bar.setValue(int(progress.overall_progress_percent))

        if progress.eta_seconds is not None:
            self.eta_label.setText(f"ETA: {format_time(progress.eta_seconds)}")
        else:
            elapsed = progress.elapsed_seconds
            remaining = 60 - elapsed
            if remaining > 0:
                self.eta_label.setText(f"Calculating ETA in {int(remaining)}s...")
            else:
                self.eta_label.setText("Calculating ETA...")

        self.speed_label.setText(f"Speed: {progress.current_speed}")

    @Slot(object)
    def _on_conversion_done(self, result):
        """Handle conversion completion."""
        if result.error:
            self._append_log(f"Error: {result.error}")
            self._reset_ui()
            return

        compression = 0
        if result.total_size_input > 0:
            compression = (1 - result.total_size_output / result.total_size_input) * 100

        self._append_log(
            f"Conversion complete: {result.converted_files}/{result.total_files} files"
        )
        self._append_log(
            f"Size: {format_size(result.total_size_input)} → "
            f"{format_size(result.total_size_output)} ({compression:.1f}% reduction)"
        )
        self._append_log(f"Output: {result.output_folder}")

        if result.failed_files:
            self._append_log(f"Failed files: {', '.join(result.failed_files)}")

        if not self.gdrive_checkbox.isChecked():
            self._reset_ui()
            QMessageBox.information(
                self,
                "Complete",
                f"Conversion complete!\n\n"
                f"Converted: {result.converted_files} files\n"
                f"Output: {result.output_folder}",
            )

    @Slot(object)
    def _on_zip_progress(self, progress: ZipProgress):
        """Handle ZIP progress update."""
        self.status_label.setText(
            f"Creating ZIP: {progress.files_processed}/{progress.total_files}"
        )
        self.current_file_label.setText(progress.current_file)
        self.progress_bar.setValue(int(progress.percent))
        self.eta_label.setText("")
        self.speed_label.setText("")

    @Slot(object)
    def _on_zip_done(self, result):
        """Handle ZIP completion."""
        if result.error:
            self._append_log(f"ZIP Error: {result.error}")
            self._reset_ui()
            return

        self._append_log(
            f"ZIP created: {result.zip_path.name} ({format_size(result.zip_size)})"
        )

    @Slot(object)
    def _on_upload_progress(self, progress):
        """Handle upload progress update."""
        self.status_label.setText("Uploading to Google Drive...")
        self.current_file_label.setText(progress.file_name)
        self.progress_bar.setValue(int(progress.percent))
        self.eta_label.setText(
            f"{format_size(progress.bytes_uploaded)} / {format_size(progress.total_bytes)}"
        )

    @Slot(object)
    def _on_upload_done(self, result):
        """Handle upload completion."""
        self._reset_ui()

        if result.error:
            self._append_log(f"Upload Error: {result.error}")
            QMessageBox.warning(self, "Upload Failed", f"Upload failed:\n{result.error}")
            return

        self._append_log(f"Upload complete! File ID: {result.file_id}")

        QMessageBox.information(
            self,
            "Complete",
            f"Backup complete!\n\n"
            f"File uploaded to Google Drive.\n"
            f"URL: {result.file_url or 'N/A'}",
        )

    @Slot(str)
    def _append_log(self, message: str):
        """Append message to log."""
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.append(f"[{timestamp}] {message}")

    def _reset_ui(self):
        """Reset UI to ready state."""
        self._is_running = False
        self.start_btn.setEnabled(True)
        self.cancel_btn.setEnabled(False)
        self.browse_btn.setEnabled(True)
        self._update_gdrive_status()
        self.status_label.setText("Ready")
        self.current_file_label.setText("")
        self.progress_bar.setValue(0)
        self.eta_label.setText("")
        self.speed_label.setText("")
