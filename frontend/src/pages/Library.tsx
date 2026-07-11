import { useCallback, useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import type { Artist, Progress, Song } from "../api";

export default function Library({ inFlight }: { inFlight: Progress[] }) {
  const [songs, setSongs] = useState<Song[]>([]);
  const [artists, setArtists] = useState<Artist[]>([]);
  const [error, setError] = useState<string | null>(null);

  const [name, setName] = useState("");
  const [artistId, setArtistId] = useState("");
  const [newArtist, setNewArtist] = useState("");
  const [pitchCents, setPitchCents] = useState("-100");
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => {
    Promise.all([api.listSongs(), api.listArtists()])
      .then(([s, a]) => {
        setSongs(s);
        setArtists(a);
      })
      .catch((e) => setError(e.message));
  }, []);

  useEffect(load, [load]);
  // Refresh statuses whenever the in-flight job set changes.
  useEffect(load, [inFlight.length, load]);

  async function handleUpload(e: FormEvent) {
    e.preventDefault();
    const file = fileRef.current?.files?.[0];
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      let artist = artistId;
      if (artistId === "__new__" && newArtist.trim()) {
        artist = String((await api.createArtist(newArtist.trim())).id);
      }
      const form = new FormData();
      form.append("name", name);
      form.append("artist", artist);
      form.append("original_file", file);
      form.append("pitch_cents", pitchCents);
      await api.uploadSong(form);
      setName("");
      setNewArtist("");
      if (fileRef.current) fileRef.current.value = "";
      load();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h2 className="page-title">Library</h2>
      <p className="page-blurb">
        Every backing track in one place. Upload a file you own, set the pitch
        shift in cents, then process it from the song page.
      </p>
      {error && <div className="error-banner">{error}</div>}

      <div className="card">
        <h2>Add a track</h2>
        <form className="row" onSubmit={handleUpload}>
          <div className="field" style={{ flex: 2, minWidth: 150 }}>
            <label htmlFor="s-name">Song name</label>
            <input
              id="s-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>
          <div className="field" style={{ flex: 1, minWidth: 130 }}>
            <label htmlFor="s-artist">Artist</label>
            <select
              id="s-artist"
              value={artistId}
              onChange={(e) => setArtistId(e.target.value)}
              required
            >
              <option value="">— pick —</option>
              {artists.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name}
                </option>
              ))}
              <option value="__new__">+ new artist…</option>
            </select>
          </div>
          {artistId === "__new__" && (
            <div className="field" style={{ minWidth: 130 }}>
              <label htmlFor="s-newartist">New artist</label>
              <input
                id="s-newartist"
                value={newArtist}
                onChange={(e) => setNewArtist(e.target.value)}
                required
              />
            </div>
          )}
          <div className="field">
            <label htmlFor="s-file">Audio file</label>
            <input id="s-file" type="file" accept="audio/*" ref={fileRef} required />
          </div>
          <div className="field">
            <label htmlFor="s-cents">Pitch (cents)</label>
            <input
              id="s-cents"
              className="cents"
              type="number"
              min={-1200}
              max={1200}
              value={pitchCents}
              onChange={(e) => setPitchCents(e.target.value)}
            />
          </div>
          <button className="btn" type="submit" disabled={busy}>
            {busy ? "Uploading…" : "Upload"}
          </button>
        </form>
      </div>

      {songs.length === 0 ? (
        <div className="empty-note">nothing on the backline yet — upload a track</div>
      ) : (
        songs.map((s) => (
          <Link className="song-row" to={`/song/${s.id}`} key={s.id}>
            <div className="titles">
              <div className="song-name">{s.name}</div>
              <div className="artist-name">{s.artist_name}</div>
            </div>
            <span className="chip pitch">
              {s.pitch_cents > 0 ? `+${s.pitch_cents}` : s.pitch_cents} ¢
            </span>
            {s.stems.map((st) => (
              <span className="chip" key={st.id}>
                −{st.stem}
              </span>
            ))}
            <span className={`chip status-${s.status}`}>{s.status}</span>
          </Link>
        ))
      )}
    </>
  );
}
