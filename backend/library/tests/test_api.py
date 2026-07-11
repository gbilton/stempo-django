import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from library.models import Playlist, Song

from .conftest import FAKE_MP3

pytestmark = pytest.mark.django_db


def test_upload_song(client, artist, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    response = client.post(
        "/api/songs/",
        {
            "name": "L'Enfant Sauvage",
            "artist": artist.id,
            "original_file": SimpleUploadedFile("les.mp3", FAKE_MP3),
            "pitch_cents": -100,
        },
        format="multipart",
    )
    assert response.status_code == 201
    assert response.data["artist_name"] == "Gojira"
    assert response.data["status"] == Song.Status.UPLOADED


def test_convert_endpoint_queues_job(client, song, fake_audio_tools):
    response = client.post(f"/api/songs/{song.id}/convert/", {"pitch_cents": -300})
    assert response.status_code == 202
    song.refresh_from_db()
    # CELERY_EAGER in tests: the task already ran to completion.
    assert song.pitch_cents == -300
    assert song.status == Song.Status.READY
    assert song.converted_file


def test_separate_rejects_unknown_stem(client, song):
    response = client.post(f"/api/songs/{song.id}/separate/", {"stem": "kazoo"})
    assert response.status_code == 400


def test_audio_streaming_full_and_range(client, song):
    full = client.get(f"/api/songs/{song.id}/audio/original/")
    assert full.status_code == 200
    assert full["Accept-Ranges"] == "bytes"
    body = b"".join(full.streaming_content)
    assert body == FAKE_MP3

    partial = client.get(
        f"/api/songs/{song.id}/audio/original/", HTTP_RANGE="bytes=10-19"
    )
    assert partial.status_code == 206
    assert partial["Content-Range"] == f"bytes 10-19/{len(FAKE_MP3)}"
    assert b"".join(partial.streaming_content) == FAKE_MP3[10:20]


def test_audio_404_for_missing_version(client, song):
    response = client.get(f"/api/songs/{song.id}/audio/converted/")
    assert response.status_code == 404


def test_markers_crud(client, song):
    response = client.post(
        "/api/markers/", {"song": song.id, "label": "solo", "time": 92.5}
    )
    assert response.status_code == 201
    response = client.get(f"/api/markers/?song={song.id}")
    assert [m["label"] for m in response.data] == ["solo"]


def test_playlist_ordering(client, song, artist, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    other = Song.objects.create(
        name="Silvera",
        artist=artist,
        original_file=SimpleUploadedFile("silvera.mp3", FAKE_MP3),
    )
    playlist = Playlist.objects.create(name="Setlist")
    playlist.items.create(song=other, position=2)
    playlist.items.create(song=song, position=1)

    response = client.get(f"/api/playlists/{playlist.id}/")
    names = [item["song_name"] for item in response.data["items"]]
    assert names == ["Flying Whales", "Silvera"]


def test_progress_endpoint(client, song):
    from library import progress

    progress.set_progress(song.id, "converting", 40)
    response = client.get("/api/progress/")
    assert response.status_code == 200
    assert response.data[0]["stage"] == "converting"
    progress.clear_progress(song.id)
