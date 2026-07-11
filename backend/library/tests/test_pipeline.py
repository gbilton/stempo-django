import subprocess
from types import SimpleNamespace

import pytest

from library.models import JobHistory, Song
from library.tasks import convert_song, normalize_song, separate_song

pytestmark = pytest.mark.django_db


def test_convert_pitch_shifts_with_sox(song, fake_audio_tools):
    convert_song(song.id)
    song.refresh_from_db()

    assert song.status == Song.Status.READY
    assert song.converted_file
    sox_call = fake_audio_tools[0]
    assert sox_call[0] == "sox"
    assert sox_call[-2:] == ["pitch", "-200"]
    job = JobHistory.objects.get()
    assert job.kind == JobHistory.Kind.CONVERT
    assert job.outcome == JobHistory.Outcome.DONE


def test_normalize_uses_ffmpeg_loudnorm(song, fake_audio_tools):
    normalize_song(song.id, version="original")
    song.refresh_from_db()

    assert song.normalized_file
    ffmpeg_call = fake_audio_tools[0]
    assert ffmpeg_call[0] == "ffmpeg"
    assert any("loudnorm" in arg for arg in ffmpeg_call)


def test_separate_creates_minus_one_stem(song, fake_audio_tools):
    separate_song(song.id, stem="vocals")
    song.refresh_from_db()

    assert song.status == Song.Status.READY
    stem = song.stems.get()
    assert stem.stem == "vocals"
    assert "no_vocals" in stem.file.name


def test_tool_failure_marks_song_errored(song, monkeypatch):
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **k: SimpleNamespace(returncode=1, stdout="", stderr="sox: boom"),
    )
    convert_song(song.id)
    song.refresh_from_db()

    assert song.status == Song.Status.ERROR
    job = JobHistory.objects.get()
    assert job.outcome == JobHistory.Outcome.ERROR
    assert "boom" in job.detail


def test_missing_tool_marks_song_errored(song, monkeypatch):
    def raise_missing(*a, **k):
        raise FileNotFoundError("no sox on PATH")

    monkeypatch.setattr(subprocess, "run", raise_missing)
    convert_song(song.id)
    song.refresh_from_db()

    assert song.status == Song.Status.ERROR
