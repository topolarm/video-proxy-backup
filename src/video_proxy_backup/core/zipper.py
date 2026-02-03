"""ZIP archive creation with progress tracking."""

import os
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable


@dataclass
class ZipProgress:
    """Progress information for ZIP creation."""
    current_file: str
    files_processed: int
    total_files: int
    bytes_processed: int
    total_bytes: int

    @property
    def percent(self) -> float:
        """Get progress percentage."""
        if self.total_bytes == 0:
            return 0.0
        return (self.bytes_processed / self.total_bytes) * 100


@dataclass
class ZipResult:
    """Result of ZIP creation."""
    success: bool
    zip_path: Path | None = None
    zip_size: int = 0
    error: str | None = None


ProgressCallback = Callable[[ZipProgress], None]


def create_zip(
    source_folder: Path,
    output_path: Path | None = None,
    progress_callback: ProgressCallback | None = None,
) -> ZipResult:
    """
    Create a ZIP archive from a folder.

    Args:
        source_folder: Folder to compress
        output_path: Optional output path (default: source_folder.zip)
        progress_callback: Optional progress callback

    Returns:
        ZipResult with path and size info
    """
    try:
        if output_path is None:
            output_path = source_folder.parent / f"{source_folder.name}.zip"

        # Collect all files and calculate total size
        files_to_zip = []
        total_size = 0

        for root, _, files in os.walk(source_folder):
            for file in files:
                file_path = Path(root) / file
                files_to_zip.append(file_path)
                total_size += file_path.stat().st_size

        if not files_to_zip:
            return ZipResult(
                success=False,
                error="No files to compress",
            )

        # Create ZIP with compression
        bytes_processed = 0

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for idx, file_path in enumerate(files_to_zip):
                # Calculate relative path within the zip
                arcname = file_path.relative_to(source_folder.parent)

                if progress_callback:
                    progress_callback(ZipProgress(
                        current_file=file_path.name,
                        files_processed=idx,
                        total_files=len(files_to_zip),
                        bytes_processed=bytes_processed,
                        total_bytes=total_size,
                    ))

                zipf.write(file_path, arcname)
                bytes_processed += file_path.stat().st_size

        # Final progress
        if progress_callback:
            progress_callback(ZipProgress(
                current_file="",
                files_processed=len(files_to_zip),
                total_files=len(files_to_zip),
                bytes_processed=total_size,
                total_bytes=total_size,
            ))

        return ZipResult(
            success=True,
            zip_path=output_path,
            zip_size=output_path.stat().st_size,
        )

    except Exception as e:
        return ZipResult(
            success=False,
            error=str(e),
        )
