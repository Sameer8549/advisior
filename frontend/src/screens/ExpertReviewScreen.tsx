import { useState } from "react";
import { fetchJson } from "../api/client";

type ReviewItem = {
  item_id: string;
  file: string;
  json_path: string;
  category: string;
  current_value: Record<string, unknown>;
  source: string;
  status: string;
  proposed_value: Record<string, unknown> | null;
  reviewer_name: string;
  institution: string;
  notes: string;
  updated_at: string;
};

type AuditEntry = {
  id: number;
  item_id: string;
  action: string;
  actor: string;
  institution: string;
  notes: string;
  created_at: string;
};

export function ExpertReviewScreen({ onBack }: { onBack: () => void }) {
  // Token lives strictly in memory — never persisted to localStorage or URL.
  const [token, setToken] = useState("");
  const [reviewerName, setReviewerName] = useState("");
  const [institution, setInstitution] = useState("");
  const [fileFilter, setFileFilter] = useState("");
  const [search, setSearch] = useState("");
  const [items, setItems] = useState<ReviewItem[]>([]);
  const [files, setFiles] = useState<string[]>([]);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [error, setError] = useState("");
  const [statusMsg, setStatusMsg] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editJson, setEditJson] = useState("");
  const [notes, setNotes] = useState("");

  const headers = () => ({ "X-Review-Token": token.trim() });

  const loadItems = async () => {
    setError("");
    setStatusMsg("");
    try {
      const qs = new URLSearchParams();
      if (fileFilter) qs.set("file", fileFilter);
      if (search) qs.set("q", search);
      const data = await fetchJson<{ items: ReviewItem[]; files: string[] }>(
        `/v1/review/items?${qs.toString()}`,
        { headers: headers() },
      );
      setItems(data.items);
      setFiles(data.files);
      const aud = await fetchJson<{ entries: AuditEntry[] }>("/v1/review/audit?limit=30", {
        headers: headers(),
      });
      setAudit(aud.entries);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load review pack.");
    }
  };

  const submitDecision = async (item: ReviewItem, action: "approved" | "edited" | "rejected") => {
    if (!reviewerName.trim() || !institution.trim()) {
      setError("Reviewer name and institution are required.");
      return;
    }
    setError("");
    let proposed: Record<string, unknown> | undefined;
    if (action === "edited") {
      try {
        proposed = JSON.parse(editJson);
      } catch {
        setError("Edited value must be valid JSON.");
        return;
      }
    }
    try {
      await fetchJson(`/v1/review/items/${encodeURIComponent(item.item_id)}`, {
        method: "POST",
        headers: { ...headers(), "Content-Type": "application/json" },
        body: JSON.stringify({
          action,
          reviewer_name: reviewerName.trim(),
          institution: institution.trim(),
          notes: notes.trim(),
          proposed_value: proposed,
        }),
      });
      setEditingId(null);
      setNotes("");
      setStatusMsg(`Recorded ${action} for ${item.item_id}.`);
      await loadItems();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to record decision.");
    }
  };

  const handleExport = async () => {
    setError("");
    try {
      const pack = await fetchJson<Record<string, unknown>>("/v1/review/export", {
        headers: headers(),
      });
      const blob = new Blob([JSON.stringify(pack, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "reviewed_pack.json";
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setStatusMsg("Exported reviewed_pack.json.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Export failed.");
    }
  };

  return (
    <section
      className="screen"
      data-testid="expert-review-console"
      style={{ padding: "20px", maxWidth: "1080px", margin: "0 auto" }}
    >
      <header style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: "12px" }}>
        <h1>Internal Expert Review Console</h1>
        <button className="voice-chip" onClick={onBack} type="button">
          Back
        </button>
      </header>
      <p style={{ fontSize: "14px", color: "var(--ink-muted)" }}>
        Internal only. Token stays in memory for this session. Approving items logs an immutable audit entry.
      </p>

      <div style={{ display: "grid", gap: "8px", gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))", margin: "14px 0" }}>
        <input
          onChange={(e) => setToken(e.target.value)}
          placeholder="X-Review-Token"
          type="password"
          value={token}
        />
        <input
          onChange={(e) => setReviewerName(e.target.value)}
          placeholder="Reviewer name"
          type="text"
          value={reviewerName}
        />
        <input
          onChange={(e) => setInstitution(e.target.value)}
          placeholder="Institution"
          type="text"
          value={institution}
        />
        <select onChange={(e) => setFileFilter(e.target.value)} value={fileFilter}>
          <option value="">All files</option>
          {files.map((f) => (
            <option key={f} value={f}>
              {f}
            </option>
          ))}
        </select>
        <input
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search path / source"
          type="search"
          value={search}
        />
        <button className="voice-chip" onClick={loadItems} type="button">
          Load pack
        </button>
        <button className="voice-chip" onClick={handleExport} type="button">
          Export JSON
        </button>
      </div>

      {error && <p role="alert" style={{ color: "var(--chilli)", fontWeight: 700 }}>{error}</p>}
      {statusMsg && <p style={{ color: "var(--paddy)", fontWeight: 700 }}>{statusMsg}</p>}

      <div style={{ display: "grid", gap: "10px", marginTop: "12px" }}>
        {items.slice(0, 100).map((item) => (
          <article
            key={item.item_id}
            style={{
              background: "#fff",
              border: "2px solid var(--ink)",
              borderRadius: "12px",
              padding: "12px",
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", gap: "8px", flexWrap: "wrap" }}>
              <strong>
                {item.file} · <code>{item.json_path}</code>
              </strong>
              <span>Status: {item.status}</span>
            </div>
            <pre style={{ fontSize: "12px", overflowX: "auto", margin: "6px 0" }}>
              {JSON.stringify(item.proposed_value ?? item.current_value, null, 2)}
            </pre>
            <small>Source: {item.source || "missing"}</small>
            <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", marginTop: "8px" }}>
              <input
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Reviewer note"
                style={{ flex: "1 1 200px" }}
                type="text"
                value={editingId === item.item_id ? notes : ""}
              />
              <button className="voice-chip" onClick={() => submitDecision(item, "approved")} type="button">
                Approve
              </button>
              <button
                className="voice-chip"
                onClick={() => {
                  setEditingId(item.item_id);
                  setEditJson(JSON.stringify(item.proposed_value ?? item.current_value, null, 2));
                }}
                type="button"
              >
                Edit
              </button>
              <button className="voice-chip" onClick={() => submitDecision(item, "rejected")} type="button">
                Reject
              </button>
            </div>
            {editingId === item.item_id && (
              <div style={{ marginTop: "8px", display: "grid", gap: "6px" }}>
                <textarea
                  onChange={(e) => setEditJson(e.target.value)}
                  rows={4}
                  value={editJson}
                />
                <button className="voice-chip" onClick={() => submitDecision(item, "edited")} type="button">
                  Save edit
                </button>
              </div>
            )}
          </article>
        ))}
      </div>

      {audit.length > 0 && (
        <section style={{ marginTop: "24px" }}>
          <h2>Audit Log (latest {audit.length})</h2>
          <ul>
            {audit.map((a) => (
              <li key={a.id} style={{ fontSize: "13px" }}>
                [{a.created_at}] {a.actor} ({a.institution}) → <strong>{a.action}</strong> {a.item_id} {a.notes}
              </li>
            ))}
          </ul>
        </section>
      )}
    </section>
  );
}
