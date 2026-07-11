import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from library.models import Artist, Song

FAKE_MP3 = b"ID3fake-mp3-bytes-" + bytes(range(256)) * 4


@pytest.fixture(autouse=True)
def eager_celery(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def artist(db):
    return Artist.objects.create(name="Gojira")


@pytest.fixture
def song(db, artist, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return Song.objects.create(
        name="Flying Whales",
        artist=artist,
        original_file=SimpleUploadedFile("flying-whales.mp3", FAKE_MP3),
        pitch_cents=-200,
    )


@pytest.fixture
def fake_audio_tools(monkeypatch):
    """Replace subprocess.run so sox/ffmpeg/demucs 'produce' an output file.

    The pipeline's contract with the tools is: run command, expect the
    output path (last arg for sox/ffmpeg, out-dir tree for demucs) to exist.
    """
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if cmd[0] == "demucs":
            out_dir = cmd[cmd.index("-o") + 1]
            stem = cmd[cmd.index("--two-stems") + 1]
            track_dir = os.path.join(out_dir, "htdemucs_6s", "track")
            os.makedirs(track_dir, exist_ok=True)
            with open(os.path.join(track_dir, f"no_{stem}.mp3"), "wb") as f:
                f.write(FAKE_MP3)
        elif cmd[0] == "sox":
            shutil.copyfile(cmd[1], cmd[2])
        elif cmd[0] == "ffmpeg":
            shutil.copyfile(cmd[cmd.index("-i") + 1], cmd[-1])
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)
    return calls
