import { useEffect, useState } from "react";
import { api } from "../api";
import type { Job } from "../api";

const dateFmt = new Intl.DateTimeFormat("en-GB", {
  day: "2-digit",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

export default function Jobs() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.listJobs().then(setJobs).catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <h2 className="page-title">Job history</h2>
      <p className="page-blurb">
        Every pipeline run that reached a terminal state — the audit trail the
        workers leave behind.
      </p>
      {error && <div className="error-banner">{error}</div>}

      {jobs.length === 0 ? (
        <div className="empty-note">no jobs yet</div>
      ) : (
        <div className="table-scroll">
          <table className="jobs">
            <thead>
              <tr>
                <th>When</th>
                <th>Song</th>
                <th>Kind</th>
                <th>Outcome</th>
                <th>Duration</th>
                <th>Detail</th>
              </tr>
            </thead>
            <tbody>
              {jobs.map((j) => (
                <tr key={j.id}>
                  <td className="mono">{dateFmt.format(new Date(j.created_at))}</td>
                  <td>{j.song_name}</td>
                  <td className="mono">{j.kind}</td>
                  <td className={`mono outcome-${j.outcome}`}>{j.outcome}</td>
                  <td className="mono">
                    {j.duration_s != null ? `${j.duration_s}s` : "—"}
                  </td>
                  <td className="mono" style={{ maxWidth: 340, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                    {j.detail || "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
