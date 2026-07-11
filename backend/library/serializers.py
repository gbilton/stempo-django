from rest_framework import serializers

from .models import Artist, JobHistory, Playlist, PlaylistSong, Song, SongMarker, Stem


class ArtistSerializer(serializers.ModelSerializer):
    song_count = serializers.IntegerField(source="songs.count", read_only=True)

    class Meta:
        model = Artist
        fields = ["id", "name", "song_count"]


class SongMarkerSerializer(serializers.ModelSerializer):
    class Meta:
        model = SongMarker
        fields = ["id", "song", "label", "time"]


class StemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Stem
        fields = ["id", "stem"]


class SongSerializer(serializers.ModelSerializer):
    artist_name = serializers.CharField(source="artist.name", read_only=True)
    markers = SongMarkerSerializer(many=True, read_only=True)
    stems = StemSerializer(many=True, read_only=True)
    has_converted = serializers.SerializerMethodField()
    has_normalized = serializers.SerializerMethodField()

    class Meta:
        model = Song
        fields = [
            "id",
            "name",
            "artist",
            "artist_name",
            "original_file",
            "video_url",
            "pitch_cents",
            "status",
            "default_volume",
            "notes",
            "has_converted",
            "has_normalized",
            "markers",
            "stems",
            "updated_at",
        ]
        read_only_fields = ["status"]

    def get_has_converted(self, obj) -> bool:
        return bool(obj.converted_file)

    def get_has_normalized(self, obj) -> bool:
        return bool(obj.normalized_file)


class PlaylistSongSerializer(serializers.ModelSerializer):
    song_name = serializers.CharField(source="song.name", read_only=True)
    artist_name = serializers.CharField(source="song.artist.name", read_only=True)

    class Meta:
        model = PlaylistSong
        fields = ["id", "song", "song_name", "artist_name", "position"]


class PlaylistSerializer(serializers.ModelSerializer):
    items = PlaylistSongSerializer(many=True, read_only=True)

    class Meta:
        model = Playlist
        fields = ["id", "name", "items"]


class JobHistorySerializer(serializers.ModelSerializer):
    song_name = serializers.CharField(source="song.name", read_only=True)

    class Meta:
        model = JobHistory
        fields = [
            "id",
            "song",
            "song_name",
            "kind",
            "outcome",
            "duration_s",
            "detail",
            "created_at",
        ]
