# stempo

Self-hosted backing-track library for working musicians — Django rewrite of my FastAPI project ([music-dlp](https://github.com/gbilton/music-dlp)).

Keep every backing track in one library, process audio in place, and play from a cockpit designed to be used while holding an instrument:

- **Pitch shift** the original by any amount in cents (SoX) — e.g. −100 ¢ to play an E-standard song on an Eb-tuned guitar without retuning.
- **Loudness-normalize** to EBU R128 (ffmpeg `loudnorm`) so the whole library plays at the same level.
- **Stem separation** (Demucs `htdemucs_6s`) — produce minus-one mixes: remove vocals, drums, bass, guitar, piano, or other.
- **Markers** — label positions (verse, solo…) and jump to them mid-practice.
- **Playlists**, per-song notes, companion video links, and a persistent job audit log.

## Stack

| Layer    | Tech |
|----------|------|
| API      | Django + Django REST Framework |
| Pipeline | Celery + Redis; tasks shell out to SoX / ffmpeg / Demucs |
| Frontend | React + TypeScript (Vite), React Router |
| Infra    | Docker Compose: Postgres, Redis, API, Celery worker, nginx-served SPA |

The FastAPI original ran the pipeline as Alpine shell-script workers pulling Redis lists and pushed progress over a websocket. The Django version maps each stage onto a Celery task and mirrors per-song progress into the cache, which the frontend polls (`GET /api/progress/`).

## API

```
GET/POST/PATCH/DELETE  /api/artists/ /api/songs/ /api/markers/ /api/playlists/
GET                    /api/jobs/                     job audit log
GET                    /api/progress/                 in-flight pipeline progress

POST /api/songs/            multipart upload: name, artist, original_file, pitch_cents
POST /api/songs/{id}/convert/     queue SoX pitch shift ({"pitch_cents": -300} optional)
POST /api/songs/{id}/normalize/   queue ffmpeg loudnorm ({"version": "converted"})
POST /api/songs/{id}/separate/    queue Demucs minus-one mix ({"stem": "vocals"})
GET  /api/songs/{id}/audio/{version}/   stream audio with HTTP Range support
                                        version: original | converted | normalized | no_<stem>
```

Audio streaming honors `Range` headers (206 partial content), so the browser player can seek without downloading the whole file — Django's `FileResponse` doesn't do this out of the box.

Like the original, stempo is a single-user self-hosted tool: the API is open by design and meant to live on a private network.

## Run with Docker

```sh
docker compose up --build
```

Frontend at http://localhost:8080, API at http://localhost:8000.

## Run locally

System deps: `brew install sox ffmpeg` (macOS) or `apt install sox libsox-fmt-mp3 ffmpeg`. Optional: `uv tool install demucs` for stem separation.

```sh
cd backend
uv sync
uv run python manage.py migrate

# Option A: no Redis needed — tasks run inline in the API process
CELERY_EAGER=1 uv run python manage.py runserver

# Option B: real queue (requires Redis running)
uv run python manage.py runserver
uv run celery -A config worker --loglevel=info
```

```sh
cd frontend
npm install
npm run dev     # http://localhost:5173
```

## Tests

```sh
cd backend
uv run pytest
```

Celery runs eagerly under test and the audio tools are faked at the `subprocess` boundary, so the suite covers the full pipeline contract — task orchestration, file bookkeeping, status transitions, error paths — without needing SoX/ffmpeg/Demucs installed. Also covered: multipart upload, Range-request streaming (200/206/404), markers, playlist ordering, and the progress endpoint.
