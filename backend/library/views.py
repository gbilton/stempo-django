from pathlib import Path

from django.http import Http404
from rest_framework import status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from . import progress
from .models import Artist, JobHistory, Playlist, Song, SongMarker
from .serializers import (
    ArtistSerializer,
    JobHistorySerializer,
    PlaylistSerializer,
    SongMarkerSerializer,
    SongSerializer,
)
from .streaming import range_file_response
from .tasks import convert_song, normalize_song, separate_song


class ArtistViewSet(viewsets.ModelViewSet):
    queryset = Artist.objects.all()
    serializer_class = ArtistSerializer


class SongViewSet(viewsets.ModelViewSet):
    queryset = Song.objects.select_related("artist").prefetch_related(
        "markers", "stems"
    )
    serializer_class = SongSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def _enqueue(self, song: Song, task, **kwargs):
        song.status = Song.Status.QUEUED
        song.save(update_fields=["status", "updated_at"])
        progress.set_progress(song.id, "queued")
        task.delay(song.id, **kwargs)
        return Response(self.get_serializer(song).data, status=status.HTTP_202_ACCEPTED)

    @action(detail=True, methods=["post"])
    def convert(self, request, pk=None):
        """Queue a SoX pitch-shift of the original by `pitch_cents`."""
        song = self.get_object()
        cents = request.data.get("pitch_cents")
        if cents is not None:
            song.pitch_cents = int(cents)
            song.full_clean()
            song.save(update_fields=["pitch_cents", "updated_at"])
        return self._enqueue(song, convert_song)

    @action(detail=True, methods=["post"])
    def normalize(self, request, pk=None):
        """Queue ffmpeg loudness normalization of a version (default: converted)."""
        song = self.get_object()
        version = request.data.get("version", "converted")
        return self._enqueue(song, normalize_song, version=version)

    @action(detail=True, methods=["post"])
    def separate(self, request, pk=None):
        """Queue Demucs stem separation producing a minus-one mix."""
        song = self.get_object()
        stem = request.data.get("stem", "vocals")
        if stem not in Song.STEMS:
            return Response(
                {"detail": f"stem must be one of {Song.STEMS}"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return self._enqueue(song, separate_song, stem=stem)

    @action(detail=True, methods=["get"], url_path=r"audio/(?P<version>[\w-]+)")
    def audio(self, request, pk=None, version=None):
        """Stream one audio version with HTTP Range support (seekable player)."""
        song = self.get_object()
        if version and version.startswith("no_"):
            stem = song.stems.filter(stem=version.removeprefix("no_")).first()
            field = stem.file if stem else None
        else:
            field = song.file_for_version(version)
        if not field:
            raise Http404(f"no '{version}' audio for this song")
        return range_file_response(request, Path(field.path))


class SongMarkerViewSet(viewsets.ModelViewSet):
    queryset = SongMarker.objects.all()
    serializer_class = SongMarkerSerializer
    filterset_fields = ["song"]

    def get_queryset(self):
        qs = super().get_queryset()
        song_id = self.request.query_params.get("song")
        return qs.filter(song_id=song_id) if song_id else qs


class PlaylistViewSet(viewsets.ModelViewSet):
    queryset = Playlist.objects.prefetch_related("items__song__artist")
    serializer_class = PlaylistSerializer


class JobHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = JobHistory.objects.select_related("song")
    serializer_class = JobHistorySerializer


@api_view(["GET"])
def progress_view(request):
    """Current pipeline progress for all in-flight songs (frontend polls this)."""
    return Response(progress.all_progress())
