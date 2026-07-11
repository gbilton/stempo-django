from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    ArtistViewSet,
    JobHistoryViewSet,
    PlaylistViewSet,
    SongMarkerViewSet,
    SongViewSet,
    progress_view,
)

router = DefaultRouter()
router.register("artists", ArtistViewSet)
router.register("songs", SongViewSet)
router.register("markers", SongMarkerViewSet)
router.register("playlists", PlaylistViewSet)
router.register("jobs", JobHistoryViewSet)

urlpatterns = [
    path("progress/", progress_view),
    *router.urls,
]
