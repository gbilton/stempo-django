"""Celery tasks driving the audio pipeline.

The FastAPI original ran these stages as Alpine shell-script workers pulling
from Redis lists; here each stage is a Celery task shelling out to the same
tools: SoX (pitch shift), ffmpeg (EBU R128 loudness), Demucs (stems).
"""

import subprocess
import time
from pathlib import Path

from celery import shared_task
from django.conf import settings

from . import progress
from .models import JobHistory, Song, Stem


class PipelineError(Exception):
    pass


def _run(cmd: list[str], timeout: int = 1800):
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if result.returncode != 0:
        tool = cmd[0]
        raise PipelineError(f"{tool} failed: {result.stderr.strip()[-500:]}")


def _output_path(song: Song, suffix: str) -> Path:
    out_dir = Path(settings.MEDIA_ROOT) / "processed" / str(song.id)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem_name = Path(song.original_file.name).stem
    return out_dir / f"{stem_name}.{suffix}.mp3"


def _relative(path: Path) -> str:
    return str(path.relative_to(settings.MEDIA_ROOT))


def _finish(song: Song, kind: str, started: float, error: str | None = None):
    JobHistory.objects.create(
        song=song,
        kind=kind,
        outcome=JobHistory.Outcome.ERROR if error else JobHistory.Outcome.DONE,
        duration_s=round(time.monotonic() - started, 2),
        detail=error or "",
    )
    if error:
        song.status = Song.Status.ERROR
        song.save(update_fields=["status", "updated_at"])
        progress.set_progress(song.id, "error", detail=error)
    else:
        song.status = Song.Status.READY
        song.save(update_fields=["status", "updated_at"])
        progress.clear_progress(song.id)


@shared_task
def convert_song(song_id: int):
    """Pitch-shift the original by song.pitch_cents using SoX."""
    song = Song.objects.get(pk=song_id)
    started = time.monotonic()
    progress.set_progress(song.id, "converting", 10)
    song.status = Song.Status.PROCESSING
    song.save(update_fields=["status", "updated_at"])
    try:
        out = _output_path(song, "converted")
        _run([
            "sox", song.original_file.path, str(out),
            "pitch", str(song.pitch_cents),
        ])
        song.converted_file.name = _relative(out)
        song.save(update_fields=["converted_file", "updated_at"])
    except (PipelineError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
        _finish(song, JobHistory.Kind.CONVERT, started, error=str(exc))
        return
    _finish(song, JobHistory.Kind.CONVERT, started)


@shared_task
def normalize_song(song_id: int, version: str = "converted"):
    """EBU R128 loudness-normalize a version with ffmpeg's loudnorm filter."""
    song = Song.objects.get(pk=song_id)
    started = time.monotonic()
    progress.set_progress(song.id, "normalizing", 10)
    song.status = Song.Status.PROCESSING
    song.save(update_fields=["status", "updated_at"])
    source = song.file_for_version(version) or song.original_file
    try:
        out = _output_path(song, "normalized")
        _run([
            "ffmpeg", "-y", "-i", source.path,
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11",
            str(out),
        ])
        song.normalized_file.name = _relative(out)
        song.save(update_fields=["normalized_file", "updated_at"])
    except (PipelineError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
        _finish(song, JobHistory.Kind.NORMALIZE, started, error=str(exc))
        return
    _finish(song, JobHistory.Kind.NORMALIZE, started)


@shared_task
def separate_song(song_id: int, stem: str = "vocals"):
    """Produce a minus-one mix (everything except `stem`) with Demucs."""
    song = Song.objects.get(pk=song_id)
    started = time.monotonic()
    progress.set_progress(song.id, f"separating ({stem})", 10)
    song.status = Song.Status.PROCESSING
    song.save(update_fields=["status", "updated_at"])
    source = song.file_for_version("converted") or song.original_file
    try:
        out_dir = Path(settings.MEDIA_ROOT) / "processed" / str(song.id) / "demucs"
        out_dir.mkdir(parents=True, exist_ok=True)
        _run([
            "demucs", "--two-stems", stem, "--mp3",
            "-n", "htdemucs_6s",
            "-o", str(out_dir),
            source.path,
        ], timeout=3600)
        produced = next(out_dir.rglob(f"no_{stem}.mp3"), None)
        if produced is None:
            raise PipelineError("demucs finished but produced no output file")
        final = _output_path(song, f"no_{stem}")
        produced.replace(final)
        Stem.objects.update_or_create(
            song=song, stem=stem, defaults={"file": _relative(final)}
        )
    except (PipelineError, subprocess.TimeoutExpired, FileNotFoundError) as exc:
        _finish(song, JobHistory.Kind.SEPARATE, started, error=str(exc))
        return
    _finish(song, JobHistory.Kind.SEPARATE, started)
