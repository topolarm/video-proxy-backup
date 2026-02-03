"""FFmpeg video converter with progress tracking."""

import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from ..utils.constants import VIDEO_EXTENSIONS, FFMPEG_SETTINGS


def get_ffmpeg_path() -> str:
    """Find ffmpeg executable path."""
    # Try common locations
    common_paths = [
        "/opt/homebrew/bin/ffmpeg",  # Apple Silicon Homebrew
        "/usr/local/bin/ffmpeg",      # Intel Homebrew
        "/usr/bin/ffmpeg",            # System
    ]
    for path in common_paths:
        if os.path.exists(path):
            return path
    # Fallback to PATH
    return shutil.which("ffmpeg") or "ffmpeg"


def get_ffprobe_path() -> str:
    """Find ffprobe executable path."""
    common_paths = [
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "/usr/bin/ffprobe",
    ]
    for path in common_paths:
        if os.path.exists(path):
            return path
    return shutil.which("ffprobe") or "ffprobe"


@dataclass
class ConversionProgress:
    """Progress information for a conversion."""
    current_file: str
    current_file_index: int
    total_files: int
    file_progress_percent: float
    overall_progress_percent: float
    elapsed_seconds: float
    eta_seconds: float | None  # None until 60s have passed
    current_speed: str  # e.g., "1.5x"
    status: str  # "converting", "done", "error"


@dataclass
class ConversionResult:
    """Result of the conversion process."""
    success: bool
    output_folder: Path | None
    total_files: int
    converted_files: int
    failed_files: list[str]
    total_size_input: int
    total_size_output: int
    error: str | None = None


ProgressCallback = Callable[[ConversionProgress], None]


def get_video_duration(file_path: Path) -> float | None:
    """Get video duration in seconds using ffprobe."""
    try:
        result = subprocess.run(
            [
                get_ffprobe_path(),
                "-v", "error",
                "-show_entries", "format=duration",
                "-of", "default=noprint_wrappers=1:nokey=1",
                str(file_path),
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
    except (subprocess.TimeoutExpired, ValueError, OSError):
        pass
    return None


def find_video_files(source_folder: Path) -> list[Path]:
    """Find all video files in folder recursively."""
    video_files = []
    for root, _, files in os.walk(source_folder):
        for file in files:
            if Path(file).suffix.lower() in VIDEO_EXTENSIONS:
                video_files.append(Path(root) / file)
    return sorted(video_files)


def convert_video(
    input_path: Path,
    output_path: Path,
    progress_callback: Callable[[float, str], None] | None = None,
) -> bool:
    """
    Convert a single video file using FFmpeg.

    Args:
        input_path: Source video file
        output_path: Destination file path
        progress_callback: Called with (percent, speed_string)

    Returns:
        True if successful, False otherwise
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)

    duration = get_video_duration(input_path)

    # Build FFmpeg command based on encoder type
    codec = FFMPEG_SETTINGS["codec"]

    cmd = [
        get_ffmpeg_path(),
        "-y",  # Overwrite output
        "-i", str(input_path),
        "-vf", f"scale={FFMPEG_SETTINGS['resolution']},fps={FFMPEG_SETTINGS['framerate']}",
        "-c:v", codec,
    ]

    # VideoToolbox (hardware) vs software encoder settings
    if "videotoolbox" in codec:
        # Hardware encoder - use quality setting
        cmd.extend(["-q:v", str(FFMPEG_SETTINGS.get("quality", 60))])
        # Add profile if specified (for h264)
        if "profile" in FFMPEG_SETTINGS:
            cmd.extend(["-profile:v", FFMPEG_SETTINGS["profile"]])
    else:
        # Software encoder - use preset and crf
        cmd.extend([
            "-preset", FFMPEG_SETTINGS.get("preset", "medium"),
            "-crf", str(FFMPEG_SETTINGS.get("crf", 23)),
        ])

    cmd.extend([
        "-pix_fmt", FFMPEG_SETTINGS["pixel_format"],
        "-c:a", FFMPEG_SETTINGS["audio_codec"],
        "-b:a", FFMPEG_SETTINGS["audio_bitrate"],
        "-progress", "pipe:1",
        "-nostats",
        str(output_path),
    ])

    try:
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,  # Don't capture stderr to avoid blocking
            universal_newlines=True,
        )

        current_time = 0.0
        speed = "0x"

        while True:
            line = process.stdout.readline()
            if not line and process.poll() is not None:
                break

            if line.startswith("out_time_ms="):
                try:
                    time_ms = int(line.split("=")[1].strip())
                    current_time = time_ms / 1_000_000
                except ValueError:
                    pass
            elif line.startswith("speed="):
                speed = line.split("=")[1].strip()

            if progress_callback:
                if duration:
                    percent = min(100.0, (current_time / duration) * 100)
                else:
                    percent = 0.0  # Can't calculate without duration
                progress_callback(percent, speed)

        return process.returncode == 0

    except (OSError, subprocess.SubprocessError):
        return False


def convert_folder(
    source_folder: Path,
    progress_callback: ProgressCallback | None = None,
) -> ConversionResult:
    """
    Convert all video files in a folder.

    Creates output folder next to source with "_proxy" suffix.
    Preserves folder structure.
    """
    # Create output folder
    output_folder = source_folder.parent / f"{source_folder.name}_proxy"
    output_folder.mkdir(parents=True, exist_ok=True)

    # Find all video files
    video_files = find_video_files(source_folder)

    if not video_files:
        return ConversionResult(
            success=False,
            output_folder=output_folder,
            total_files=0,
            converted_files=0,
            failed_files=[],
            total_size_input=0,
            total_size_output=0,
            error="No video files found in the selected folder.",
        )

    # Calculate total input size
    total_size_input = sum(f.stat().st_size for f in video_files)

    converted_files = 0
    failed_files = []
    start_time = time.time()

    # Track progress for ETA calculation
    files_processed_after_warmup = 0
    time_after_warmup = 0.0
    warmup_complete = False

    for idx, input_file in enumerate(video_files):
        # Calculate relative path for output
        relative_path = input_file.relative_to(source_folder)
        output_file = output_folder / relative_path.with_suffix(".mp4")

        elapsed = time.time() - start_time

        # After 60 seconds, start calculating ETA
        if elapsed >= 60 and not warmup_complete:
            warmup_complete = True
            files_processed_after_warmup = 0
            time_after_warmup = time.time()

        # Capture current index for closure
        current_idx = idx
        current_file_name = input_file.name
        total = len(video_files)

        def file_progress(percent: float, speed: str,
                          _idx=current_idx, _name=current_file_name, _total=total):
            if progress_callback:
                overall = ((_idx + percent / 100) / _total) * 100
                current_elapsed = time.time() - start_time

                # Calculate ETA dynamically
                eta = None
                if warmup_complete and files_processed_after_warmup > 0:
                    time_per_file = (time.time() - time_after_warmup) / files_processed_after_warmup
                    remaining_files = _total - _idx - (percent / 100)
                    eta = time_per_file * remaining_files

                progress_callback(ConversionProgress(
                    current_file=_name,
                    current_file_index=_idx + 1,
                    total_files=_total,
                    file_progress_percent=percent,
                    overall_progress_percent=overall,
                    elapsed_seconds=current_elapsed,
                    eta_seconds=eta,
                    current_speed=speed,
                    status="converting",
                ))

        success = convert_video(input_file, output_file, file_progress)

        if success:
            converted_files += 1
            if warmup_complete:
                files_processed_after_warmup += 1
        else:
            failed_files.append(str(input_file))

    # Calculate output size
    total_size_output = sum(
        f.stat().st_size
        for f in output_folder.rglob("*")
        if f.is_file()
    )

    # Final progress update
    if progress_callback:
        progress_callback(ConversionProgress(
            current_file="",
            current_file_index=len(video_files),
            total_files=len(video_files),
            file_progress_percent=100,
            overall_progress_percent=100,
            elapsed_seconds=time.time() - start_time,
            eta_seconds=0,
            current_speed="",
            status="done",
        ))

    return ConversionResult(
        success=len(failed_files) == 0,
        output_folder=output_folder,
        total_files=len(video_files),
        converted_files=converted_files,
        failed_files=failed_files,
        total_size_input=total_size_input,
        total_size_output=total_size_output,
    )
