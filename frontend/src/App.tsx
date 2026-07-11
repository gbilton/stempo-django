import { useEffect, useState } from "react";
import { Navigate, NavLink, Route, Routes } from "react-router-dom";
import { api } from "./api";
import type { Progress } from "./api";
import Jobs from "./pages/Jobs";
import Library from "./pages/Library";
import SongPage from "./pages/SongPage";

export default function App() {
  const [inFlight, setInFlight] = useState<Progress[]>([]);

  useEffect(() => {
    const poll = () => api.getProgress().then(setInFlight).catch(() => {});
    poll();
    const timer = setInterval(poll, 2500);
    return () => clearInterval(timer);
  }, []);

  return (
    <>
      <header className="masthead">
        <NavLink to="/" className="brand">
          stempo<span className="tail">.</span>
        </NavLink>
        <span className="tagline">backing tracks · pitch · stems</span>
      </header>
      <nav className="tabs">
        <NavLink to="/" end>
          Library
        </NavLink>
        <NavLink to="/jobs">Job history</NavLink>
      </nav>
      {inFlight.length > 0 && (
        <div className="ticker">
          ● {inFlight.map((p) => `song #${p.song_id}: ${p.stage}`).join(" · ")}
        </div>
      )}
      <Routes>
        <Route path="/" element={<Library inFlight={inFlight} />} />
        <Route path="/song/:id" element={<SongPage inFlight={inFlight} />} />
        <Route path="/jobs" element={<Jobs />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
