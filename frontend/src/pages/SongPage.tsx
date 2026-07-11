import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, STEMS } from "../api";
import type { Progress, Song } from "../api";

function fmtTime(t: number): string {
  const m = Math.floor(t / 60);
  const s = Math.floor(t % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

export default function SongPage({ inFlight }: { inFlight: Progress[] }) {
  const { id } = useParams();
  const songId = Number(id);
  const navigate = useNavigate();

  const [song, setSong] = useState<Song | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [version, setVersion] = useState("original");
  const [cents, setCents] = useState("");
  const [stem, setStem] = useState("vocals");
  const [markerLabel, setMarkerLabel] = useState("");
  const [notes, setNotes] = useState("");
  const audioRef = useRef<HTMLAudioElement>(null);

  const busy = inFlight.some((p) => p.song_id === songId);

  const load = useCallback(() => {
    api
      .getSong(songId)
      .then((s) => {
        setSong(s);
        setCents(String(s.pitch_cents));
        setNotes(s.notes);
      })
      .catch((e) => setError(e.message));
  }, [songId]);

  useEffect(load, [load]);
  useEffect(load, [busy, load]);

  const versions = useMemo(() => {
    if (!song) return [];
    return [
      "original",
      ...(song.has_converted ? ["converted"] : []),
      ...(song.has_normalized ? ["normalized"] : []),
      ...song.stems.map((s) => `no_${s.stem}`),
    ];
  }, [song]);

  async function run(fn: () => Promise<unknown>) {
    setError(null);
    try {
      await fn();
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Request failed.");
    }
  }

  async function addMarker() {
    const t = audioRef.current?.currentTime ?? 0;
    await run(() => api.addMarker(songId, markerLabel || fmtTime(t), t));
    setMarkerLabel("");
  }

  function seekTo(t: number) {
    if (audioRef.current) {
      audioRef.current.currentTime = t;
      audioRef.current.play();
    }
  }

  async function handleDelete() {
    if (!window.confirm(`Delete "${song?.name}" and all processed files?`)) return;
    await api.deleteSong(songId);
    navigate("/");
  }

  if (!song) return error ? <div className="error-banner">{error}</div> : null;

  return (
    <>
      <p style={{ marginBottom: 12 }}>
        <Link to="/" style={{ color: "var(--muted)", fontFamily: "var(--font-mono)", fontSize: "0.65rem", textTransform: "uppercase", letterSpacing: "0.14em", textDecoration: "none" }}>
          ← library
        </Link>
      </p>
      <h2 className="page-title">{song.name}</h2>
      <p className="page-blurb">
        {song.artist_name} · {song.pitch_cents} cents ·{" "}
        <span className={`chip status-${song.status}`}>{song.status}</span>
      </p>
      {error && <div className="error-banner">{error}</div>}

      <div className="player-panel">
        <div className="version-picker">
          {versions.map((v) => (
            <button
              key={v}
              className={v === version ? "on" : ""}
              onClick={() => setVersion(v)}
            >
              {v.replace("_", " ")}
            </button>
          ))}
        </div>
        <audio
          ref={audioRef}
          key={`${songId}-${version}`}
          controls
          preload="metadata"
          src={api.audioUrl(songId, version)}
        />
        <div className="marker-strip">
          {song.markers.map((m) => (
            <button className="marker" key={m.id} onClick={() => seekTo(m.time)}>
              {m.label} · {fmtTime(m.time)}
              <span
                className="x"
                onClick={(e) => {
                  e.stopPropagation();
                  run(() => api.deleteMarker(m.id));
                }}
              >
                ✕
              </span>
            </button>
          ))}
          <input
            placeholder="marker label"
            value={markerLabel}
            onChange={(e) => setMarkerLabel(e.target.value)}
            style={{ width: 130 }}
          />
          <button className="btn ghost small" onClick={addMarker}>
            + mark here
          </button>
        </div>
      </div>

      <div className="card">
        <h2>Process</h2>
        <form className="row" onSubmit={(e) => e.preventDefault()}>
          <div className="field">
            <label htmlFor="cents">Pitch (cents)</label>
            <input
              id="cents"
              className="cents"
              type="number"
              min={-1200}
              max={1200}
              value={cents}
              onChange={(e) => setCents(e.target.value)}
            />
          </div>
          <button
            className="btn"
            disabled={busy}
            onClick={() => run(() => api.convert(songId, Number(cents)))}
          >
            Pitch-shift
          </button>
          <button
            className="btn ghost"
            disabled={busy || !song.has_converted}
            onClick={() => run(() => api.normalize(songId))}
          >
            Normalize
          </button>
          <div className="field">
            <label htmlFor="stem">Stem to remove</label>
            <select id="stem" value={stem} onChange={(e) => setStem(e.target.value)}>
              {STEMS.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </div>
          <button
            className="btn ghost"
            disabled={busy}
            onClick={() => run(() => api.separate(songId, stem))}
          >
            Separate
          </button>
        </form>
      </div>

      <div className="card">
        <h2>Notes</h2>
        <textarea
          rows={4}
          style={{ width: "100%" }}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
          onBlur={() => run(() => api.updateSong(songId, { notes }))}
          placeholder="tuning quirks, form, gear…"
        />
      </div>

      {song.video_url && (
        <div className="card">
          <h2>Companion video</h2>
          <a href={song.video_url} target="_blank" rel="noreferrer" style={{ color: "var(--amber)" }}>
            {song.video_url}
          </a>
        </div>
      )}

      <button className="btn danger small" onClick={handleDelete}>
        delete song
      </button>
    </>
  );
}
