from django.contrib import admin

from .models import Artist, JobHistory, Playlist, PlaylistSong, Song, SongMarker, Stem


@admin.register(Artist)
class ArtistAdmin(admin.ModelAdmin):
    list_display = ["name"]
    search_fields = ["name"]


class SongMarkerInline(admin.TabularInline):
    model = SongMarker
    extra = 0


class StemInline(admin.TabularInline):
    model = Stem
    extra = 0


@admin.register(Song)
class SongAdmin(admin.ModelAdmin):
    list_display = ["name", "artist", "pitch_cents", "status", "updated_at"]
    list_filter = ["status", "artist"]
    search_fields = ["name", "artist__name"]
    inlines = [SongMarkerInline, StemInline]


class PlaylistSongInline(admin.TabularInline):
    model = PlaylistSong
    extra = 0


@admin.register(Playlist)
class PlaylistAdmin(admin.ModelAdmin):
    list_display = ["name"]
    inlines = [PlaylistSongInline]


@admin.register(JobHistory)
class JobHistoryAdmin(admin.ModelAdmin):
    list_display = ["song", "kind", "outcome", "duration_s", "created_at"]
    list_filter = ["kind", "outcome"]
