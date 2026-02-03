"""Google Drive configuration dialog."""

from pathlib import Path

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QMessageBox,
    QListWidget,
    QListWidgetItem,
    QGroupBox,
)

from ..core import gdrive_uploader
from ..utils.constants import GDRIVE_CREDENTIALS_FILE, GDRIVE_TOKEN_FILE
from ..utils.settings_manager import SettingsManager


class GDriveConfigDialog(QDialog):
    """Dialog for configuring Google Drive integration."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Google Drive Configuration")
        self.setMinimumWidth(450)
        self.setModal(True)
        self.settings = SettingsManager()

        # Folder navigation state
        self._current_parent_id: str | None = None
        self._folder_path: list[tuple[str | None, str]] = []
        self._selected_folder_id: str | None = None
        self._selected_folder_name: str = "My Drive (Root)"

        self._setup_ui()
        self._update_status()

    def _setup_ui(self):
        """Set up the dialog UI."""
        layout = QVBoxLayout(self)
        layout.setSpacing(16)
        layout.setContentsMargins(20, 20, 20, 20)

        # Status
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        # Instructions
        instructions = QLabel(
            "To use Google Drive backup:\n\n"
            "1. Go to Google Cloud Console\n"
            "2. Create a project and enable Drive API\n"
            "3. Create OAuth credentials (Desktop app)\n"
            "4. Download credentials.json\n"
            "5. Import the file below and authenticate"
        )
        instructions.setStyleSheet("color: #666; font-size: 12px;")
        instructions.setWordWrap(True)
        layout.addWidget(instructions)

        # Import credentials button
        self.import_btn = QPushButton("Import credentials.json")
        self.import_btn.setStyleSheet(
            "QPushButton { background-color: #3b82f6; color: white; "
            "padding: 10px 20px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #2563eb; }"
        )
        self.import_btn.clicked.connect(self._on_import)
        layout.addWidget(self.import_btn)

        # Authenticate button
        self.auth_btn = QPushButton("Authenticate with Google")
        self.auth_btn.setStyleSheet(
            "QPushButton { background-color: #22c55e; color: white; "
            "padding: 10px 20px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #16a34a; }"
            "QPushButton:disabled { background-color: #9ca3af; }"
        )
        self.auth_btn.clicked.connect(self._on_authenticate)
        layout.addWidget(self.auth_btn)

        # Target folder selection
        self.folder_group = QGroupBox("Upload Destination")
        folder_layout = QVBoxLayout(self.folder_group)

        selection_row = QHBoxLayout()
        selection_row.addWidget(QLabel("Selected:"))
        self.selected_label = QLabel("My Drive (Root)")
        self.selected_label.setStyleSheet("font-weight: bold;")
        selection_row.addWidget(self.selected_label, 1)
        folder_layout.addLayout(selection_row)

        nav_row = QHBoxLayout()
        self.back_btn = QPushButton("← Back")
        self.back_btn.setEnabled(False)
        self.back_btn.clicked.connect(self._on_navigate_back)
        nav_row.addWidget(self.back_btn)

        self.select_current_btn = QPushButton("Select This Folder")
        self.select_current_btn.clicked.connect(self._on_select_current_folder)
        nav_row.addWidget(self.select_current_btn)

        self.refresh_folders_btn = QPushButton("Refresh")
        self.refresh_folders_btn.clicked.connect(self._on_refresh_folders)
        nav_row.addWidget(self.refresh_folders_btn)
        folder_layout.addLayout(nav_row)

        self.folder_list = QListWidget()
        self.folder_list.setMinimumHeight(150)
        self.folder_list.itemDoubleClicked.connect(self._on_folder_double_clicked)
        folder_layout.addWidget(self.folder_list)

        folder_hint = QLabel("Double-click folder to enter, or click 'Select This Folder'")
        folder_hint.setStyleSheet("color: #666; font-size: 11px;")
        folder_layout.addWidget(folder_hint)

        layout.addWidget(self.folder_group)

        # Revoke button
        self.revoke_btn = QPushButton("Revoke Access")
        self.revoke_btn.setStyleSheet(
            "QPushButton { background-color: #ef4444; color: white; "
            "padding: 10px 20px; border-radius: 4px; }"
            "QPushButton:hover { background-color: #dc2626; }"
            "QPushButton:disabled { background-color: #9ca3af; }"
        )
        self.revoke_btn.clicked.connect(self._on_revoke)
        layout.addWidget(self.revoke_btn)

        # Close button
        button_row = QHBoxLayout()
        button_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.accept)
        button_row.addWidget(close_btn)
        layout.addLayout(button_row)

    def _update_status(self):
        """Update the status display."""
        has_credentials = GDRIVE_CREDENTIALS_FILE.exists()
        has_token = GDRIVE_TOKEN_FILE.exists()

        if has_token:
            folder_name = self.settings.get_gdrive_folder_name()
            self.status_label.setText(
                f"<b>Connected to Google Drive</b><br>"
                f"Uploads will go to: <b>{folder_name}</b>"
            )
            self.status_label.setStyleSheet(
                "background-color: #f0fdf4; padding: 10px; border-radius: 4px;"
            )
            self.auth_btn.setEnabled(False)
            self.revoke_btn.setEnabled(True)
            self.folder_group.setVisible(True)
            self._load_folders()
        elif has_credentials:
            self.status_label.setText(
                "<b>Credentials imported</b><br>"
                "Click 'Authenticate' to connect to Google Drive."
            )
            self.status_label.setStyleSheet(
                "background-color: #fef3c7; padding: 10px; border-radius: 4px;"
            )
            self.auth_btn.setEnabled(True)
            self.revoke_btn.setEnabled(False)
            self.folder_group.setVisible(False)
        else:
            self.status_label.setText(
                "<b>Not configured</b><br>"
                "Import your Google Cloud credentials to get started."
            )
            self.status_label.setStyleSheet(
                "background-color: #fef2f2; padding: 10px; border-radius: 4px;"
            )
            self.auth_btn.setEnabled(False)
            self.revoke_btn.setEnabled(False)
            self.folder_group.setVisible(False)

    def _load_folders(self):
        """Load folders from Google Drive."""
        self.folder_list.clear()

        if self._folder_path:
            self.back_btn.setEnabled(True)
        else:
            self.back_btn.setEnabled(False)

        if not hasattr(self, '_initial_load_done'):
            self._initial_load_done = True
            saved_id = self.settings.get_gdrive_folder_id()
            saved_name = self.settings.get_gdrive_folder_name()
            if saved_id:
                self._selected_folder_id = saved_id
                self._selected_folder_name = saved_name
            self.selected_label.setText(self._selected_folder_name)

        folders = gdrive_uploader.list_folders(self._current_parent_id)
        if not folders:
            item = QListWidgetItem("(no subfolders)")
            item.setData(Qt.ItemDataRole.UserRole, None)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            self.folder_list.addItem(item)
        else:
            for folder in folders:
                item = QListWidgetItem(f"📁 {folder['name']}")
                item.setData(Qt.ItemDataRole.UserRole, folder['id'])
                item.setData(Qt.ItemDataRole.UserRole + 1, folder['name'])
                self.folder_list.addItem(item)

    @Slot(QListWidgetItem)
    def _on_folder_double_clicked(self, item):
        """Navigate into the folder."""
        folder_id = item.data(Qt.ItemDataRole.UserRole)
        if folder_id is None:
            return
        folder_name = item.data(Qt.ItemDataRole.UserRole + 1)
        self._folder_path.append((folder_id, folder_name))
        self._current_parent_id = folder_id
        self._load_folders()

    @Slot()
    def _on_navigate_back(self):
        """Navigate to parent folder."""
        if self._folder_path:
            self._folder_path.pop()
            if self._folder_path:
                self._current_parent_id = self._folder_path[-1][0]
            else:
                self._current_parent_id = None
            self._load_folders()

    @Slot()
    def _on_select_current_folder(self):
        """Select the current folder as upload destination."""
        if self._folder_path:
            self._selected_folder_id = self._current_parent_id
            self._selected_folder_name = " / ".join(name for _, name in self._folder_path)
        else:
            self._selected_folder_id = None
            self._selected_folder_name = "My Drive (Root)"

        self.settings.set_gdrive_folder_id(self._selected_folder_id or "")
        self.settings.set_gdrive_folder_name(self._selected_folder_name)
        self.selected_label.setText(self._selected_folder_name)
        self._update_status()

        # Show confirmation and close dialog
        QMessageBox.information(
            self,
            "Folder Selected",
            f"Upload destination set to:\n{self._selected_folder_name}",
        )
        self.accept()  # Close dialog

    @Slot()
    def _on_refresh_folders(self):
        """Refresh folder list."""
        self._load_folders()

    @Slot()
    def _on_import(self):
        """Import credentials file."""
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select credentials.json",
            str(Path.home() / "Downloads"),
            "JSON files (*.json)",
        )

        if file_path:
            if gdrive_uploader.save_credentials_file(Path(file_path)):
                QMessageBox.information(
                    self,
                    "Success",
                    "Credentials imported successfully.\n"
                    "Click 'Authenticate' to connect.",
                )
                self._update_status()
            else:
                QMessageBox.critical(self, "Error", "Failed to import credentials.")

    @Slot()
    def _on_authenticate(self):
        """Run OAuth authentication."""
        self.auth_btn.setEnabled(False)
        self.auth_btn.setText("Opening browser...")

        try:
            if gdrive_uploader.authenticate():
                success, error = gdrive_uploader.test_connection()
                if success:
                    QMessageBox.information(
                        self, "Success", "Connected to Google Drive!"
                    )
                else:
                    QMessageBox.warning(
                        self, "Issue", f"Auth OK but connection test failed:\n{error}"
                    )
            else:
                QMessageBox.warning(
                    self, "Failed", "Authentication failed. Check credentials."
                )
        finally:
            self.auth_btn.setText("Authenticate with Google")
            self._update_status()

    @Slot()
    def _on_revoke(self):
        """Revoke access."""
        reply = QMessageBox.question(
            self,
            "Confirm",
            "Revoke Google Drive access?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )

        if reply == QMessageBox.StandardButton.Yes:
            gdrive_uploader.revoke_access()
            self.settings.set_gdrive_folder_id("")
            self.settings.set_gdrive_folder_name("My Drive (Root)")
            self._current_parent_id = None
            self._folder_path = []
            if hasattr(self, '_initial_load_done'):
                delattr(self, '_initial_load_done')
            self._selected_folder_id = None
            self._selected_folder_name = "My Drive (Root)"
            self._update_status()
