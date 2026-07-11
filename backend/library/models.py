from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class TimestampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Artist(TimestampedModel):
    name = models.CharField(max_length=200, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


def song_upload_path(instance, filename):
    return f"originals/{instance.artist_id}/{filename}"


class Song(TimestampedModel):
    class Status(models.TextChoices):
        UPLOADED = "uploaded"
        QUEUED = "queued"
        PROCESSING = "processing"
        READY = "ready"
        ERROR = "error"

    STEMS = ["vocals", "drums", "bass", "guitar", "piano", "other"]

    name = models.CharField(max_length=300)
    artist = models.ForeignKey(Artist, on_delete=models.PROTECT, related_name="songs")
    original_file = models.FileField(upload_to=song_upload_path)
    # Companion video URL (typically YouTube) to watch alongside the
    # pitch-corrected audio.
    video_url = models.URLField(blank=True, default="")
    # Generalized pitch shift in cents; -100 covers the common E→Eb case.
    pitch_cents = models.IntegerField(
        default=-100,
        validators=[MinValueValidator(-1200), MaxValueValidator(1200)],
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.UPLOADED
    )
    converted_file = models.FileField(blank=True, default="")
    normalized_file = models.FileField(blank=True, default="")
    default_volume = models.FloatField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["artist__name", "name"]
        constraints = [
            models.UniqueConstraint(
                fields=["name", "artist"], name="unique_song_per_artist"
            ),
        ]

    def __str__(self):
        return f"{self.artist.name} — {self.name}"

    def file_for_version(self, version: str):
        """Map an audio version name to its FileField (None if absent)."""
        field = {
            "original": self.original_file,
            "converted": self.converted_file,
            "normalized": self.normalized_file,
        }.get(version)
        return field if field else None


class Stem(TimestampedModel):
    """A Demucs separation output for one song: the mix minus one stem."""

    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="stems")
    stem = models.CharField(max_length=16)
    file = models.FileField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["song", "stem"], name="unique_stem_per_song"),
        ]

    def __str__(self):
        return f"{self.song} minus {self.stem}"


class SongMarker(TimestampedModel):
    """A named position in a song (verse, solo, ...) to jump to during practice."""

    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="markers")
    label = models.CharField(max_length=100, blank=True, default="")
    time = models.FloatField(validators=[MinValueValidator(0)])

    class Meta:
        ordering = ["time"]


class Playlist(TimestampedModel):
    name = models.CharField(max_length=200, unique=True)
    songs = models.ManyToManyField(Song, through="PlaylistSong", related_name="playlists")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class PlaylistSong(TimestampedModel):
    playlist = models.ForeignKey(Playlist, on_delete=models.CASCADE, related_name="items")
    song = models.ForeignKey(Song, on_delete=models.CASCADE)
    position = models.PositiveIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["playlist", "song"], name="unique_song_per_playlist"
            ),
        ]


class JobHistory(TimestampedModel):
    """Audit log of every pipeline job that reached a terminal state."""

    class Kind(models.TextChoices):
        CONVERT = "convert"
        NORMALIZE = "normalize"
        SEPARATE = "separate"

    class Outcome(models.TextChoices):
        DONE = "done"
        ERROR = "error"

    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="jobs")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    outcome = models.CharField(max_length=8, choices=Outcome.choices)
    duration_s = models.FloatField(null=True, blank=True)
    detail = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "job histories"
