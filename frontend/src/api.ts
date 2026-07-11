export const BASE_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

export interface Artist {
  id: number;
  name: string;
  song_count: number;
}

export interface Marker {
  id: number;
  song: number;
  label: string;
  time: number;
}

export interface StemInfo {
  id: number;
  stem: string;
}

export interface Song {
  id: number;
  name: string;
  artist: number;
  artist_name: string;
  original_file: string;
  video_url: string;
  pitch_cents: number;
  status: "uploaded" | "queued" | "processing" | "ready" | "error";
  default_volume: number | null;
  notes: string;
  has_converted: boolean;
  has_normalized: boolean;
  markers: Marker[];
  stems: StemInfo[];
  updated_at: string;
}

export interface Job {
  id: number;
  song: number;
  song_name: string;
  kind: string;
  outcome: "done" | "error";
  duration_s: number | null;
  detail: string;
  created_at: string;
}

export interface Progress {
  song_id: number;
  stage: string;
  percent: number | null;
  detail: string;
}

export const STEMS = ["vocals", "drums", "bass", "guitar", "piano", "other"];

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, options);
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    throw new Error(body?.detail ?? `Request failed (${res.status})`);
  }
  if (res.status === 204) return undefined as T;
  return res.json();
}

function json(method: string, data: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  };
}

export const api = {
  listArtists: () => request<Artist[]>("/api/artists/"),
  createArtist: (name: string) =>
    request<Artist>("/api/artists/", json("POST", { name })),

  listSongs: () => request<Song[]>("/api/songs/"),
  getSong: (id: number) => request<Song>(`/api/songs/${id}/`),
  uploadSong: (form: FormData) =>
    request<Song>("/api/songs/", { method: "POST", body: form }),
  updateSong: (id: number, data: Partial<Song>) =>
    request<Song>(`/api/songs/${id}/`, json("PATCH", data)),
  deleteSong: (id: number) =>
    request<void>(`/api/songs/${id}/`, { method: "DELETE" }),

  convert: (id: number, pitch_cents: number) =>
    request<Song>(`/api/songs/${id}/convert/`, json("POST", { pitch_cents })),
  normalize: (id: number, version = "converted") =>
    request<Song>(`/api/songs/${id}/normalize/`, json("POST", { version })),
  separate: (id: number, stem: string) =>
    request<Song>(`/api/songs/${id}/separate/`, json("POST", { stem })),

  audioUrl: (id: number, version: string) =>
    `${BASE_URL}/api/songs/${id}/audio/${version}/`,

  addMarker: (song: number, label: string, time: number) =>
    request<Marker>("/api/markers/", json("POST", { song, label, time })),
  deleteMarker: (id: number) =>
    request<void>(`/api/markers/${id}/`, { method: "DELETE" }),

  listJobs: () => request<Job[]>("/api/jobs/"),
  getProgress: () => request<Progress[]>("/api/progress/"),
};
