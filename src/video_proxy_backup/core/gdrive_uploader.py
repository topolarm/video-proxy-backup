"""Google Drive upload with OAuth authentication."""

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..utils.constants import (
    GDRIVE_CREDENTIALS_FILE,
    GDRIVE_SCOPES,
    GDRIVE_TOKEN_FILE,
    SETTINGS_DIR,
)


@dataclass
class UploadProgress:
    """Progress information for upload."""

    bytes_uploaded: int
    total_bytes: int
    file_name: str

    @property
    def percent(self) -> float:
        """Get progress percentage."""
        if self.total_bytes == 0:
            return 0.0
        return (self.bytes_uploaded / self.total_bytes) * 100


@dataclass
class UploadResult:
    """Result of upload operation."""

    success: bool
    file_id: str | None = None
    file_url: str | None = None
    folder_url: str | None = None
    error: str | None = None


ProgressCallback = Callable[[UploadProgress], None]


def is_configured() -> bool:
    """Check if Google Drive is configured."""
    return GDRIVE_TOKEN_FILE.exists() or GDRIVE_CREDENTIALS_FILE.exists()


def get_credentials_path() -> Path:
    """Get the path where credentials should be stored."""
    SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
    return GDRIVE_CREDENTIALS_FILE


def save_credentials_file(source_path: Path) -> bool:
    """
    Save OAuth credentials file from user-provided path.

    Args:
        source_path: Path to credentials.json from Google Cloud Console

    Returns:
        True if saved successfully
    """
    try:
        import shutil
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        shutil.copy(source_path, GDRIVE_CREDENTIALS_FILE)
        return True
    except (OSError, IOError):
        return False


def authenticate() -> bool:
    """
    Run OAuth authentication flow.

    Opens browser for user to authenticate.
    Stores token for future use.

    Returns:
        True if authentication successful
    """
    try:
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow

        if not GDRIVE_CREDENTIALS_FILE.exists():
            return False

        flow = InstalledAppFlow.from_client_secrets_file(
            str(GDRIVE_CREDENTIALS_FILE),
            GDRIVE_SCOPES,
        )

        # Run local server for OAuth callback
        credentials = flow.run_local_server(port=0)

        # Save the token
        SETTINGS_DIR.mkdir(parents=True, exist_ok=True)
        with open(GDRIVE_TOKEN_FILE, "w") as token_file:
            token_file.write(credentials.to_json())

        return True

    except Exception:
        return False


def get_service():
    """
    Get authenticated Google Drive service.

    Returns:
        Google Drive API service object, or None if not authenticated
    """
    try:
        from google.oauth2.credentials import Credentials
        from google.auth.transport.requests import Request
        from googleapiclient.discovery import build

        credentials = None

        # Load existing token
        if GDRIVE_TOKEN_FILE.exists():
            credentials = Credentials.from_authorized_user_file(
                str(GDRIVE_TOKEN_FILE), GDRIVE_SCOPES
            )

        # Refresh if expired
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
            # Save refreshed token
            with open(GDRIVE_TOKEN_FILE, "w") as token_file:
                token_file.write(credentials.to_json())

        if not credentials or not credentials.valid:
            return None

        return build("drive", "v3", credentials=credentials)

    except Exception:
        return None


def upload_file(
    file_path: Path,
    folder_id: str | None = None,
    progress_callback: ProgressCallback | None = None,
) -> UploadResult:
    """
    Upload a file to Google Drive.

    Args:
        file_path: Path to file to upload
        folder_id: Optional Drive folder ID to upload to
        progress_callback: Optional progress callback

    Returns:
        UploadResult with file info or error
    """
    try:
        from googleapiclient.http import MediaFileUpload

        service = get_service()
        if not service:
            return UploadResult(
                success=False,
                error="Not authenticated. Please configure Google Drive first.",
            )

        file_size = file_path.stat().st_size

        # File metadata
        file_metadata = {"name": file_path.name}
        if folder_id:
            file_metadata["parents"] = [folder_id]

        # Create media upload with resumable=True for progress tracking
        media = MediaFileUpload(
            str(file_path),
            resumable=True,
            chunksize=1024 * 1024,  # 1MB chunks
        )

        # Create upload request
        request = service.files().create(
            body=file_metadata,
            media_body=media,
            fields="id, webViewLink",
        )

        # Execute with progress
        response = None
        bytes_uploaded = 0

        while response is None:
            status, response = request.next_chunk()
            if status:
                bytes_uploaded = int(status.resumable_progress)
                if progress_callback:
                    progress_callback(
                        UploadProgress(
                            bytes_uploaded=bytes_uploaded,
                            total_bytes=file_size,
                            file_name=file_path.name,
                        )
                    )

        # Final progress update
        if progress_callback:
            progress_callback(
                UploadProgress(
                    bytes_uploaded=file_size,
                    total_bytes=file_size,
                    file_name=file_path.name,
                )
            )

        # Build folder URL if we uploaded to a folder
        folder_url = None
        if folder_id:
            folder_url = get_folder_url(folder_id)

        return UploadResult(
            success=True,
            file_id=response.get("id"),
            file_url=response.get("webViewLink"),
            folder_url=folder_url,
        )

    except Exception as e:
        error_str = str(e)
        # Provide helpful error messages
        if "403" in error_str:
            if "Drive API" in error_str or "not enabled" in error_str.lower():
                error_str = "Google Drive API is not enabled. Go to Google Cloud Console > APIs & Services > Enable APIs > Search 'Google Drive API' > Enable"
            elif "access" in error_str.lower():
                error_str = "Access denied. Try re-authenticating: Configure > Revoke Access > Authenticate again"
        return UploadResult(
            success=False,
            error=error_str,
        )


def create_folder(name: str, parent_id: str | None = None) -> str | None:
    """
    Create a folder on Google Drive.

    Args:
        name: Folder name
        parent_id: Optional parent folder ID

    Returns:
        Folder ID if created, None on error
    """
    try:
        service = get_service()
        if not service:
            return None

        file_metadata = {
            "name": name,
            "mimeType": "application/vnd.google-apps.folder",
        }
        if parent_id:
            file_metadata["parents"] = [parent_id]

        folder = service.files().create(
            body=file_metadata,
            fields="id",
        ).execute()

        return folder.get("id")

    except Exception:
        return None


def revoke_access() -> bool:
    """
    Revoke Google Drive access and delete stored tokens.

    Returns:
        True if successful
    """
    try:
        if GDRIVE_TOKEN_FILE.exists():
            GDRIVE_TOKEN_FILE.unlink()
        return True
    except OSError:
        return False


def list_folders(parent_id: str | None = None) -> list[dict]:
    """
    List folders on Google Drive.

    Args:
        parent_id: Optional parent folder ID (None = root)

    Returns:
        List of folder dicts with 'id' and 'name'
    """
    try:
        service = get_service()
        if not service:
            return []

        query = "mimeType='application/vnd.google-apps.folder' and trashed=false"
        if parent_id:
            query += f" and '{parent_id}' in parents"
        else:
            query += " and 'root' in parents"

        results = service.files().list(
            q=query,
            spaces='drive',
            fields='files(id, name)',
            orderBy='name',
        ).execute()

        return results.get('files', [])

    except Exception:
        return []


def get_folder_url(folder_id: str) -> str:
    """Get the web URL for a Google Drive folder."""
    return f"https://drive.google.com/drive/folders/{folder_id}"


def test_connection() -> tuple[bool, str]:
    """
    Test Google Drive connection.

    Returns:
        Tuple of (success, error_message)
    """
    try:
        service = get_service()
        if not service:
            return False, "Not authenticated"

        # Try to list files to test connection
        service.files().list(pageSize=1).execute()
        return True, ""

    except Exception as e:
        error_str = str(e)
        if "403" in error_str:
            if "Drive API" in error_str:
                return False, "Google Drive API is not enabled. Please enable it in Google Cloud Console."
            else:
                return False, "Access denied. Please re-authenticate with Google Drive."
        return False, error_str
